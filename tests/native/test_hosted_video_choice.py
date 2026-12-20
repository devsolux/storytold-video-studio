"""The three-option hosted video comparison: evidence, prices, ranking and rendering.

Offline fixtures only (tests/native/video_choice_fixture.py): synthetic models, quotes
and reviews, a fixed clock, no network and no paid calls.
"""

from __future__ import annotations

import copy
import hashlib
import json
import random
from datetime import timedelta
from fractions import Fraction

import pytest

from storytold_video.native.hosted_routing import BLOCKED, PENDING
from storytold_video.native.hosted_video_choice import (
    LABELS,
    PINNED_LABEL,
    POLICY_VERSION,
    EvaluationPolicy,
    EvidenceError,
    Job,
    Quote,
    compare,
    job_usd,
    load_evidence,
    money,
    render,
    resolve_reply,
)
from tests.native.video_choice_fixture import (
    BUDGET,
    CAPABILITIES,
    MODELS,
    NOW,
    POLICY,
    SUBJECT,
    WINNERS,
    evaluation,
    inventory,
    quote,
    raw_evidence,
    route,
)
from tests.native.video_choice_fixture import cases as fixture_cases

EXPECTED_REPLY = """\
I recommend **2**. It passed 10 more shots out of 100 than option 1 for $0.30 more. Option 3 gained another 3 passes for an extra $0.45. All three cover 9:16 at 1080p without audio. The first approved shot counts toward the final three.

| Choice | Model · MCP server / tool | Shots passed | Live rate | First shot | Other 2 shots | Video total |
|---|---|---|---:|---:|---:|---:|
| 1 · Lowest cost | Swift v1 · A / render | 82/100 | $0.07/s | $0.35 | $0.70 | **$1.05** |
| **2 · Balanced · Recommended** | Orbit v2 · A / render | 92/100 | $0.09/s | $0.45 | $0.90 | **$1.35** |
| 3 · Best measured quality | Glass v3 · B / create | 95/100 | $0.12/s | $0.60 | $1.20 | **$1.80** |

The 10 December 2026 Product Orbit v1 review (`https://reviews.example.test/product-orbit-v1`) measured bottle shape, camera movement and flicker on the same 100 shots. These results describe past tests. I checked A and B's pricing tools at 14:05 UTC. All three fit your budget and available credits. These estimates cover video generation only. The selected server would receive the shot prompts. FilmCraft is ready for export. Hosted video is available on two servers. No local video model is ready.

Which model should I use? Reply **1**, **2** or **3**, or ask to change the settings. Choosing a model doesn't authorize charges or uploads."""


def run(raw=None, *, inv=None, budget=BUDGET, policy=POLICY, **kw):
    return compare(
        load_evidence(copy.deepcopy(raw if raw is not None else raw_evidence())),
        inventory=inv if inv is not None else inventory(),
        usable_budget_usd=budget,
        now=kw.pop("now", NOW),
        policy=policy,
        **kw,
    )


def rows(c):
    return [
        (o.key, o.candidate.route.label, o.candidate.route.server, money(o.candidate.cost))
        for o in c.options
    ]


def keep(raw, *labels):
    """Only the named models (routes, quotes, evaluations and catalog entries)."""
    canon = {m[1] for m in MODELS if m[0] in labels}
    raw["routes"] = [r for r in raw["routes"] if r["model"] in canon]
    raw["quotes"] = [q for q in raw["quotes"] if q["model"] in canon]
    raw["evaluations"] = [e for e in raw["evaluations"] if e["model"] in canon]
    return raw


def by_model(raw, kind, canonical):
    return next(r for r in raw[kind] if r["model"] == canonical)


def status_of(c, label):
    return {e.label: e.status for e in c.exclusions}.get(label)


# --- the acceptance example -----------------------------------------------------------


def test_the_acceptance_fixture_renders_the_expected_first_reply():
    c = run()
    assert c.mode == "ranked" and c.recommended == "2"
    assert [(o.key, o.labels) for o in c.options] == [
        ("1", (LABELS[1],)),
        ("2", (LABELS[2],)),
        ("3", (LABELS[3],)),
    ]
    assert render(c, capabilities=CAPABILITIES) == EXPECTED_REPLY


