"""Host guidance for hosted MCP routes: eligibility labels and the platform priority.

Offline fixtures only: no provider credentials, no network, no paid calls. Every
amount is synthetic test data. Local selectors are tested separately
(tests/tools/test_selector_host_mcp_route.py); here the host's ranking is.
"""

from __future__ import annotations

import itertools
import json
import random
from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from storytold_video.native.hosted_routing import (
    BLOCKED,
    ELIGIBLE,
    MULTI_MODEL_PLATFORMS,
    PENDING,
    Offer,
    Requirement,
    catalog_models,
    check_offer,
    decide,
    model_listed,
    plan_routes,
    proposal_order,
    route_changes,
    submission_blockers,
)
from storytold_video.native.inventory import (
    GENERATIVE_CATEGORIES,
    policy_admits,
    validate_inventory,
)
from storytold_video.schemas.artifacts import validate_artifact
from storytold_video.state.checkpoint import init_project, write_checkpoint
from storytold_video.tools.cost_tracker import CostTracker
from storytold_video.tools.provider_routing import host_mcp_route

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)
POLICIES = ("no_paid", "local_only", "no_external_asset_transfer", "fully_offline")
VIDEO = "video_generation"
REQ = Requirement(VIDEO)


def entry(
    name: str,
    *,
    tools: list[str] | None = None,
    capabilities: tuple[str, ...] = GENERATIVE_CATEGORIES,
    execution: str = "remote",
    cost: str = "paid",
    data_transfer: str = "uploads_inputs",
    authorized: bool | str | None = True,
    status: str = "connected",
) -> dict:
    e = {
        "name": name,
        "status": status,
        "tools": tools if tools is not None else [f"{name}_generate"],
        "capabilities": list(capabilities),
        "execution": execution,
        "cost": cost,
        "data_transfer": data_transfer,
    }
    if authorized is not None:
        e["authorized"] = authorized
    return e


def inventory(*servers: dict, captured: datetime = NOW) -> dict:
    inv = {
        "version": "1.0",
        "kind": "host_capability_inventory",
        "captured_at": captured.isoformat(),
        "host": "test-host",
        "servers": list(servers),
    }
    return validate_inventory(inv)


def offer(platform: str, **over) -> Offer:
    fields = {
        "platform": platform,
        "server": platform,
        "tool": f"{platform}_generate",
        "operation": VIDEO,
        "model": f"{platform}/video-1",
        "model_listed": True,
        "account": f"acct-{platform}",
        "entitled": True,
        "units": 10.0,
        "balance": 100.0,
        "usd": 0.10,
        "fit": 0.5,
    }
    fields.update(over)
    return Offer(**fields)


def _inventory_for(offers: list[Offer]) -> dict:
    tools: dict[str, list[str]] = {}
    for o in offers:
        tools.setdefault(o.server, []).append(o.tool)
    return inventory(*(entry(s, tools=t) for s, t in tools.items()))


def _decide(offers, *, servers=None, constraints=None, budget=10.0, req=REQ, inv=None):
    offers = list(offers)
    if inv is None:
        inv = inventory(*servers) if servers is not None else _inventory_for(offers)
    return decide(
        req,
        offers,
        inventory=inv,
        usable_budget_usd=budget,
        constraints=constraints,
        now=NOW,
    )


def _check(o: Offer, *, req=REQ, budget=10.0, inv=None):
    return check_offer(
        o,
        req,
        inventory=inv if inv is not None else _inventory_for([o]),
        usable_budget_usd=budget,
        now=NOW,
    )


def masks():
    for size in range(len(MULTI_MODEL_PLATFORMS) + 1):
        yield from itertools.combinations(MULTI_MODEL_PLATFORMS, size)


# --- the fixed priority -------------------------------------------------------


@pytest.mark.parametrize("mask", list(masks()), ids=lambda m: "+".join(m) or "none")
def test_each_connection_mask_ranks_in_priority_whatever_the_discovery_order(mask):
    expected = [p for p in MULTI_MODEL_PLATFORMS if p in mask]
    rng = random.Random("+".join(mask))
    orders = {tuple(mask), tuple(reversed(mask))}
    for _ in range(4):
        shuffled = list(mask)
        rng.shuffle(shuffled)
        orders.add(tuple(shuffled))
    for order in orders:
        decision = _decide([offer(p) for p in order])
        assert [o.platform for o in decision.order] == expected
        assert proposal_order(order) == expected
        winner = decision.selected.platform if decision.selected else None
        assert winner == (expected[0] if expected else None)


