"""Remake plan checks: what is due at each stage, and what may never pass."""

from __future__ import annotations

import copy

import pytest

from storytold_video.planning.remake_plan import (
    RemakePlanError,
    check_remake_plan,
    mapping_sha256,
    narration_fit,
    validate_remake_plan,
)
from tests.remake.conftest import (
    REFERENCE_BYTES,
    brief,
    context,
    edit_decisions,
    full_plan,
    observations,
    proposal_plan,
)


def codes(result, kind="errors"):
    return [e["code"] for e in result[kind]]


@pytest.mark.parametrize("stage", ["proposal", "script", "scene_plan", "assets", "edit"])
def test_the_fixture_passes_every_stage_up_to_the_edit(stage, project):
    plan = proposal_plan() if stage == "proposal" else full_plan()
    result = check_remake_plan(plan, stage=stage, context=context(project))
    assert result["errors"] == []


def test_links_not_due_yet_are_never_required(project):
    result = check_remake_plan(proposal_plan(), stage="proposal", context=context(project))
    assert result["errors"] == [] and result["warnings"] == []
    early = check_remake_plan(full_plan(), stage="proposal", context=context(project))
    assert early["errors"] == []
    assert set(codes(early, "warnings")) == {"not_due"}


def test_an_observed_event_left_unaccounted_for_is_a_gap(project):
    plan = proposal_plan()
    plan["moments"] = [m for m in plan["moments"] if m["id"] != "M2"]
    result = check_remake_plan(plan, stage="proposal", context=context(project))
    assert codes(result) == ["coverage_gap"]
    assert "'E2'" in result["errors"][0]["message"]


def test_an_approved_omission_is_not_a_missing_implementation(project):
    plan = proposal_plan()
    pause = next(m for m in plan["moments"] if m["id"] == "M2")
    pause["intent"] = "omit"
    result = check_remake_plan(plan, stage="proposal", context=context(project))
    assert codes(result) == ["omission_unapproved"]
    pause["omission_approval"] = {"decision_ref": "dec-7", "note": "user dropped the pause"}
    assert check_remake_plan(plan, stage="proposal", context=context(project))["errors"] == []


def test_an_adapted_moment_says_what_it_becomes(project):
    plan = proposal_plan()
    del plan["moments"][2]["translation"]
    assert codes(check_remake_plan(plan, stage="proposal", context=context(project))) == [
        "translation_missing"
    ]


def test_duplicate_ids_unknown_events_and_contradicting_orders_are_rejected(project):
    plan = full_plan()
    plan["moments"].append(copy.deepcopy(plan["moments"][0]))
    plan["moments"][1]["source_event_ids"] = ["E2", "E99"]
    plan["ordering"].append({"before": "M4", "after": "M3"})
    plan["ordering"].append({"before": "M1", "after": "M42"})
    result = check_remake_plan(plan, stage="proposal", context=context(project))
    assert {"duplicate_id", "dangling_link", "ordering"} <= set(codes(result))


def test_the_plan_binds_to_the_analysed_reference_and_its_revision(project):
    other = observations()
    other["source"]["sha256"] = "0" * 64
    result = check_remake_plan(
        proposal_plan(),
        stage="proposal",
        context=context(project, video_analysis_brief=brief(other)),
    )
    assert "stale_reference" in codes(result)
    newer = observations()
    newer["revision"] = 3
    result = check_remake_plan(
        proposal_plan(),
        stage="proposal",
        context=context(project, video_analysis_brief=brief(newer)),
    )
    assert codes(result) == ["stale_observations"]


def test_a_failed_analysis_cannot_ground_a_remake(project):
    failed = observations()
    failed["events"] = []
    failed["source"]["sha256"] = None
    result = check_remake_plan(
        proposal_plan(),
        stage="proposal",
        context=context(project, video_analysis_brief=brief(failed)),
    )
    assert {"reference_unhashed", "no_events"} <= set(codes(result))
    bare = brief()
    del bare["observations"]
    result = check_remake_plan(
        proposal_plan(), stage="proposal", context=context(project, video_analysis_brief=bare)
    )
    assert codes(result) == ["observations_missing"]


def test_a_due_link_must_resolve(project):
    plan = full_plan()
    plan["moments"][0]["scene_ids"] = ["sc404"]
    del plan["moments"][1]["script_section_ids"]
    result = check_remake_plan(plan, stage="scene_plan", context=context(project))
    assert {"dangling_link", "coverage_gap"} <= set(codes(result))


def test_reversed_causal_order_in_the_planned_timing_is_rejected(project):
    plan = full_plan()
    plan["ordering"] = [{"before": "M4", "after": "M3", "relation": "after_end"}]
    result = check_remake_plan(plan, stage="scene_plan", context=context(project))
    assert "ordering" in codes(result)