def test_each_distractor_is_excluded_for_its_own_reason():
    c = run()
    assert {e.label: e.status for e in c.exclusions} == {
        "Dash v1": "below_requirement",
        "Prism v2": "dominated",
        "Halo v4": "dominated",
        "Lumen v1": "not_selected",
    }
    # Option 2 captures 10/13 of the quality gain for 30/75 of the extra cost.
    gains = {o.key: o.gain for o in c.options}
    assert gains["2"] == Fraction(10, 13) - Fraction(30, 75) == Fraction(24, 65)
    lumen = next(e for e in c.exclusions if e.label == "Lumen v1")
    assert "2/65" in lumen.reasons[0]  # 3/13 - 15/75: positive, but smaller
    assert any("10/13" in r and "2/5" in r for r in c.reasons)


@pytest.mark.parametrize("seed", range(12))
def test_shuffled_inputs_and_any_host_fit_give_the_same_three_rows(seed):
    rng = random.Random(seed)
    raw = raw_evidence()
    for key in ("routes", "quotes", "evaluations", "accounts"):
        rng.shuffle(raw[key])
    for r in raw["routes"]:
        r["fit"] = rng.random()
    c = run(raw)
    assert rows(c) == [(k, label, server, total) for k, label, server, total in WINNERS]
    assert c.recommended == "2"


def test_shuffled_inputs_give_the_same_digest_and_snapshot():
    base = run()
    raw = raw_evidence()
    for key in ("routes", "quotes", "evaluations", "accounts"):
        raw[key].reverse()
    again = run(raw)
    assert again.inputs_digest == base.inputs_digest
    assert again.snapshot(subject=SUBJECT) == base.snapshot(subject=SUBJECT)


def test_prices_are_exact_until_display():
    c = run()
    orbit = c.option("2").candidate.price
    assert orbit.sample_usd == Fraction(45, 100)
    assert orbit.remaining_usd == Fraction(90, 100)
    assert orbit.total_usd == Fraction(135, 100)
    snap = c.snapshot(subject=SUBJECT)
    assert snap["options"][1]["price"]["jobs"] == {
        "shot-1": "9/20",
        "shot-2": "9/20",
        "shot-3": "9/20",
    }


# --- ranking edge cases ------------------------------------------------------------------


def test_equal_prices_keep_the_better_result():
    raw = keep(raw_evidence(), "Swift v1", "Orbit v2", "Glass v3")
    by_model(raw, "quotes", "swift/v1")["rate"] = "0.09"  # Swift now costs what Orbit does
    c = run(raw)
    assert status_of(c, "Swift v1") == "dominated"
    assert [o.candidate.route.label for o in c.options] == ["Orbit v2", "Glass v3"]
    assert [o.key for o in c.options] == ["1", "3"]


def test_equal_scores_keep_the_cheaper_model():
    raw = keep(raw_evidence(), "Swift v1", "Orbit v2", "Glass v3")
    by_model(raw, "evaluations", "glass/v3")["cases"] = by_model(raw, "evaluations", "orbit/v2")[
        "cases"
    ]
    c = run(raw)
    assert status_of(c, "Glass v3") == "dominated"
    assert [(o.key, o.candidate.route.label) for o in c.options] == [
        ("1", "Swift v1"),
        ("3", "Orbit v2"),
    ]


def test_identical_cost_and_quality_keep_one_model_by_the_stable_order():
    raw = keep(raw_evidence(), "Swift v1", "Lumen v1", "Glass v3")
    by_model(raw, "quotes", "lumen/v1")["rate"] = "0.07"
    by_model(raw, "evaluations", "lumen/v1")["cases"] = by_model(raw, "evaluations", "swift/v1")[
        "cases"
    ]
    c = run(raw)
    # MuAPI (A) comes before a specialist (C) in the platform priority.
    assert c.option("1").candidate.route.label == "Swift v1"
    assert status_of(c, "Lumen v1") == "tied"


def test_identical_repeated_records_collapse_and_conflicting_ones_raise():
    raw = raw_evidence()
    raw["routes"].append(copy.deepcopy(raw["routes"][0]))
    raw["quotes"].append(copy.deepcopy(raw["quotes"][0]))
    assert rows(run(raw)) == [tuple(w) for w in WINNERS]

    conflict = raw_evidence()
    twin = copy.deepcopy(conflict["quotes"][0])
    twin["rate"] = "0.01"
    conflict["quotes"].append(twin)
    with pytest.raises(EvidenceError, match="two different quote"):
        run(conflict)