def test_wins_across_the_64_connection_combinations():
    combos = list(masks())
    wins = Counter((proposal_order(m) or [None])[0] for m in combos)
    assert len(combos) == 64
    assert wins == {
        "muapi": 32,
        "fal": 16,
        "runway": 8,
        "atlas_cloud": 4,
        "comfy_cloud": 2,
        "replicate": 1,
        None: 1,
    }


def test_1024_mask_and_policy_cases_leave_63_hosted_choices():
    chosen = none = 0
    for mask in masks():
        offers = [offer(p) for p in mask]
        inv = _inventory_for(offers)
        for flags in itertools.product((False, True), repeat=len(POLICIES)):
            decision = _decide(offers, inv=inv, constraints=dict(zip(POLICIES, flags, strict=True)))
            if decision.selected:
                chosen += 1
                assert not any(flags), "paid, remote, uploading platforms pass no policy"
            else:
                none += 1
            for _, verdict in decision.skipped:
                assert verdict.status != ELIGIBLE and submission_blockers(verdict)
    assert (chosen, none) == (63, 961)


@pytest.mark.parametrize(
    "constraints, expected",
    [
        ({}, "muapi"),
        ({"no_paid": True}, "fal"),
        ({"no_external_asset_transfer": True}, "runway"),
        ({"local_only": True}, "on_device"),
        ({"fully_offline": True}, "on_device"),
        ({"no_paid": True, "no_external_asset_transfer": True}, "on_device"),
    ],
)
def test_mixed_free_local_and_no_transfer_fixtures_separate_the_flags(constraints, expected):
    servers = [
        entry("muapi"),
        entry("fal", cost="free"),
        entry("runway", data_transfer="none"),
        entry("on_device", execution="local", cost="free", data_transfer="none"),
    ]
    offers = [offer(p) for p in ("on_device", "runway", "fal", "muapi")]
    decision = _decide(offers, servers=servers, constraints=constraints)
    assert decision.selected.platform == expected
    assert decision.specialist is (expected == "on_device")


# --- admission ---------------------------------------------------------------


@pytest.mark.parametrize(
    "inv, word",
    [
        (None, "absent"),
        (inventory(entry("muapi"), captured=NOW - timedelta(hours=3)), "stale"),
        (inventory(entry("muapi"), captured=NOW + timedelta(hours=1)), "future"),
    ],
)
def test_without_a_fresh_inventory_every_route_is_pending(inv, word):
    verdict = check_offer(offer("muapi"), REQ, inventory=inv, usable_budget_usd=10, now=NOW)
    assert verdict.status == PENDING
    assert word in verdict.reasons[0].message


@pytest.mark.parametrize(
    "server_entry, status, text",
    [
        (entry("other"), BLOCKED, "not in the inventory"),
        (entry("muapi", status="needs_auth"), BLOCKED, "needs_auth"),
        (entry("muapi", tools=["muapi_account_balance"]), BLOCKED, "not listed live"),
        (entry("muapi", capabilities=("image_generation",)), BLOCKED, "does not report"),
        (entry("muapi", authorized=None), PENDING, "not authorized"),
        (entry("muapi", authorized="asked, no answer yet"), PENDING, "not authorized"),
        (entry("muapi", authorized=False), BLOCKED, "not authorized"),
    ],
)
def test_admission_needs_the_live_tool_the_operation_and_explicit_consent(
    server_entry, status, text
):
    verdict = _check(offer("muapi"), inv=inventory(server_entry))
    assert verdict.status == status
    assert any(text in r.message for r in verdict.reasons)


def test_policy_admits_alone_does_not_establish_consent():
    # The helper rejects only an explicit false, so the host check adds affirmative consent.
    assert policy_admits(entry("muapi", authorized="unknown"), {}) == (True, None)
    assert _check(offer("muapi"), inv=inventory(entry("muapi", authorized="unknown"))).status == (
        PENDING
    )


# --- catalogs and models -------------------------------------------------------