def test_a_required_moment_that_collapses_is_rejected_unless_optional(project):
    plan = full_plan()
    obs = observations()
    obs["events"].append(
        {
            "id": "E9",
            "kind": "detail",
            "interval": {"start": 161, "end": 162, "unit": "frame"},
            "description": "flash",
            "basis": "agent_observation",
        }
    )
    plan["moments"][0]["source_event_ids"] = ["E9"]
    plan["moments"].append(
        {
            "id": "M7",
            "source_event_ids": ["E1"],
            "intent": "preserve",
            "required": True,
            "reason": "hook",
        }
    )
    ctx = context(project, video_analysis_brief=brief(obs))
    assert "event_collapsed" in codes(check_remake_plan(plan, stage="scene_plan", context=ctx))
    plan["moments"][0]["required"] = False
    assert "event_collapsed" not in codes(check_remake_plan(plan, stage="scene_plan", context=ctx))


def test_scene_fit_can_be_waived_by_a_recorded_exception(project):
    plan = full_plan()
    plan["moments"][3]["scene_ids"] = ["sc1"]
    result = check_remake_plan(plan, stage="scene_plan", context=context(project))
    assert "scene_fit" in codes(result, "warnings")
    plan["exceptions"] = [
        {"id": "x1", "moment_id": "M4", "rule": "scene_fit", "decision_ref": "dec-9"}
    ]
    result = check_remake_plan(plan, stage="scene_plan", context=context(project))
    assert "scene_fit" not in codes(result, "warnings")


def test_an_asset_with_the_reference_content_is_rejected(project):
    ctx = context(project)
    copy_of_reference = project / "assets" / "renamed.mp4"
    copy_of_reference.write_bytes(REFERENCE_BYTES)
    ctx["asset_manifest"]["assets"].append(
        {
            "id": "sneaky",
            "type": "video",
            "path": str(copy_of_reference),
            "source_tool": "user_supplied",
            "scene_id": "sc1",
        }
    )
    result = check_remake_plan(full_plan(), stage="assets", context=ctx)
    assert codes(result) == ["reference_reused"]


def test_a_missing_reveal_cannot_pass_the_edit(project):
    plan = full_plan()
    del plan["moments"][3]["bindings"]
    result = check_remake_plan(plan, stage="edit", context=context(project))
    assert "coverage_gap" in codes(result)
    with pytest.raises(RemakePlanError, match="M4: not bound"):
        validate_remake_plan(plan, stage="edit", context=context(project))


def test_a_valid_edit_with_the_beam_before_the_press_is_rejected_with_its_repair(project):
    ctx = context(project, edit_decisions=edit_decisions(["C1", "C3", "C2", "C4", "C5", "C6"]))
    result = check_remake_plan(full_plan(), stage="edit", context=ctx)
    ordering = [e for e in result["errors"] if e["code"] == "ordering"]
    assert ordering and ordering[0]["moment_id"] == "M4"
    assert ordering[0]["repair"] == (
        "Move the beam onset after the thumb press in cut C3, then inspect the join again."
    )


def test_binding_problems_are_named(project):
    plan = full_plan()
    plan["moments"][0]["bindings"] = [{"layer": "picture", "cut_id": "C404"}]
    plan["moments"][1]["bindings"] = [
        {
            "layer": "picture",
            "cut_id": "C2",
            "media_interval": {"start_seconds": 9, "end_seconds": 10},
        }
    ]
    plan["moments"][2]["bindings"] = [{"layer": "overlay", "overlay": 3}]
    result = check_remake_plan(plan, stage="edit", context=context(project))
    messages = " | ".join(e["message"] for e in result["errors"])
    assert "C404" in messages and "trimmed away" in messages and "overlay 3" in messages


def test_compose_needs_final_evidence_bound_to_this_plan(project):
    plan = full_plan()
    ctx = context(project)
    assert "evidence_missing" in codes(check_remake_plan(plan, stage="compose", context=ctx))
    remake = {
        "phase": "final",
        "binding": {"mapping_sha256": mapping_sha256(plan)},
        "remake_pass": False,
        "repairs": [{"target": "Revise the beam in cut C3: too early; then inspect it again."}],
    }
    ctx["final_review"] = {"checks": {"remake": remake}}
    assert check_remake_plan(plan, stage="compose", context=ctx)["errors"] == []
    failed = check_remake_plan(plan, stage="compose", context=ctx, require_pass=True)
    assert codes(failed) == ["remake_not_passed"]
    assert "Revise the beam in cut C3" in failed["errors"][0]["message"]
    remake["phase"] = "sample"
    assert codes(check_remake_plan(plan, stage="compose", context=ctx)) == ["evidence_phase"]
    remake["phase"] = "final"
    changed = copy.deepcopy(plan)
    changed["moments"][3]["translation"] = "the beam sweeps a wet road"
    assert codes(check_remake_plan(changed, stage="compose", context=ctx)) == ["stale_evidence"]