def test_one_model_winning_both_extremes_is_shown_once_as_1():
    raw = keep(raw_evidence(), "Swift v1", "Orbit v2", "Glass v3")
    by_model(raw, "evaluations", "swift/v1")["cases"] = by_model(raw, "evaluations", "glass/v3")[
        "cases"
    ]
    c = run(raw)
    assert [(o.key, o.labels) for o in c.options] == [("1", (LABELS[1], LABELS[3]))]
    text = render(c)
    assert "| **1 · Lowest cost · Best measured quality · Recommended** |" in text
    assert "It is both the lowest-cost and the best-measured model" in text
    assert "Reply **1** to choose it" in text


def test_a_nonpositive_gain_keeps_option_2_but_recommends_1():
    raw = keep(raw_evidence(), "Swift v1", "Prism v2", "Glass v3")
    # Prism: 90 passes for $1.65 -> 8/13 of the quality for 60/75 of the cost.
    c = run(raw)
    assert [o.key for o in c.options] == ["1", "2", "3"]
    assert c.option("2").gain == Fraction(8, 13) - Fraction(60, 75) < 0
    assert c.recommended == "1"
    text = render(c)
    assert text.startswith("I recommend **1**. Option 2 passed 8 more shots out of 100")
    assert "no larger than its share of the extra cost" in text


def test_missing_tiers_are_never_filled_or_renumbered():
    raw = keep(raw_evidence(), "Swift v1", "Glass v3", "Halo v4")
    c = run(raw)
    assert [(o.key, o.candidate.route.label) for o in c.options] == [
        ("1", "Swift v1"),
        ("3", "Glass v3"),
    ]
    assert c.recommended == "1"
    assert "Reply **1** or **3**" in render(c)
    assert resolve_reply(c.snapshot(subject=SUBJECT), "use 2").kind == "clarify"


@pytest.mark.parametrize(
    "preference, recommended", [("lowest_cost", "1"), ("highest_quality", "3"), (None, "2")]
)
def test_an_explicit_preference_changes_only_the_recommendation(preference, recommended):
    c = run(preference=preference)
    assert rows(c) == [tuple(w) for w in WINNERS]
    assert c.recommended == recommended


# --- routes, aliases, pins and catalogs ---------------------------------------------------


def test_aliases_of_one_model_collapse_to_the_cheapest_route():
    raw = raw_evidence()
    raw["routes"].append(
        route(
            "Orbit 2", "studio/orbit-2", "replicate", "D", "video", "acct-d", canonical="orbit/v2"
        )
    )
    raw["quotes"].append(quote("studio/orbit-2", "D", "video", qid="q-d-orbit", rate="0.10"))
    raw["catalogs"]["D"][0]["models"].append("studio/orbit-2")
    raw["accounts"][3]["currency"] = "usd"
    by_model(raw, "quotes", "halo/v4").update(
        currency="usd", rate="0.13", usd_per_credit=None, conversion_source=None
    )
    c = run(raw)
    assert rows(c) == [tuple(w) for w in WINNERS]
    assert status_of(c, "Orbit 2") == "duplicate"

    # The same model at the same price on two platforms: the platform priority keeps A.
    by_model(raw, "quotes", "studio/orbit-2")["rate"] = "0.09"
    assert run(raw).option("2").candidate.route.server == "A"
    # Cheaper elsewhere: the cheaper route serves option 2.
    by_model(raw, "quotes", "studio/orbit-2")["rate"] = "0.085"
    assert run(raw).option("2").candidate.route.server == "D"


def test_a_pinned_model_is_quoted_on_its_own_even_without_a_benchmark():
    raw = raw_evidence()
    raw["workload"]["model"] = "lumen/v1"
    raw["evaluations"] = [e for e in raw["evaluations"] if e["model"] != "lumen/v1"]
    c = run(raw)
    assert c.mode == "pinned"
    assert [(o.key, o.labels, o.candidate.route.label) for o in c.options] == [
        ("1", (PINNED_LABEL,), "Lumen v1")
    ]
    text = render(c)
    assert "You asked for Lumen v1" in text and "not measured" in text
    assert "Reply **1** to choose it" in text


