"""The saved choice list: replies after a restart, replays, tampering and submissions.

Offline fixtures, temporary projects and a fixed clock. Nothing here charges, uploads
or calls a server: every path ends at ``selection_blockers``, which the host must
clear before any upload or generation call.
"""

from __future__ import annotations

import copy
import json
import random
from dataclasses import replace
from datetime import timedelta

import pytest

from storytold_video.native.hosted_routing import Offer, Requirement, check_offer, plan_routes
from storytold_video.native.hosted_video_choice import (
    accept_reply,
    bound_requirement,
    chosen_option,
    compare,
    load_evidence,
    provider_selection_entry,
    selection_blockers,
)
from storytold_video.schemas.artifacts import validate_artifact
from storytold_video.state.checkpoint import init_project, write_checkpoint
from storytold_video.state.production_state import ProductionState, StateError
from storytold_video.tools.cost_tracker import CostTracker
from tests.native.video_choice_fixture import (
    BUDGET,
    NOW,
    POLICY,
    SUBJECT,
    inventory,
    raw_evidence,
)


def comparison(raw=None):
    return compare(
        load_evidence(copy.deepcopy(raw if raw is not None else raw_evidence())),
        inventory=inventory(),
        usable_budget_usd=BUDGET,
        now=NOW,
        policy=POLICY,
    )


def present(tmp_path, raw=None):
    state = ProductionState(tmp_path / "perfume-ad")
    return state, state.offer_choices(comparison(raw).snapshot(subject=SUBJECT))


def live(row):
    """The offer, verdict and quote the host would gather again before submitting: the
    fixture quotes state no expiry, so the price is read again at the fixed clock."""
    c = comparison()
    cand = c.option(chosen_option(row)["key"]).candidate
    return (
        cand.offer,
        cand.verdict,
        replace(cand.quote, id=f"{cand.quote.id}-again", checked_at=NOW),
    )


def approve(state, *kinds):
    out = {}
    for key in kinds:
        kind = "other" if key == "sample_to_batch" else key
        aid = state.request_approval(kind, SUBJECT, summary=f"{key} for the product shots")
        state.decide_approval(aid, True)
        out[key] = aid
    return out


def blockers(state, list_id, *, scope="sample", jobs=("shot-1",), approvals=None, **over):
    row = state.choice_list(list_id)
    offer, verdict, quote = live(row)
    args = {"offer": offer, "verdict": verdict, "quote": quote, "now": NOW}
    args.update(over)
    return selection_blockers(
        state,
        list_id,
        scope=scope,
        jobs=list(jobs),
        approvals=approvals if approvals is not None else approve(state, "budget", "paid_mcp"),
        **args,
    )


# --- replies ----------------------------------------------------------------------------


def test_after_a_restart_and_a_changed_catalog_order_use_2_still_selects_orbit(tmp_path):
    _, list_id = present(tmp_path)
    raw = raw_evidence()
    for key in ("routes", "quotes", "evaluations", "accounts"):
        random.Random(7).shuffle(raw[key])
    assert (
        comparison(raw).snapshot(subject=SUBJECT)["options"]
        == (ProductionState(tmp_path / "perfume-ad").choice_list(list_id)["snapshot"]["options"])
    )

    restarted = ProductionState(tmp_path / "perfume-ad")  # a new process reads the file
    res = accept_reply(restarted, list_id, "Use 2 to generate.")
    assert (res.kind, res.key, res.replayed) == ("selected", "2", False)
    assert res.message == (
        "You chose Orbit v2 on A at an estimated $1.35 for all three shots. "
        "I'll carry that choice into the production plan."
    )
    chosen = chosen_option(restarted.choice_list(list_id))
    assert (chosen["label"], chosen["server"], chosen["price"]["display_total"]) == (
        "Orbit v2",
        "A",
        "$1.35",
    )


@pytest.mark.parametrize(
    "reply, kind, key",
    [
        ("2", "selected", "2"),
        ("Option 3 please", "selected", "3"),
        ("Let's go with Orbit v2", "selected", "2"),
        ("use glass/v3", "selected", "3"),
        ("Orbit v2, option 2", "selected", "2"),
        ("yes", "clarify", None),
        ("sounds good, go ahead", "clarify", None),
        ("4", "clarify", None),
        ("1 or 2?", "clarify", None),
        ("Orbit v2 but as option 3", "clarify", None),
        ("$1.35 at 9:16 and 1080p", "clarify", None),
    ],
)
def test_only_an_explicit_number_or_unambiguous_name_selects(tmp_path, reply, kind, key):
    state, list_id = present(tmp_path)
    res = accept_reply(state, list_id, reply)
    assert (res.kind, res.key) == (kind, key)
    assert (state.choice_list(list_id)["answer"] is None) == (kind != "selected")