def test_catalog_pages_merge_and_an_open_cursor_leaves_models_unverified():
    pages = [{"models": ["a", "b"], "next": "page-2"}, {"models": ["c"], "next": None}]
    assert catalog_models(pages) == (frozenset("abc"), True)
    assert model_listed("c", pages) is True
    assert model_listed("z", pages) is False
    assert model_listed("a", pages[:1]) is True
    assert model_listed("z", pages[:1]) is None
    assert catalog_models([]) == (frozenset(), False)


def test_a_partial_catalog_keeps_a_pinned_model_pending_and_the_next_platform_wins():
    req = Requirement(VIDEO, model="studio/clip-9")
    muapi = offer("muapi", model="studio/clip-9", model_listed=None)
    fal = offer("fal", model="studio/clip-9")
    decision = _decide([muapi, fal], req=req)
    assert decision.selected == fal
    assert decision.verdicts[muapi].status == PENDING


def test_a_newly_exposed_muapi_model_is_selectable_without_any_allowlist():
    new_model = "brand-new/model-2027-preview"
    pages = [{"models": ["older/model"], "next": "2"}, {"models": [new_model], "next": None}]
    req = Requirement(VIDEO, model=new_model)
    muapi = offer("muapi", model=new_model, model_listed=model_listed(new_model, pages))
    fal = offer("fal", model=new_model, model_listed=False)
    assert _decide([fal, muapi], req=req).selected == muapi


def test_only_the_exact_pinned_version_qualifies():
    pinned = "vendor/model:v2.1"
    offers = [
        offer("muapi", model="vendor/model:v2"),
        offer("fal", model="vendor/model-v2.1"),
        offer("runway", model=None, model_listed=None),
        offer("atlas_cloud", model="vendor/model:v2.10"),
        offer("comfy_cloud", model="Vendor/Model:v2.1"),
        offer("replicate", model=pinned),
    ]
    decision = _decide(offers, req=Requirement(VIDEO, model=pinned))
    assert decision.selected.platform == "replicate"
    assert {v.status for _, v in decision.skipped} == {BLOCKED}


def test_a_tool_that_picks_its_own_model_still_serves_an_open_brief():
    assert _decide([offer("muapi", model=None, model_listed=None)]).selected.platform == "muapi"


def test_a_named_model_prefers_muapi_then_fal_over_the_publisher():
    model = "ideogram/v4.6"
    req = Requirement("image_generation", model=model)
    publisher = offer("ideogram", operation="image_generation", model=model, fit=0.9)
    muapi = offer("muapi", operation="image_generation", model=model)
    fal = offer("fal", operation="image_generation", model=model)
    assert _decide([publisher, fal, muapi], req=req).selected == muapi

    excluded = replace(muapi, entitled=False)  # its plan excludes the required mode
    decision = _decide([publisher, fal, excluded], req=req)
    assert [o.platform for o in decision.order] == ["fal", "ideogram"]


def test_required_controls_are_never_relaxed_to_keep_a_higher_ranked_platform():
    req = Requirement("avatar", controls={"reference_look", "engine"})
    muapi = offer("muapi", operation="avatar", controls={"engine"})
    heygen = offer("heygen", operation="avatar", controls={"reference_look", "engine", "fast"})
    decision = _decide([muapi, heygen], req=req)
    assert decision.selected == heygen and decision.specialist
    assert [r.check for r in decision.verdicts[muapi].reasons] == ["controls"]


# --- plan, quote, capacity and budget -------------------------------------------


@pytest.mark.parametrize(
    "override, check",
    [
        ({"entitled": None}, "entitlement"),
        ({"account": None}, "capacity"),
        ({"balance": None}, "capacity"),
        ({"units": None}, "quote"),
        ({"usd": None}, "quote"),
    ],
)
def test_missing_evidence_is_pending_not_eligible(override, check):
    verdict = _check(offer("muapi", **override))
    assert verdict.status == PENDING
    assert check in {r.check for r in verdict.reasons}


def test_a_plan_that_excludes_the_work_blocks_it():
    assert _check(offer("muapi", entitled=False)).status == BLOCKED