def test_an_incomplete_catalog_scopes_the_comparison_to_the_verified_set():
    raw = raw_evidence()
    raw["catalogs"]["B"] = [{"models": ["dash/v1"], "next": "page-2"}]
    c = run(raw)
    assert status_of(c, "Glass v3") == PENDING
    assert [o.candidate.route.label for o in c.options] == ["Swift v1", "Orbit v2", "Halo v4"]
    assert any("B's catalog was incomplete" in g for g in c.gaps)
    text = render(c)
    assert "2 credits/s" in text and "D bills in credits at 15 credits per USD" in text


def test_a_forged_model_id_is_never_offered():
    raw = raw_evidence()
    raw["routes"].append(route("Nova v9", "nova/v9", "muapi", "A", "render", "acct-a"))
    raw["quotes"].append(quote("nova/v9", "A", "render", rate="0.01"))
    raw["evaluations"].append(evaluation("nova/v9", 100))
    c = run(raw)
    assert rows(c) == [tuple(w) for w in WINNERS]
    nova = next(e for e in c.exclusions if e.label == "Nova v9")
    assert nova.status == BLOCKED and "does not list the model" in " ".join(nova.reasons)


def test_records_for_models_or_routes_not_in_the_live_catalog_are_rejected():
    raw = raw_evidence()
    raw["evaluations"].append(evaluation("ghost/v1", 100))
    raw["quotes"].append(quote("ghost/v1", "A", "render"))
    c = run(raw)
    rejected = {e.model: e.reasons for e in c.rejected}
    assert "matches no model" in rejected["ghost/v1"][0] or "no route" in " ".join(
        rejected["ghost/v1"]
    )
    assert {e.label for e in c.rejected} >= {"quote q-ghost-v1", "Product Orbit v1 review"}
    assert rows(c) == [tuple(w) for w in WINNERS]


def test_a_tool_that_picks_its_model_silently_is_excluded():
    raw = raw_evidence()
    raw["routes"].append(route("Auto", None, "muapi", "A", "render-auto", "acct-a"))
    c = run(
        raw,
        inv=inventory(
            tools={
                "A": ["render", "render-auto"],
                "B": ["create"],
                "C": ["generate"],
                "D": ["video"],
            }
        ),
    )
    assert (
        "picks its model silently" in next(e for e in c.exclusions if e.label == "Auto").reasons[0]
    )


# --- evidence about quality -----------------------------------------------------------------


def test_no_evaluations_lists_three_prices_unnumbered_as_quality_unverified():
    raw = raw_evidence()
    raw["evaluations"] = []
    c = run(raw)
    assert c.mode == "quality_unverified"
    assert [(o.number, o.candidate.route.label) for o in c.options] == [
        (None, "Dash v1"),
        (None, "Swift v1"),
        (None, "Lumen v1"),
    ]
    text = render(c)
    assert "| Model · MCP server / tool | Quality |" in text
    assert text.count("quality unverified") == 3
    assert "Reply **" not in text and "name the model you want" in text
    snap = c.snapshot(subject=SUBJECT)
    assert resolve_reply(snap, "Use Swift v1").kind == "clarify"
    chosen = resolve_reply(snap, "Use Swift v1", opt_in_unverified=True)
    assert (chosen.kind, chosen.key) == ("selected", "swift/v1")


def test_a_known_failure_stays_excluded_when_other_models_lack_evidence():
    raw = keep(raw_evidence(), "Dash v1", "Swift v1")
    by_model(raw, "evaluations", "swift/v1")["evaluated_on"] = "2025-01-01"  # too old
    c = run(raw)
    assert status_of(c, "Dash v1") == "below_requirement"
    assert c.mode == "quality_unverified"
    assert [o.candidate.route.label for o in c.options] == ["Swift v1"]
    assert "Dash v1" not in render(c)


def test_partial_evidence_ranks_the_supported_models_and_names_the_gap():
    raw = raw_evidence()
    raw["evaluations"] = [e for e in raw["evaluations"] if e["model"] != "glass/v3"]
    c = run(raw)
    assert [o.candidate.route.label for o in c.options] == ["Swift v1", "Orbit v2", "Halo v4"]
    assert "Glass v3 on B / create has no comparable evaluation" in render(c)