def test_notes_and_history_do_not_change_the_mapping_hash():
    plan = full_plan()
    before = mapping_sha256(plan)
    plan["moments"][0]["issues"] = ["grade is a bit warm"]
    plan["history"] = [{"revision": 6, "change": "noted the grade"}]
    plan["revision"] = 6
    assert mapping_sha256(plan) == before


# ------------------------------------------------------------------------------ line fit


def _narrated():
    plan = full_plan()
    plan["audio_design"] = {"narration": "single_narrator", "music": "original"}
    script = {
        "version": "1.0",
        "title": "t",
        "total_duration_seconds": 15,
        "sections": [
            {
                "id": "s5",
                "text": " ".join(["word"] * 12) + ".",
                "start_seconds": 3.75,
                "end_seconds": 5,
            },
            {"id": "s3", "text": "Wait for it.", "start_seconds": 2.5, "end_seconds": 3.75},
            {"id": "s6", "text": "Bright.", "start_seconds": 5, "end_seconds": 6.6},
        ],
    }
    return plan, script


def test_a_line_that_overruns_its_moment_is_reported_with_the_fix():
    plan, script = _narrated()
    plan["moments"][2]["script_section_ids"] = ["s5"]
    fit = narration_fit(plan, script, observations=observations())
    overflow = [f for f in fit["findings"] if f["code"] == "narration_overflow"]
    assert len(overflow) == 1
    row = overflow[0]
    assert row["section_id"] == "s5"
    assert row["needed_seconds"] == 4.8 and row["available_seconds"] == 1.25
    assert "cut it to 3 words or fewer" in row["proposed_fix"]
    assert "never speed the voice up or truncate it" in row["proposed_fix"]


def test_a_measured_duration_replaces_the_estimate():
    plan, script = _narrated()
    plan["moments"][2]["script_section_ids"] = ["s5"]
    fit = narration_fit(plan, script, observations=observations(), measured_seconds={"s5": 1.2})
    assert not [f for f in fit["findings"] if f["code"] == "narration_overflow"]
    assert next(r for r in fit["lines"] if r["section_id"] == "s5")["basis"] == "measured"


def test_speech_over_a_preserved_pause_is_flagged():
    plan, script = _narrated()
    fit = narration_fit(plan, script, observations=observations())
    assert any(
        f["code"] == "narration_over_pause" and f["moment_id"] == "M2" for f in fit["findings"]
    )


def test_music_without_narration_needs_no_line_fit():
    plan, script = _narrated()
    plan["audio_design"] = {"narration": "none", "music": "original"}
    fit = narration_fit(plan, script, observations=observations())
    assert fit["applicable"] is False and fit["lines"] == [] and fit["findings"] == []


def test_dense_captions_are_flagged():
    plan, script = _narrated()
    plan["moments"][2]["caption_space_seconds"] = 0.5
    plan["moments"][2]["script_section_ids"] = ["s5"]
    fit = narration_fit(plan, script, observations=observations())
    assert any(f["code"] == "caption_density" for f in fit["findings"])


def test_the_reference_may_be_used_only_when_declared_as_an_authorized_source(project):
    ctx = context(project)
    own = project / "assets" / "promo_cut.mp4"
    own.write_bytes(REFERENCE_BYTES)
    ctx["asset_manifest"]["assets"].append(
        {
            "id": "own",
            "type": "video",
            "path": str(own),
            "source_tool": "user_supplied",
            "scene_id": "sc1",
        }
    )
    plan = full_plan()
    plan["inputs"].append(
        {
            "id": "own_footage",
            "role": "deliverable_source",
            "path": str(own),
            "sha256": plan["reference"]["source_sha256"],
            "authorization": "unknown",
        }
    )
    assert codes(check_remake_plan(plan, stage="assets", context=ctx)) == ["reference_reused"]
    plan["inputs"][-1]["authorization"] = "user_owned"
    assert check_remake_plan(plan, stage="assets", context=ctx)["errors"] == []


def test_supplied_footage_reviewed_for_the_edit_sits_beside_a_remake(tmp_path):
    from storytold_video.state.checkpoint import write_checkpoint
    from tests.contracts.test_phase0_contracts import sample_artifact

    review = {
        "version": "1.0",
        "files": [{"path": "inputs/product/hero.mp4", "media_type": "video", "reviewed": True}],
        "summary": "Three product shots of the bike light, usable as delivered.",
        "planning_implications": ["hero shot carries the beam reveal"],
    }
    write_checkpoint(
        tmp_path,
        "bike",
        "proposal",
        "awaiting_human",
        {
            "proposal_packet": sample_artifact("proposal_packet"),
            "source_media_review": review,
            "video_analysis_brief": brief(),
            "remake_plan": proposal_plan(),
        },
    )