def test_quotes_must_be_current_and_within_a_hard_cap():
    assert _check(offer("muapi", quote_expires_at=NOW - timedelta(seconds=1))).status == PENDING
    assert _check(offer("muapi", quote_expires_at=NOW + timedelta(minutes=5))).eligible
    capped = Requirement(VIDEO, hard_cap_usd=0.05)
    assert _check(offer("muapi", usd=0.10), req=capped).status == BLOCKED
    assert _check(offer("muapi", usd=0.05), req=capped).eligible
    assert _check(offer("muapi", usd=None), req=capped).status == PENDING


@pytest.mark.parametrize("units, status", [(90, ELIGIBLE), (91, BLOCKED)])
def test_an_exact_balance_passes_and_a_one_credit_shortfall_blocks(units, status):
    assert _check(offer("muapi", units=units, balance=100, outstanding=10)).status == status


def test_no_usable_balance_blocks_paid_work_before_any_quote():
    empty = offer("muapi", units=None, usd=None, balance=0)
    verdict = _check(empty)
    assert verdict.status == BLOCKED
    assert [r.check for r in verdict.reasons if r.status == BLOCKED] == ["capacity"]
    spoken_for = offer("muapi", units=None, usd=None, balance=25, outstanding=25)
    assert _check(spoken_for).status == BLOCKED
    # Some balance left: the quote decides, so the route stays pending.
    assert _check(offer("muapi", units=None, usd=None, balance=0.5)).status == PENDING
    # A quoted free job needs no balance.
    assert _check(offer("muapi", units=0, usd=0.0, balance=0)).eligible


@pytest.mark.parametrize("cost, status", [("free", PENDING), ("unknown", BLOCKED)])
def test_only_a_free_server_skips_the_empty_balance_block(cost, status):
    empty = offer("muapi", units=None, usd=None, balance=0)
    inv = inventory(entry("muapi", tools=[empty.tool], cost=cost))
    assert _check(empty, inv=inv).status == status


def test_credits_reserved_but_still_in_the_balance_block_the_batch_not_the_sample():
    batch = offer("muapi", units=80, balance=100, outstanding=25)
    fal = offer("fal", units=80, balance=500)
    decision = _decide([batch, fal])
    assert decision.selected == fal
    reasons = decision.verdicts[batch].reasons
    assert [r.check for r in reasons] == ["capacity"] and "75 are usable" in reasons[0].message
    assert _decide([replace(batch, units=20), fal]).selected.platform == "muapi"


def test_pay_as_you_go_headroom_counts_once_verified_and_unknown_gpu_cost_stays_pending():
    runway = offer("runway", units=50, balance=20)  # Runway MCP credits run short
    atlas = offer("atlas_cloud", units=1.2, balance=25.0)  # verified pay-as-you-go headroom
    comfy = offer("comfy_cloud", usd=None)  # API-node credits known, GPU time not
    replicate = offer("replicate")
    decision = _decide([replicate, comfy, atlas, runway])
    assert decision.selected == atlas
    assert decision.verdicts[runway].status == BLOCKED
    assert decision.verdicts[comfy].status == PENDING
    assert _decide([replicate, comfy, runway]).selected == replicate


def test_priority_holds_within_budget_and_cost_decides_only_when_it_must(tmp_path):
    muapi, fal = offer("muapi", usd=0.48), offer("fal", usd=0.38)
    assert _decide([fal, muapi], budget=1.0).selected == muapi

    tracker = CostTracker(budget_total_usd=1.0, reserve_pct=0.10)
    for tool in ("job_a", "job_b"):  # two reservations held at once
        tracker.approve_tool(tool)
        tracker.reserve(tracker.estimate(tool, "generate", 0.25))
    assert tracker.usable_budget_usd == pytest.approx(0.40)  # holdback already counted
    decision = _decide([fal, muapi], budget=tracker.usable_budget_usd)
    assert decision.selected == fal
    assert [r.check for r in decision.verdicts[muapi].reasons] == ["budget"]

    cheapest = Requirement(VIDEO, optimize="lowest_cost")
    assert _decide([muapi, fal], req=cheapest, budget=1.0).selected == fal
    tie = Requirement(VIDEO, optimize="lowest_cost")
    same = [offer("fal", usd=0.38), offer("muapi", usd=0.38)]
    assert _decide(same, req=tie).selected.platform == "muapi"