@pytest.mark.parametrize(
    "change, reason",
    [
        ({"evaluated_on": "2026-01-02"}, "older than 180 days"),
        ({"evaluated_on": "2026-12-21"}, "in the future"),
        ({"settings": {"aspect_ratio": "9:16", "resolution": "720p", "audio": False}}, "720p"),
        ({"task": "bottle-spin"}, "task"),
        ({"operation": "image_to_video"}, "measured image_to_video"),
    ],
)
def test_stale_or_incompatible_evaluations_are_rejected(change, reason):
    raw = raw_evidence()
    by_model(raw, "evaluations", "glass/v3").update(change)
    c = run(raw)
    assert "Glass v3" not in [o.candidate.route.label for o in c.options]
    assert any(reason in " ".join(e.reasons) for e in c.rejected)


def test_too_few_cases_are_rejected_by_the_policy():
    raw = keep(raw_evidence(), "Swift v1", "Orbit v2")
    for ev in raw["evaluations"]:
        ev["cases"] = ev["cases"][:40]
    c = run(raw)
    assert c.mode == "quality_unverified"
    assert all("at least 50" in " ".join(e.reasons) for e in c.rejected)


@pytest.mark.parametrize(
    "change, message",
    [
        ({"cases": []}, "no case results"),
        ({"cases": None, "passed": 95, "total": 100}, "no case results"),
        ({"passed": 99}, "claims passed=99"),
        ({"verified": True}, "unknown fields"),
        ({"source": "trust me"}, "retrievable URL"),
    ],
)
def test_a_score_or_flag_without_case_results_proves_nothing(change, message):
    raw = raw_evidence()
    ev = by_model(raw, "evaluations", "glass/v3")
    ev.update(change)
    if ev.get("cases") is None:
        del ev["cases"]
    with pytest.raises(EvidenceError, match=message):
        run(raw)


def test_two_runs_of_one_model_or_different_test_cases_are_refused():
    raw = raw_evidence()
    rerun = copy.deepcopy(by_model(raw, "evaluations", "glass/v3"))
    rerun["id"] = "ev-glass-rerun"
    raw["evaluations"].append(rerun)
    with pytest.raises(EvidenceError, match="one reviewed run per model"):
        run(raw)

    raw = raw_evidence()
    ev = by_model(raw, "evaluations", "glass/v3")
    ev["cases"][0]["id"] = "shot-999"
    with pytest.raises(EvidenceError, match="same cases"):
        run(raw)


def test_a_project_review_outranks_a_newer_benchmark_and_a_choice_can_name_one():
    raw = raw_evidence()
    for _label, canonical, *_rest, passes in MODELS:
        bench = evaluation(
            canonical,
            min(100, passes + (10 if canonical == "dash/v1" else 0)),
            id=f"bench-{canonical}",
            title="Vendor orbit benchmark",
            source_kind="reviewed_benchmark",
            rubric="vendor-rubric/2",
            evaluated_on="2026-12-15",
        )
        raw["evaluations"].append(bench)
    c = run(raw)
    assert c.protocol == ("product-orbit", "product-orbit-rubric/1", "product-orbit-shots/1")
    assert rows(c) == [tuple(w) for w in WINNERS]

    chosen = run(raw, protocol=("product-orbit", "vendor-rubric/2", "product-orbit-shots/1"))
    assert chosen.option("1").candidate.route.label == "Dash v1"  # 89 passes there
    with pytest.raises(EvidenceError, match="requested protocol"):
        run(raw, protocol=("product-orbit", "missing/1", "x"))


def test_a_local_review_artifact_is_checked_against_its_hash(tmp_path):
    raw = raw_evidence()
    ev = by_model(raw, "evaluations", "glass/v3")
    artifact = {"model": "glass/v3", "task": "product-orbit", "cases": ev.pop("cases")}
    data = json.dumps(artifact).encode()
    (tmp_path / "reviews").mkdir()
    (tmp_path / "reviews" / "glass.json").write_bytes(data)
    ev["source"] = "reviews/glass.json"
    ev["artifact"] = {"path": "reviews/glass.json", "sha256": hashlib.sha256(data).hexdigest()}
    c = compare(
        load_evidence(raw, base_dir=tmp_path),
        inventory=inventory(),
        usable_budget_usd=BUDGET,
        now=NOW,
        policy=POLICY,
    )
    assert rows(c) == [tuple(w) for w in WINNERS]

    (tmp_path / "reviews" / "glass.json").write_bytes(data.replace(b"passed", b"failed", 1))
    with pytest.raises(EvidenceError, match="does not match its hash"):
        load_evidence(raw, base_dir=tmp_path)


