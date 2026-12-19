"""Remake review: a valid export passes only when every promised moment was looked at."""

from __future__ import annotations

import json

from storytold_video.native.filmcraft import preview_timeline
from storytold_video.review import remake_review
from tests.remake.conftest import asset_manifest, edit_decisions, full_plan, observations

EXPORT = "e" * 64


def _timeline(project, order=None):
    assets = {a["id"]: a for a in asset_manifest(project)["assets"]}
    return preview_timeline(edit_decisions(order), "24", assets=assets)


def _evaluate(project, inspections=None, **kw):
    kw.setdefault("export_sha256", EXPORT)
    kw.setdefault("timeline", _timeline(project))
    return remake_review.evaluate(
        full_plan(), observations=observations(), inspections=inspections or [], **kw
    )


def _all_inspected(result, phase="final", export=EXPORT, fail=None, note=""):
    plan = result["inspection_plan"]
    rows = [
        {
            "kind": "frame",
            "frame": p["frame"],
            "verdict": "ok",
            "phase": phase,
            "export_sha256": export,
        }
        for p in plan["points"]
    ]
    rows += [
        {
            "kind": "audio_window",
            "moment_id": w["moment_id"],
            "window": {"start_frame": w["start_frame"], "end_frame": w["end_frame"]},
            "verdict": "ok",
            "phase": phase,
            "export_sha256": export,
        }
        for w in plan["audio_windows"]
    ]
    rows += [
        {
            "kind": "moment",
            "moment_id": m["id"],
            "verdict": "fail" if m["id"] == fail else "ok",
            "note": note if m["id"] == fail else "",
            "phase": phase,
            "export_sha256": export,
        }
        for m in full_plan()["moments"]
        if m["required"]
    ]
    return rows


def test_the_inspection_plan_covers_starts_ends_and_joins(project):
    result = _evaluate(project)
    by_frame = {p["frame"]: p for p in result["inspection_plan"]["points"]}
    beam_roles = {
        (f, r["role"]) for f, p in by_frame.items() for r in p["purposes"] if r["moment_id"] == "M4"
    }
    assert {(120, "start"), (159, "last"), (139, "middle")} <= beam_roles
    # Frame 160 is the first frame of the details, not the beam.
    assert {r["moment_id"] for r in by_frame[160]["purposes"] if r["role"] == "start"} == {"M5"}
    # The join between the press and the beam is inspected on both sides.
    assert any(r["role"] == "join_before" for r in by_frame[119]["purposes"])
    assert result["inspection_plan"]["audio_windows"] == [
        {
            "moment_id": "M4",
            "start_frame": 114,
            "end_frame": 166,
            "seconds": [4.75, 6.916666666666667],
        }
    ]
    # One frame serving several moments is listed once.
    assert len(by_frame) == len(result["inspection_plan"]["points"])


def test_an_uninspected_export_cannot_pass(project):
    result = _evaluate(project)
    assert result["technical"]["status"] == "passed"
    assert result["creative"]["status"] == "unresolved"
    assert result["coverage"]["status"] == "incomplete"
    assert result["remake_pass"] is False
    hook = next(f for f in result["creative"]["findings"] if f["moment_id"] == "M1")
    assert (
        hook["message"] == "the hook (M1): not inspected: frame(s) 0, 14, 29; no recorded judgement"
    )


def test_a_fully_inspected_export_passes(project):
    first = _evaluate(project)
    result = _evaluate(project, _all_inspected(first))
    assert result["coverage"]["status"] == "complete"
    assert result["coverage"]["planned_points"] == result["coverage"]["inspected_points"]
    assert result["creative"]["status"] == "met"
    assert result["remake_pass"] is True
    assert [m["status"] for m in result["moments"]] == ["placed"] * 6


def test_a_semantic_failure_with_valid_timestamps_fails_with_a_precise_repair(project):
    first = _evaluate(project)
    rows = _all_inspected(first, fail="M4", note="the beam is lit before the thumb lands")
    result = _evaluate(project, rows)
    assert result["technical"]["status"] == "passed"
    assert result["creative"]["status"] == "not_met"
    assert result["remake_pass"] is False
    assert result["repairs"] == [
        {
            "moment_id": "M4",
            "code": "promise_not_met",
            "target": "Revise the beam in cut C3: the beam is lit before the thumb lands; "
            "then inspect it again.",
        }
    ]


def test_sample_evidence_never_stands_for_the_final_export(project):
    first = _evaluate(project)
    result = _evaluate(project, _all_inspected(first, phase="sample"))
    assert "evidence_phase" in [f["code"] for f in result["technical"]["findings"]]
    assert result["remake_pass"] is False
    sample = _evaluate(project, _all_inspected(first, phase="sample"), phase="sample")
    assert sample["remake_pass"] is True and sample["phase"] == "sample"


def test_inspections_of_another_export_do_not_count(project):
    first = _evaluate(project)
    result = _evaluate(project, _all_inspected(first, export="f" * 64))
    assert "evidence_stale" in [f["code"] for f in result["technical"]["findings"]]
    assert result["coverage"]["status"] == "incomplete"
    assert result["remake_pass"] is False


def test_a_missing_reveal_and_a_reversed_order_fail_technically(project):
    plan = full_plan()
    del plan["moments"][3]["bindings"]
    result = remake_review.evaluate(
        plan, observations=observations(), timeline=_timeline(project), export_sha256=EXPORT
    )
    missing = next(f for f in result["technical"]["findings"] if f["code"] == "moment_missing")
    assert missing["moment_id"] == "M4" and "not an approved omission" in missing["message"]
    reordered = _evaluate(
        project, timeline=_timeline(project, ["C1", "C3", "C2", "C4", "C5", "C6"])
    )
    ordering = next(f for f in reordered["technical"]["findings"] if f["code"] == "ordering")
    assert ordering["repair"] == (
        "Move the beam onset after the thumb press in cut C3, then inspect the join again."
    )
    assert reordered["remake_pass"] is False


def test_an_export_without_a_verified_hash_cannot_hold_findings(project):
    result = _evaluate(project, export_sha256=None)
    assert "export_unverified" in [f["code"] for f in result["technical"]["findings"]]


def test_the_point_bound_makes_coverage_incomplete(project):
    first = _evaluate(project, max_points=5)
    assert first["inspection_plan"]["bounded"] is True
    result = _evaluate(project, _all_inspected(first), max_points=5)
    assert result["coverage"]["status"] == "incomplete"
    assert "coverage_bounded" in [f["code"] for f in result["technical"]["findings"]]
    assert result["remake_pass"] is False


def test_a_moment_beyond_the_export_is_reported(project):
    result = _evaluate(project, duration_frames=300)
    assert "beyond_export" in [f["code"] for f in result["technical"]["findings"]]


def test_findings_go_stale_after_a_recut_and_stay_in_history(project, tmp_path):
    path = tmp_path / "renders" / "remake_review.json"
    path.parent.mkdir()
    first = remake_review.record(path, _evaluate(project))
    assert first["stale"] == []
    recut = _evaluate(
        project,
        timeline=_timeline(project, ["C1", "C2", "C3", "C5", "C4", "C6"]),
        export_sha256="d" * 64,
    )
    second = remake_review.record(path, recut)
    stored = json.loads(path.read_text())
    assert stored["current"]["binding"]["export_sha256"] == "d" * 64
    assert len(stored["history"]) == 1
    assert stored["history"][0]["binding"]["export_sha256"] == EXPORT
    assert second["stale"], "a changed timeline and export must mark earlier findings stale"
    changed = set(second["stale"][0]["changed"])
    assert {"timeline_sha256", "export_sha256"} <= changed