def test_a_replayed_reply_records_one_choice_and_one_decision(tmp_path):
    state, list_id = present(tmp_path)
    first = accept_reply(state, list_id, "Use 2 to generate.")
    again = accept_reply(state, list_id, "Use 2 to generate.")
    assert not first.replayed and again.replayed
    assert again.message == first.message
    other = accept_reply(state, list_id, "Actually 3")
    assert other.kind == "clarify" and "already chosen" in other.message
    assert state.choice_list(list_id)["answer"]["key"] == "2"


def test_invalid_keys_and_superseded_or_cancelled_lists_are_refused(tmp_path):
    state, list_id = present(tmp_path)
    with pytest.raises(StateError, match="not an option"):
        state.answer_choices(list_id, "4")

    newer = state.offer_choices(comparison().snapshot(subject=SUBJECT))  # a revision
    assert state.choice_list(list_id)["status"] == "superseded"
    assert accept_reply(state, list_id, "2").kind == "stale"
    assert state.current_choice_list(SUBJECT)["id"] == newer

    state.cancel_choices(newer, "the user changed the brief")
    assert accept_reply(state, newer, "2").kind == "stale"
    assert state.current_choice_list(SUBJECT) is None


def test_a_tampered_snapshot_is_refused(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    data = json.loads(state.path.read_text(encoding="utf-8"))
    data["choice_lists"][list_id]["snapshot"]["options"][1]["model"] = "glass/v3"
    state.path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(StateError, match="altered"):
        accept_reply(state, list_id, "2")
    out = selection_blockers(
        state,
        list_id,
        scope="sample",
        jobs=["shot-1"],
        offer=Offer("muapi", "A", "render", "video_generation", model="glass/v3"),
        verdict=check_offer(
            Offer("muapi", "A", "render", "video_generation"),
            Requirement("video_generation"),
            inventory=None,
            usable_budget_usd=1,
            now=NOW,
        ),
        quote=comparison().option("2").candidate.quote,
        now=NOW,
    )
    assert out and "altered" in out[0]


def test_existing_project_files_without_choice_lists_stay_readable(tmp_path):
    state = ProductionState(tmp_path / "old")
    state.path.parent.mkdir(parents=True)
    old = state._empty()
    del old["choice_lists"]
    state.path.write_text(json.dumps(old), encoding="utf-8")
    assert state.summary()["tasks"] == {}
    assert state.current_choice_list(SUBJECT) is None
    list_id = state.offer_choices(comparison().snapshot(subject=SUBJECT))
    assert state.choice_list(list_id)["status"] == "open"


def test_the_snapshot_holds_no_secrets_and_reproduces_the_decision(tmp_path):
    state, list_id = present(tmp_path)
    snap = state.choice_list(list_id)["snapshot"]
    text = json.dumps(snap)
    for word in ("token", "api_key", "authorization", "signed"):
        assert word not in text.lower()
    assert snap["evidence"]["inputs_digest"] == comparison().inputs_digest
    assert snap["evidence"]["quotes"] == ["q-glass-v3", "q-orbit-v2", "q-swift-v1"]
    assert snap["policy"]["version"] == "hosted-video-eval/1"
    assert snap["options"][1]["gain"] == "24/65"


# --- decision log ---------------------------------------------------------------------------


def test_the_choice_is_logged_as_provider_selection_and_a_revision_keeps_the_subject(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    first = provider_selection_entry(
        state.choice_list(list_id), decision_id="d-010", stage="proposal"
    )
    assert first["selected"] == "orbit/v2@A/render"
    assert [o.get("rejected_because") is None for o in first["options_considered"]] == [
        False,
        True,
        False,
    ]

    revised = state.offer_choices(comparison().snapshot(subject=SUBJECT))
    accept_reply(state, revised, "3")
    second = provider_selection_entry(
        state.choice_list(revised),
        decision_id="d-011",
        stage="proposal",
        replaces=state.choice_list(list_id),
    )
    assert (second["category"], second["subject"]) == (first["category"], first["subject"])
    assert second["options_considered"][-1]["option_id"] == "orbit/v2@A/render"

    project = "perfume-ad"
    init_project(
        project, title="Perfume ad", pipeline_type="framework-smoke", pipeline_dir=tmp_path
    )
    for entry in (first, second):
        log = {"version": "1.0", "project_id": project, "decisions": [entry]}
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
    assert [d["selected"] for d in merged["decisions"]] == [
        "orbit/v2@A/render",
        "glass/v3@B/create",
    ]


# --- before a sample, a batch or a retry -----------------------------------------------------


def test_the_chosen_route_with_its_approvals_may_be_sent(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "Use 2 to generate.")
    assert blockers(state, list_id) == []


def test_an_unanswered_list_creates_no_charge_or_upload(tmp_path):
    state, list_id = present(tmp_path)
    tracker = CostTracker(budget_total_usd=5.0, cost_log_path=tmp_path / "cost_log.json")
    orbit = comparison().option("2").candidate
    out = selection_blockers(
        state,
        list_id,
        scope="sample",
        jobs=["shot-1"],
        offer=orbit.offer,
        verdict=orbit.verdict,
        quote=orbit.quote,
        now=NOW,
        approvals=approve(state, "budget", "paid_mcp"),
    )
    assert out == ["the choice list is open: the user has not chosen a model from it"]
    assert accept_reply(state, list_id, "yes").kind == "clarify"
    assert selection_blockers(
        state,
        list_id,
        scope="sample",
        jobs=["shot-1"],
        offer=orbit.offer,
        verdict=orbit.verdict,
        quote=orbit.quote,
        now=NOW,
    ), "an invalid reply leaves the list unanswered"
    assert tracker.budget_reserved_usd == 0 and tracker.budget_spent_usd == 0


def test_a_swapped_or_invented_route_is_rejected(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    swift = comparison().option("1").candidate
    out = blockers(state, list_id, offer=swift.offer, quote=swift.quote)
    assert any("'swift/v1' is not the chosen 'orbit/v2'" in b for b in out)
    invented = replace(swift.offer, model="orbit/v2-pro", server="Z")
    out = blockers(state, list_id, offer=invented)
    assert any("server 'Z'" in b for b in out) and any("orbit/v2-pro" in b for b in out)


def test_a_price_change_pauses_execution(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    _, _, quote = live(state.choice_list(list_id))
    dearer = replace(quote, rate=quote.rate + quote.rate / 9)  # $0.10/s
    out = blockers(state, list_id, quote=dearer)
    assert out == [
        "the price for sample changed from $0.45 to $0.50: show the difference and get fresh "
        "approval"
    ]
    changed = replace(quote, settings={**quote.settings, "resolution": "720p"})
    assert any("settings changed" in b for b in blockers(state, list_id, quote=changed))


def test_a_stale_quote_must_be_refreshed_at_execution(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    out = blockers(state, list_id, now=NOW + timedelta(hours=3))
    assert any("quote is stale" in b for b in out)


def test_a_quote_without_an_expiry_is_read_again_before_each_submission(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    approvals = approve(state, "budget", "paid_mcp", "sample_to_batch")
    shown = comparison().option("2").candidate.quote  # the 14:05 quote in the list
    reread = "the quote states no expiry: read the live price again before this submission"
    assert blockers(state, list_id, approvals=approvals, quote=shown) == [reread]
    assert blockers(state, list_id, approvals=approvals) == []  # read again at 14:10

    state.record_choice_submission(list_id, "sample", "job-123", quote_checked_at=NOW.isoformat())
    batch = {"scope": "batch", "jobs": ("shot-2", "shot-3")}
    assert blockers(state, list_id, approvals=approvals, **batch) == [reread]
    later = replace(shown, id="q-orbit-later", checked_at=NOW + timedelta(minutes=5))
    after = NOW + timedelta(minutes=6)
    assert blockers(state, list_id, approvals=approvals, quote=later, now=after, **batch) == []
    dated = replace(shown, expires_at=NOW + timedelta(hours=1))  # a stated expiry holds
    assert blockers(state, list_id, approvals=approvals, quote=dated, **batch) == []


def test_every_material_route_change_needs_fresh_approval(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    offer, _, _ = live(state.choice_list(list_id))
    widened = replace(offer, controls=offer.controls | {"seed"})
    assert blockers(state, list_id, offer=widened) == [
        "controls ['camera_motion', 'duration', 'seed'] are not the chosen "
        "['camera_motion', 'duration']: get fresh approval"
    ]
    other_account = replace(offer, account="acct-z")
    assert blockers(state, list_id, offer=other_account) == [
        "account 'acct-z' is not the chosen 'acct-a': get fresh approval"
    ]


def test_missing_approvals_are_listed_and_choosing_a_model_approves_nothing(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    out = blockers(state, list_id, approvals={})
    assert out == [f"no budget approval for {SUBJECT}", f"no paid_mcp approval for {SUBJECT}"]
    denied = state.request_approval("paid_mcp", SUBJECT, summary="paid generation")
    state.decide_approval(denied, False)
    out = blockers(state, list_id, approvals={**approve(state, "budget"), "paid_mcp": denied})
    assert out == [f"paid_mcp approval {denied}: approval is denied"]


def test_uploads_need_an_external_asset_transfer_approval(tmp_path):
    raw = raw_evidence()
    raw["workload"]["uploads_assets"] = True
    state, list_id = present(tmp_path, raw)
    accept_reply(state, list_id, "2")
    assert blockers(state, list_id) == [f"no external_asset_transfer approval for {SUBJECT}"]
    ok = approve(state, "budget", "paid_mcp", "external_asset_transfer")
    assert blockers(state, list_id, approvals=ok) == []


def test_a_replayed_submission_and_an_unapproved_batch_are_refused(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    approvals = approve(state, "budget", "paid_mcp")
    assert blockers(state, list_id, approvals=approvals) == []
    state.record_choice_submission(list_id, "sample", "job-123")
    with pytest.raises(StateError, match="already submitted"):
        state.record_choice_submission(list_id, "sample", "job-124")

    replayed = blockers(state, list_id, approvals=approvals)
    assert replayed == [
        "sample was already submitted (job-123): reconcile it instead of submitting again"
    ]

    batch = {"scope": "batch", "jobs": ("shot-2", "shot-3")}
    assert blockers(state, list_id, approvals=approvals, **batch) == [
        f"no sample_to_batch approval for {SUBJECT}"
    ]
    with_batch = {**approvals, **approve(state, "sample_to_batch")}
    assert blockers(state, list_id, approvals=with_batch, **batch) == []


def test_an_authorized_retry_reprices_and_waits_for_unreconciled_jobs(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    approvals = approve(state, "budget", "paid_mcp")
    state.record_choice_submission(list_id, "sample", "job-123")
    pending = [{"provider_job_id": "job-123", "tool": "render"}]
    out = blockers(state, list_id, scope="retry-1", approvals=approvals, pending_jobs=pending)
    assert any("job-123" in b and "not reconciled" in b for b in out)
    assert blockers(state, list_id, scope="retry-1", jobs=("shot-9",), approvals=approvals)


def test_an_ineligible_route_at_execution_stops_without_substitution(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "2")
    offer, _, quote = live(state.choice_list(list_id))
    out_of_credit = check_offer(
        replace(offer, balance=0.10),
        Requirement("video_generation"),
        inventory=inventory(),
        usable_budget_usd=5,
        now=NOW,
    )
    out = blockers(state, list_id, verdict=out_of_credit)
    assert any(b.startswith("route is blocked") for b in out)


def test_plan_routes_keeps_the_users_choice_over_its_automatic_first_choice(tmp_path):
    state, list_id = present(tmp_path)
    accept_reply(state, list_id, "3")  # Glass on fal, below MuAPI in the platform priority
    c = comparison()
    offers = [o.candidate.offer for o in c.options]
    auto = plan_routes(
        [Requirement("video_generation")],
        offers,
        inventory=inventory(),
        usable_budget_usd=5,
        now=NOW,
    )
    assert auto[0].selected.platform == "muapi"
    bound = plan_routes(
        [bound_requirement(state.choice_list(list_id))],
        offers,
        inventory=inventory(),
        usable_budget_usd=5,
        now=NOW,
    )
    assert (bound[0].selected.server, bound[0].selected.model) == ("B", "glass/v3")