@pytest.mark.parametrize("bad", ["NaN", "inf", "-0.01", float("nan"), True, "abc"])
def test_non_finite_or_negative_numbers_are_refused(bad):
    raw = raw_evidence()
    raw["quotes"][0]["rate"] = bad
    with pytest.raises(EvidenceError):
        run(raw)


def test_the_policy_defaults_are_versioned_and_never_weakened():
    policy = EvaluationPolicy()
    assert policy.version == POLICY_VERSION == "hosted-video-eval/1"
    assert (policy.min_cases, policy.min_pass_rate, policy.max_age.days) == (
        50,
        Fraction(1, 2),
        180,
    )
    assert policy.max_critical_failures is None
    assert policy.source_precedence == ("project_review", "reviewed_benchmark")
    assert policy.max_quote_age == timedelta(hours=2)
    looser = policy.stricter(min_pass_rate="0.3", min_cases=10, max_age=timedelta(days=400))
    assert looser == policy
    strict = policy.stricter(min_pass_rate="0.9", max_critical_failures=0)
    assert strict.min_pass_rate == Fraction(9, 10) and strict.max_critical_failures == 0


def test_critical_failures_exclude_a_model_when_the_user_sets_a_limit():
    raw = raw_evidence()
    ev = by_model(raw, "evaluations", "glass/v3")
    for case in ev["cases"][-3:]:
        case["critical"] = True
    c = run(raw, policy=POLICY.stricter(max_critical_failures=2))
    assert status_of(c, "Glass v3") == "below_requirement"
    assert c.option("3").candidate.route.label == "Halo v4"


# --- explicit constraints: criteria, speed and reliability are pass/fail checks ---------------


def timed(raw, seconds="60", **slow):
    """Time every delivered case at ``seconds``; ``slow`` maps a model to its count of
    delivered cases that took 200 seconds instead."""
    for ev in raw["evaluations"]:
        delivered = [c for c in ev["cases"] if c["outcome"] != "generation_failed"]
        late = slow.get(ev["model"].split("/")[0], 0)
        for i, case in enumerate(delivered):
            case["seconds"] = "200" if i < late else seconds
    return raw


def test_the_new_requirements_default_off_and_are_never_weakened():
    policy = EvaluationPolicy()
    assert policy.required_criteria == frozenset()
    assert policy.max_job_seconds is None and policy.max_generation_failure_rate is None
    assert policy.on_time_share == Fraction(9, 10)
    assert policy.requirements == []
    strict = policy.stricter(
        required_criteria=["flicker"], max_job_seconds=60, max_generation_failure_rate="0.02"
    )
    looser = strict.stricter(
        required_criteria=["camera movement"],
        max_job_seconds=120,
        max_generation_failure_rate="0.5",
    )
    assert looser.required_criteria == {"flicker", "camera movement"}
    assert looser.max_job_seconds == 60 and looser.max_generation_failure_rate == Fraction(1, 50)
    assert looser.requirements == [
        "camera movement and flicker measured",
        "results within 60 seconds",
        "at most 2% failed generations",
    ]
    with pytest.raises(EvidenceError):
        EvaluationPolicy(on_time_share=Fraction(3, 2))
    with pytest.raises(EvidenceError):
        EvaluationPolicy(max_generation_failure_rate=2)


def test_a_required_criterion_the_evaluations_measure_changes_nothing():
    assert rows(run(policy=POLICY.stricter(required_criteria=["flicker"]))) == WINNERS


def test_a_required_criterion_no_evaluation_measures_ranks_nothing():
    c = run(policy=POLICY.stricter(required_criteria=["reference fidelity"]))
    assert c.mode == "quality_unverified"
    assert all("does not measure reference fidelity" in r.reasons for r in c.rejected)
    assert (
        "Nothing measured shows whether they meet your other requirements: "
        "reference fidelity measured." in render(c)
    )