def _pool_offers(music_account: str) -> tuple[list[dict], list[Offer]]:
    tools = ["muapi_video_generate", "muapi_audio_create"]
    servers = [
        entry("muapi-hosted", tools=tools),
        entry("muapi-local", tools=tools),
        entry("fal", tools=["fal_run_model"]),
    ]
    common = {"platform": "muapi", "model_listed": True, "entitled": True, "balance": 100.0}
    video = Offer(
        server="muapi-hosted",
        tool="muapi_video_generate",
        operation=VIDEO,
        model="muapi/video",
        account="muapi-1",
        units=70,
        usd=0.70,
        **common,
    )
    music = Offer(
        server="muapi-local",
        tool="muapi_audio_create",
        operation="music_generation",
        model="muapi/music",
        account=music_account,
        units=40,
        usd=0.40,
        **common,
    )
    fal_music = offer("fal", tool="fal_run_model", operation="music_generation", units=40, usd=0.40)
    return servers, [video, music, fal_music]


def test_account_aliases_share_one_pool_so_jobs_cannot_claim_the_same_credits():
    servers, offers = _pool_offers(music_account="muapi-1")
    decisions = plan_routes(
        [Requirement(VIDEO), Requirement("music_generation")],
        offers,
        inventory=inventory(*servers),
        usable_budget_usd=10.0,
        now=NOW,
    )
    assert [d.selected.platform for d in decisions] == ["muapi", "fal"]
    music_on_muapi = next(
        v for o, v in decisions[1].skipped if o.platform == "muapi" and o.operation != VIDEO
    )
    assert [r.check for r in music_on_muapi.reasons] == ["capacity"]


def test_unrelated_accounts_on_one_platform_are_never_pooled():
    servers, offers = _pool_offers(music_account="muapi-2")
    decisions = plan_routes(
        [Requirement(VIDEO), Requirement("music_generation")],
        offers,
        inventory=inventory(*servers),
        usable_budget_usd=10.0,
        now=NOW,
    )
    assert [d.selected.platform for d in decisions] == ["muapi", "muapi"]


def test_the_plan_takes_each_selection_out_of_the_usable_budget():
    a = Requirement(VIDEO)
    b = Requirement("image_generation")
    offers = [offer("muapi", usd=0.30), offer("muapi", operation="image_generation", usd=0.30)]
    decisions = plan_routes(
        [a, b], offers, inventory=_inventory_for(offers), usable_budget_usd=0.50, now=NOW
    )
    assert decisions[0].selected is not None and decisions[1].selected is None
    assert decisions[1].skipped[-1][1].reasons[-1].check == "budget"


# --- specialists, overrides and changes ----------------------------------------

SPECIALISTS = [
    (VIDEO, ["kling", "minimax", "pika", "higgsfield"]),
    ("image_generation", ["black_forest_labs", "ideogram", "bria", "higgsfield"]),
    ("avatar", ["heygen", "higgsfield"]),
    ("3d_generation", ["meshy", "higgsfield"]),
    ("tts", ["elevenlabs", "fish_audio", "cartesia", "inworld", "azure_speech", "higgsfield"]),
    ("music_generation", ["suno", "elevenlabs", "higgsfield"]),
    ("sound_effects", ["elevenlabs"]),
]


@pytest.mark.parametrize("operation, names", SPECIALISTS, ids=[s[0] for s in SPECIALISTS])
def test_specialists_rank_by_fit_then_cost_when_no_platform_qualifies(operation, names):
    req = Requirement(operation)
    platforms = [offer(p, operation=operation, entitled=False) for p in MULTI_MODEL_PLATFORMS]
    fits = [offer(n, operation=operation, fit=0.5 + i / 100) for i, n in enumerate(names)]
    decision = _decide(platforms + fits[::-1], req=req)
    assert decision.specialist and decision.selected.platform == names[-1]
    costs = [offer(n, operation=operation, usd=0.10 + i / 100) for i, n in enumerate(names)]
    assert _decide(costs[::-1], req=req).selected.platform == names[0]


def test_a_verified_speech_specialist_beats_one_with_unknown_quota():
    req = Requirement("tts", model="voice:narrator-a")
    unknown = offer("fish_audio", operation="tts", model="voice:narrator-a", balance=None, fit=0.9)
    verified = offer(
        "elevenlabs", operation="tts", model="voice:narrator-a", units=300, balance=600
    )
    decision = _decide([unknown, verified], req=req)
    assert decision.selected == verified
    assert decision.verdicts[unknown].status == PENDING


def test_an_approved_voice_is_kept_across_scenes():
    req = Requirement("tts", prefer_model="voice:a")
    kept = offer("cartesia", operation="tts", model="voice:a", fit=0.6)
    other = offer("inworld", operation="tts", model="voice:b", fit=0.7)
    assert _decide([other, kept], req=req).selected == kept


def test_no_eligible_route_selects_nothing_and_explains_each_skip():
    offers = [
        offer("kling", entitled=None),
        offer("fal", balance=1),
        offer("muapi", entitled=False),
    ]
    decision = _decide(offers)
    assert decision.selected is None and decision.order == ()
    assert [o.platform for o, _ in decision.skipped] == ["muapi", "fal", "kling"]
    assert all(v.reasons and submission_blockers(v) for _, v in decision.skipped)


def test_an_explicit_choice_binds_and_a_blocked_one_offers_alternatives_for_approval():
    muapi, fal = offer("muapi"), offer("fal")
    assert _decide([muapi, fal], req=Requirement(VIDEO, platform="fal")).selected == fal
    assert _decide([muapi, fal], req=Requirement(VIDEO, account="acct-fal")).selected == fal

    short = replace(fal, balance=1)
    decision = _decide([muapi, short], req=Requirement(VIDEO, platform="fal"))
    assert decision.selected is None
    assert decision.alternatives == (muapi,)


def test_a_route_the_user_chose_binds_its_server_and_tool():
    hosted = offer("muapi")
    local = offer("muapi", server="muapi-local", tool="muapi_local_generate", usd=0.20)
    servers = [entry("muapi"), entry("muapi-local", tools=["muapi_local_generate"])]
    assert _decide([hosted, local], servers=servers).selected == hosted  # same fit: lower cost
    chosen = Requirement(VIDEO, server="muapi-local", tool="muapi_local_generate")
    assert _decide([hosted, local], servers=servers, req=chosen).selected == local

    decision = _decide([hosted, replace(local, balance=1)], servers=servers, req=chosen)
    assert decision.selected is None
    assert decision.alternatives == (hosted,), "the other route needs the user's approval"
    reasons = decision.verdicts[hosted].reasons
    assert [r.check for r in reasons] == ["binding", "binding"]


def test_bound_requirements_keep_the_choice_inside_plan_routes():
    muapi, fal = offer("muapi"), offer("fal")
    req = Requirement(VIDEO, platform="fal", server="fal", tool="fal_generate", model="fal/video-1")
    decisions = plan_routes(
        [req], [muapi, fal], inventory=_inventory_for([muapi, fal]), usable_budget_usd=10, now=NOW
    )
    assert decisions[0].selected == fal


def test_material_changes_after_approval_are_reported():
    approved = offer("muapi")
    assert route_changes(approved, replace(approved, fit=0.9, units=12, usd=0.2)) == []
    assert route_changes(approved, replace(approved, model="muapi/video-2")) == ["model"]
    assert route_changes(approved, replace(approved, controls={"seed"})) == ["controls"]
    assert route_changes(approved, offer("fal")) == [
        "platform",
        "server",
        "account",
        "tool",
        "model",
    ]


def test_an_approved_account_that_fails_stops_before_any_change():
    approved = offer("muapi")
    out_of_credits = replace(approved, balance=0)
    verdict = _check(out_of_credits)
    assert verdict.status == BLOCKED and submission_blockers(verdict)
    access_lost = _check(approved, inv=inventory(entry("muapi", status="needs_auth")))
    assert access_lost.status == BLOCKED

    decision = _decide([out_of_credits, offer("fal")])
    assert decision.selected.platform == "fal"
    assert route_changes(approved, decision.selected), "switching needs the user's approval"


def test_no_eligible_hosted_music_route_puts_nothing_forward():
    req = Requirement("music_generation")
    offers = [
        offer("muapi", operation="music_generation", entitled=False),
        offer("suno", operation="music_generation", balance=None),
    ]
    decision = _decide(offers, req=req)
    # The library, local generation or a user's track are the host's proposal, not a fallback.
    assert decision.selected is None and decision.alternatives == ()