def test_a_speed_limit_needs_timed_cases_and_is_a_pass_fail_check():
    c = run(timed(raw_evidence(), glass=9), policy=POLICY.stricter(max_job_seconds=120))
    assert [(o.key, o.candidate.route.label) for o in c.options] == [
        ("1", "Swift v1"),
        ("2", "Orbit v2"),
        ("3", "Halo v4"),
    ]
    glass = next(e for e in c.exclusions if e.label == "Glass v3")
    assert glass.status == "below_requirement"
    assert glass.reasons == (
        "89/100 shots arrived within 120 seconds; the brief needs at least 90/100",
    )
    assert c.option("2").gain == Fraction(59, 114)
    assert "In those tests each delivered at least 98 of the 100 shots within 120 seconds." in (
        render(c)
    )
    assert "within 120 seconds" not in render(run())  # no limit, no speed claim


def test_an_untimed_evaluation_is_not_ranked_under_a_speed_limit():
    raw = timed(raw_evidence())
    del by_model(raw, "evaluations", "prism/v2")["cases"][0]["seconds"]
    c = run(raw, policy=POLICY.stricter(max_job_seconds=120))
    assert status_of(c, "Prism v2") == "unmeasured"
    assert any(g.startswith("Prism v2 on C / generate lacks a measurement") for g in c.gaps)
    assert rows(c) == WINNERS

    qualifying = keep(raw_evidence(), "Swift v1", "Orbit v2", "Glass v3")  # none was timed
    none = run(qualifying, policy=POLICY.stricter(max_job_seconds=120))
    assert none.mode == "none" and not none.options
    assert "share a reviewed evaluation that measures what the brief requires" in render(none)


def test_a_reliability_limit_counts_failed_generations():
    assert rows(run(policy=POLICY.stricter(max_generation_failure_rate="2/100"))) == WINNERS
    raw = raw_evidence()
    by_model(raw, "evaluations", "orbit/v2")["cases"] = fixture_cases(92, generation_failed=3)
    c = run(raw, policy=POLICY.stricter(max_generation_failure_rate="2/100"))
    orbit = next(e for e in c.exclusions if e.label == "Orbit v2")
    assert orbit.reasons == ("3/100 shots failed to generate; the brief allows at most 2/100",)
    assert [(o.key, o.candidate.route.label) for o in c.options] == [
        ("1", "Swift v1"),
        ("2", "Lumen v1"),
        ("3", "Glass v3"),
    ]
    assert c.option("2").gain == Fraction(2, 65)
    assert "In those tests none failed to generate more than 2 of the 100 shots." in render(c)


def test_a_pinned_model_names_each_requirement_it_does_not_meet():
    raw = raw_evidence()
    raw["workload"]["model"] = "glass/v3"
    c = run(raw, policy=POLICY.stricter(max_job_seconds=120))
    assert c.mode == "pinned"
    assert c.gaps == (
        "Glass v3 does not meet the brief: the evaluation did not time every delivered shot; "
        "the brief needs results within 120 seconds.",
    )


def test_case_times_are_validated():
    raw = raw_evidence()
    by_model(raw, "evaluations", "orbit/v2")["cases"][0]["seconds"] = "-1"
    with pytest.raises(EvidenceError, match="seconds"):
        load_evidence(raw)


# --- prices -----------------------------------------------------------------------------------


def test_billing_minimums_increments_and_fees_apply_per_job():
    q = Quote(
        id="q",
        server="A",
        tool="render",
        model="orbit/v2",
        operation="video_generation",
        source="A/pricing",
        source_kind="pricing_tool",
        checked_at=NOW,
        unit="second",
        rate="0.09",
        minimum_units="8",
    )
    assert job_usd(q, Job("s", "5")) == Fraction(72, 100)
    stepped = Quote(**{**q.__dict__, "minimum_units": "0", "increment": "4"})
    assert job_usd(stepped, Job("s", "5")) == Fraction(72, 100)  # 5 s billed as 8 s
    fee = Quote(**{**q.__dict__, "minimum_units": "0", "fee_per_job": "0.05"})
    assert job_usd(fee, Job("s", "5")) == Fraction(50, 100)
    per_job = Quote(**{**q.__dict__, "unit": "job", "rate": "0.40", "minimum_units": "0"})
    assert job_usd(per_job, Job("s", "5", outputs=2)) == Fraction(40, 100)
    per_output = Quote(**{**per_job.__dict__, "unit": "output"})
    assert job_usd(per_output, Job("s", "5", outputs=2)) == Fraction(80, 100)


def test_a_billing_minimum_changes_the_ranking_inputs():
    raw = raw_evidence()
    by_model(raw, "quotes", "orbit/v2")["minimum_units"] = "8"  # $2.16 for three shots
    c = run(raw)
    assert status_of(c, "Orbit v2") == "dominated"
    assert c.option("2").candidate.route.label == "Lumen v1"
    assert "A / render bills at least" not in render(c)  # Orbit is not displayed


def test_an_upper_bound_price_is_labelled_with_its_assumptions():
    raw = raw_evidence()
    by_model(raw, "quotes", "glass/v3").update(
        upper_bound=True, assumptions="the longest allowed render time per shot."
    )
    text = render(run(raw))
    assert "**up to $1.80**" in text
    assert "Option 3's price is an upper bound: the longest allowed render time per shot." in text


def test_a_server_default_that_differs_from_the_brief_blocks_the_route():
    raw = raw_evidence()
    r = by_model(raw, "routes", "glass/v3")
    r["accepts"] = ["aspect_ratio", "audio"]
    r["defaults"] = {"resolution": "720p"}
    c = run(raw)
    glass = next(e for e in c.exclusions if e.label == "Glass v3")
    assert glass.status == BLOCKED and "resolution='720p'" in glass.reasons[0]


def test_a_quote_for_other_settings_than_the_tool_sends_is_not_comparable():
    raw = raw_evidence()
    r = by_model(raw, "routes", "glass/v3")
    r["accepts"] = ["aspect_ratio", "audio"]
    r["defaults"] = {"resolution": "1080p", "fps": 30}
    by_model(raw, "quotes", "glass/v3")["settings"] = {
        **r["defaults"],
        "aspect_ratio": "9:16",
        "audio": False,
        "fps": 24,
    }
    c = run(raw)
    glass = next(e for e in c.exclusions if e.label == "Glass v3")
    assert glass.status == PENDING and "fps=24" in " ".join(glass.reasons)


@pytest.mark.parametrize(
    "change",
    [
        {"checked_at": "2026-12-20T11:00:00+00:00"},  # no expiry and older than two hours
        {"expires_at": "2026-12-20T14:06:00+00:00"},  # expired
    ],
)
def test_stale_quotes_are_never_selectable(change):
    raw = raw_evidence()
    by_model(raw, "quotes", "orbit/v2").update(change)
    c = run(raw)
    assert status_of(c, "Orbit v2") == PENDING
    assert "Orbit v2" not in [o.candidate.route.label for o in c.options]


def test_credits_without_a_documented_conversion_stay_pending():
    raw = raw_evidence()
    by_model(raw, "quotes", "halo/v4").pop("usd_per_credit")
    by_model(raw, "quotes", "halo/v4").pop("conversion_source")
    assert status_of(run(raw), "Halo v4") == PENDING


def test_insufficient_credits_and_budget_are_checked_per_alternative():
    raw = raw_evidence()
    raw["accounts"][1]["balance"] = "1.00"  # B cannot pay for Glass ($1.80)
    c = run(raw)
    assert status_of(c, "Glass v3") == BLOCKED
    assert c.option("3").candidate.route.label == "Halo v4"

    c = run(budget="1.50")  # each alternative against the same usable budget
    assert [o.candidate.route.label for o in c.options] == ["Swift v1", "Lumen v1", "Orbit v2"]
    assert status_of(c, "Glass v3") == BLOCKED


def test_policies_and_missing_authorization_exclude_every_paid_route():
    c = run(constraints={"no_paid": True})
    assert c.mode == "none" and c.options == ()
    text = render(c, capabilities=CAPABILITIES)
    assert text.startswith("No hosted video model qualifies for this brief yet.")
    assert "connect or authorize" in text

    unauthorized = inventory(A={"authorized": None})
    c = run(inv=unauthorized)
    assert status_of(c, "Swift v1") == PENDING and status_of(c, "Orbit v2") == PENDING


def test_the_host_fit_is_ignored_by_this_comparison():
    raw = raw_evidence()
    for r in raw["routes"]:
        r["fit"] = 1.0 if r["model"] == "prism/v2" else 0.0
    assert rows(run(raw)) == [tuple(w) for w in WINNERS]