SUBJECT = "Motion clips (image_to_video)"


def _provider_decision(decision_id: str, selected: str, rejected: str, why: str) -> dict:
    return {
        "decision_id": decision_id,
        "stage": "research",
        "category": "provider_selection",
        "subject": SUBJECT,
        "options_considered": [
            {"option_id": selected, "label": selected, "score": 0.9, "reason": "eligible"},
            {
                "option_id": rejected,
                "label": rejected,
                "score": 0.4,
                "reason": "considered",
                "rejected_because": why,
            },
        ],
        "selected": selected,
        "reason": f"{selected} is the first eligible platform",
    }


def test_a_changed_route_is_relogged_under_the_same_category_and_subject(tmp_path):
    approved = offer("muapi", operation="image_to_video")
    assert route_changes(approved, offer("fal", operation="image_to_video"))

    project = "route-relog"
    init_project(
        project, title="Route relog", pipeline_type="framework-smoke", pipeline_dir=tmp_path
    )
    for decision in (
        _provider_decision("d-001", "muapi", "fal", "lower in the hosted route priority"),
        _provider_decision("d-002", "fal", "muapi", "MuAPI credits ran short; user approved"),
    ):
        log = {"version": "1.0", "project_id": project, "decisions": [decision]}
        validate_artifact("decision_log", log)
        write_checkpoint(
            tmp_path,
            project,
            "research",
            "in_progress",
            {"decision_log": log},
            pipeline_type="framework-smoke",
        )

    merged = json.loads((tmp_path / project / "decision_log.json").read_text(encoding="utf-8"))
    same = [
        d
        for d in merged["decisions"]
        if (d["category"], d["subject"]) == ("provider_selection", SUBJECT)
    ]
    assert [d["selected"] for d in same] == ["muapi", "fal"], "history is kept; the last is current"
    replaced = same[-1]["options_considered"][1]
    assert replaced["option_id"] == "muapi" and replaced["rejected_because"]


# --- submissions ----------------------------------------------------------------


@pytest.mark.parametrize(
    "o, status",
    [
        (offer("muapi", entitled=None), PENDING),
        (offer("muapi", balance=1), BLOCKED),
        (offer("muapi", model_listed=False), BLOCKED),
    ],
)
def test_pending_or_blocked_offers_never_reach_uploads_or_generation(o, status):
    verdict = _check(o)
    assert verdict.status == status
    blockers = submission_blockers(verdict)
    assert blockers and status in blockers[0]


def test_an_interrupted_submission_keeps_its_reservation_until_reconciled(tmp_path):
    tool = "mcp__muapi__muapi_video_from_image"
    tracker = CostTracker(budget_total_usd=5.0, cost_log_path=tmp_path / "cost_log.json")
    tracker.approve_tool(tool)
    entry_id = tracker.estimate(tool, "image_to_video", 0.40)
    tracker.reserve(entry_id)
    tracker.record_job(entry_id, "req-123")

    verdict = _check(offer("muapi"))
    assert verdict.eligible
    assert submission_blockers(verdict, tracker.pending_jobs(tool))  # poll before resubmitting
    with pytest.raises(ValueError):
        tracker.refund(entry_id)  # a submitted job is never refunded in the ledger

    tracker.reconcile(entry_id, 0.40, success=False)  # a failed job can still be charged
    assert submission_blockers(verdict, tracker.pending_jobs(tool)) == []
    assert tracker.budget_spent_usd == pytest.approx(0.40)


# --- boundaries ----------------------------------------------------------------


def test_local_selectors_never_use_the_hosted_ranking():
    tools = ROOT / "src" / "storytold_video" / "tools"
    users = [p for p in tools.rglob("*.py") if "hosted_routing" in p.read_text(encoding="utf-8")]
    assert users == []
    assert set(host_mcp_route(VIDEO, "nothing local fits")) == {"route", "capability", "reason"}


def test_inputs_are_validated():
    with pytest.raises(ValueError):
        Requirement("not_a_category")
    with pytest.raises(ValueError):
        Requirement(VIDEO, optimize="fastest")
    with pytest.raises(ValueError):
        offer("muapi", units=-1)
    with pytest.raises(ValueError):
        offer("muapi", quote_expires_at=datetime(2026, 12, 17, 10, 0))
