"""One remake traced end to end: brief -> checkpoints -> reload -> edit -> compose -> review.

The beam (event E4, moment M4) is followed through every stage. Nothing is rendered by
FilmCraft; receipts are mocked, and only the final review's own probe needs ffmpeg.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from storytold_video.native import filmcraft
from storytold_video.native.timeline import frames_to_seconds, parse_fps
from storytold_video.review import remake_review
from storytold_video.schemas.artifacts import validate_artifact
from storytold_video.state.checkpoint import (
    CheckpointValidationError,
    read_checkpoint,
    write_checkpoint,
)
from storytold_video.tools.video.video_compose import VideoCompose
from tests.contracts.test_phase0_contracts import sample_artifact
from tests.remake.conftest import (
    asset_manifest,
    brief,
    edit_decisions,
    full_plan,
    proposal_plan,
    scene_plan,
    script,
)

PROJECT = "bike-light"


def _final_review(remake):
    return {
        "version": "1.0",
        "output_path": "renders/final.mp4",
        "status": "pass" if remake["remake_pass"] else "revise",
        "checks": {
            "technical_probe": {},
            "visual_spotcheck": {},
            "audio_spotcheck": {},
            "promise_preservation": {},
            "subtitle_check": {},
            "remake": remake,
        },
    }


def _inspect_everything(result, export):
    plan = result["inspection_plan"]
    rows = [
        {
            "kind": "frame",
            "frame": p["frame"],
            "verdict": "ok",
            "phase": "final",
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
            "phase": "final",
            "export_sha256": export,
        }
        for w in plan["audio_windows"]
    ]
    rows += [
        {
            "kind": "moment",
            "moment_id": m["id"],
            "verdict": "ok",
            "phase": "final",
            "export_sha256": export,
        }
        for m in result["moments"]
        if m["required"]
    ]
    return rows


@pytest.fixture
def staged(tmp_path):
    """Checkpoints from proposal to edit, each carrying the plan as it grew."""
    projects = tmp_path / "projects"
    root = projects / PROJECT
    root.mkdir(parents=True)
    write_checkpoint(
        projects,
        PROJECT,
        "proposal",
        "awaiting_human",
        {
            "proposal_packet": sample_artifact("proposal_packet"),
            "video_analysis_brief": brief(),
            "remake_plan": proposal_plan(),
        },
    )
    plan = full_plan()
    manifest = asset_manifest(root)
    for stage, artifacts in (
        ("script", {"script": script()}),
        ("scene_plan", {"scene_plan": scene_plan()}),
        ("assets", {"asset_manifest": manifest}),
        ("edit", {"edit_decisions": edit_decisions()}),
    ):
        write_checkpoint(projects, PROJECT, stage, "completed", {**artifacts, "remake_plan": plan})
    return projects, root, plan, manifest


def test_the_beam_is_traced_from_the_brief_to_a_passing_review(staged):
    projects, root, plan, manifest = staged

    # Reload: the plan read back is the plan written, and it resolves the same way.
    reloaded = read_checkpoint(projects, PROJECT, "edit")["artifacts"]["remake_plan"]
    assert reloaded == plan
    timeline = filmcraft.preview_timeline(
        read_checkpoint(projects, PROJECT, "edit")["artifacts"]["edit_decisions"],
        reloaded["target"]["fps"],
        assets={a["id"]: a for a in manifest["assets"]},
    )
    observations = read_checkpoint(projects, PROJECT, "proposal")["artifacts"][
        "video_analysis_brief"
    ]["observations"]
    export = "a" * 64
    first = remake_review.evaluate(
        reloaded, observations=observations, timeline=timeline, export_sha256=export
    )
    beam = next(m for m in first["moments"] if m["id"] == "M4")
    assert beam["span"] == {"start": 120, "end": 160, "visible_start": 120, "visible_end": 160}
    assert first["remake_pass"] is False

    # Compose cannot complete on uninspected evidence...
    with pytest.raises(CheckpointValidationError, match="REMAKE PLAN \\(compose\\)"):
        write_checkpoint(
            projects,
            PROJECT,
            "compose",
            "completed",
            {
                "render_report": sample_artifact("render_report"),
                "final_review": _final_review(first),
                "remake_plan": plan,
            },
        )
    # ...and can once every planned point was looked at.
    passed = remake_review.evaluate(
        reloaded,
        observations=observations,
        timeline=timeline,
        export_sha256=export,
        inspections=_inspect_everything(first, export),
    )
    assert passed["remake_pass"] is True
    review = _final_review(passed)
    validate_artifact("final_review", review)
    write_checkpoint(
        projects,
        PROJECT,
        "compose",
        "completed",
        {
            "render_report": sample_artifact("render_report"),
            "final_review": review,
            "remake_plan": plan,
        },
    )


def test_a_coverage_gap_is_refused_at_the_proposal_checkpoint(tmp_path):
    plan = proposal_plan()
    plan["moments"] = [m for m in plan["moments"] if m["id"] != "M4"]
    packet = sample_artifact("proposal_packet")
    with pytest.raises(CheckpointValidationError, match="'E4'"):
        write_checkpoint(
            tmp_path,
            PROJECT,
            "proposal",
            "awaiting_human",
            {"proposal_packet": packet, "video_analysis_brief": brief(), "remake_plan": plan},
        )
    # A heartbeat stays writable so a broken run can be inspected and resumed.
    write_checkpoint(
        tmp_path,
        PROJECT,
        "proposal",
        "in_progress",
        {"video_analysis_brief": brief(), "remake_plan": plan},
    )


def test_the_brief_may_live_in_the_projects_artifacts_folder(tmp_path):
    root = tmp_path / PROJECT / "artifacts"
    root.mkdir(parents=True)
    (root / "video_analysis_brief.json").write_text(json.dumps(brief()))
    write_checkpoint(
        tmp_path,
        PROJECT,
        "proposal",
        "awaiting_human",
        {"proposal_packet": sample_artifact("proposal_packet"), "remake_plan": proposal_plan()},
    )


def test_the_beam_before_the_press_is_refused_at_the_edit_checkpoint(staged):
    projects, _, plan, _ = staged
    with pytest.raises(CheckpointValidationError) as caught:
        write_checkpoint(
            projects,
            PROJECT,
            "edit",
            "completed",
            {
                "edit_decisions": edit_decisions(["C1", "C3", "C2", "C4", "C5", "C6"]),
                "remake_plan": plan,
            },
        )
    assert "Move the beam onset after the thumb press in cut C3" in str(caught.value)


def test_approval_gates_still_apply_to_a_remake(tmp_path):
    with pytest.raises(CheckpointValidationError, match="GATE VIOLATION"):
        write_checkpoint(
            tmp_path,
            PROJECT,
            "proposal",
            "completed",
            {"video_analysis_brief": brief(), "remake_plan": proposal_plan()},
            pipeline_type="cinematic",
        )


def test_a_project_without_a_remake_plan_is_unaffected(tmp_path):
    write_checkpoint(
        tmp_path,
        PROJECT,
        "proposal",
        "completed",
        {
            "proposal_packet": sample_artifact("proposal_packet"),
            "video_analysis_brief": sample_artifact("video_analysis_brief"),
        },
    )
    write_checkpoint(
        tmp_path,
        "footage-cut",
        "proposal",
        "completed",
        {"proposal_packet": sample_artifact("proposal_packet")},
    )


# --------------------------------------------------------------- video_compose plan/verify


def _probe(path):
    if str(path).endswith("final.mp4"):
        return {
            "streams": [
                {
                    "codec_type": "video",
                    "width": 160,
                    "height": 90,
                    "avg_frame_rate": "24/1",
                    "nb_frames": "360",
                    "codec_name": "h264",
                },
                {"codec_type": "audio", "sample_rate": "48000", "channels": 2, "codec_name": "aac"},
            ],
            "format": {"duration": "15"},
        }
    return {"format": {"duration": "10"}}


@pytest.fixture
def composed(staged, monkeypatch):
    projects, root, plan, manifest = staged
    (root / "artifacts").mkdir()
    (root / "artifacts" / "remake_plan.json").write_text(json.dumps(plan))
    (root / "artifacts" / "video_analysis_brief.json").write_text(json.dumps(brief()))
    monkeypatch.setattr(filmcraft, "ffprobe", _probe)
    return root, manifest


def _plan(root, manifest, order=None):
    return VideoCompose().execute(
        {
            "operation": "plan",
            "edit_decisions": edit_decisions(order),
            "asset_manifest": manifest,
            "project_dir": str(root),
            "sequence": {"width": 160, "height": 90, "fps": 24},
        }
    )


def test_compose_plan_refuses_the_beam_before_the_press(composed):
    root, manifest = composed
    result = _plan(root, manifest, ["C1", "C3", "C2", "C4", "C5", "C6"])
    assert not result.success
    assert "Move the beam onset after the thumb press in cut C3" in result.error
    assert result.data["blockers"][0]["code"] == "ordering"
    assert not (root / "renders" / "native_composition_plan.json").exists()


def test_compose_without_a_remake_plan_has_no_remake_findings(tmp_path, monkeypatch):
    monkeypatch.setattr(filmcraft, "ffprobe", _probe)
    root = tmp_path / "plain"
    root.mkdir()
    result = _plan(root, asset_manifest(root))
    assert result.success, result.error
    plan = json.loads((root / "renders" / "native_composition_plan.json").read_text())
    assert plan["timeline"]["duration_frames"] == 360


@pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="the final review probes a real fixture video",
)
def test_verify_adds_remake_findings_to_the_final_review(composed):
    root, manifest = composed
    made = _plan(root, manifest)
    assert made.success, made.error
    plan = json.loads((root / "renders" / "native_composition_plan.json").read_text())
    out = root / "renders" / "final.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=15:size=160x90:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=15:sample_rate=48000",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(out),
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )
    Path(plan["project_path"]).write_bytes(b"saved")
    fps = parse_fps(plan["sequence"]["fps"])
    receipts = {
        "pre_export_missing": {"missing": []},
        "export_result": {"job": 1, "offlineMedia": []},
        "reopen_sequence": {
            "durationFrames": plan["expected"]["duration_frames"],
            "clips": plan["expected"]["clips"],
        },
        "reopen_missing": {"missing": []},
        "spot_frames": [
            {"seconds": float(frames_to_seconds(f, fps)), "ok": True}
            for f in plan["expected"]["spot_frames"]
        ],
        "project_sha256": hashlib.sha256(b"saved").hexdigest(),
    }
    first = VideoCompose().execute(
        {"operation": "verify", "plan": plan, "receipts": receipts, "project_dir": str(root)}
    )
    assert first.success, first.error
    review = first.data["final_review"]
    remake = review["checks"]["remake"]
    validate_artifact("final_review", review)
    assert remake["remake_pass"] is False
    # The export is technically fine; the promised moments have not been looked at yet.
    assert (review["status"], review["recommended_action"]) == ("revise", "inspect")
    stored = json.loads((root / "renders" / "remake_review.json").read_text())
    assert stored["current"]["binding"] == remake["binding"]

    export = remake["binding"]["export_sha256"]
    again = VideoCompose().execute(
        {
            "operation": "verify",
            "plan": plan,
            "receipts": receipts,
            "project_dir": str(root),
            "remake_inspections": _inspect_everything(remake, export),
        }
    )
    remake = again.data["final_review"]["checks"]["remake"]
    assert remake["remake_pass"] is True
    assert again.data["final_review"]["status"] == "pass"
    history = json.loads((root / "renders" / "remake_review.json").read_text())["history"]
    assert len(history) == 1 and history[0]["remake_pass"] is False


@pytest.mark.parametrize(
    "transition", [None, {"transition_in": "dissolve", "transition_duration": 0.5}]
)
def test_the_edit_preview_agrees_with_the_composition_plan(composed, transition):
    root, manifest = composed
    edit = edit_decisions()
    if transition:
        edit["cuts"][4].update(transition)  # into the road shot, which carries no ordering
    made = VideoCompose().execute(
        {
            "operation": "plan",
            "edit_decisions": edit,
            "asset_manifest": manifest,
            "project_dir": str(root),
            "sequence": {"width": 160, "height": 90, "fps": 24},
        }
    )
    assert made.success, made.error
    planned = json.loads((root / "renders" / "native_composition_plan.json").read_text())
    preview = filmcraft.preview_timeline(
        edit, "24", assets={a["id"]: a for a in manifest["assets"]}
    )
    assert preview.pop("preview") is True
    assert preview == planned["timeline"]


def test_a_dissolve_that_shows_the_beam_during_the_press_is_refused(composed):
    root, manifest = composed
    edit = edit_decisions()
    edit["cuts"][2].update(transition_in="dissolve", transition_duration=0.5)
    result = VideoCompose().execute(
        {
            "operation": "plan",
            "edit_decisions": edit,
            "asset_manifest": manifest,
            "project_dir": str(root),
            "sequence": {"width": 160, "height": 90, "fps": 24},
        }
    )
    assert not result.success
    blocker = result.data["blockers"][0]
    # A 12-frame centred dissolve shows the beam from frame 114, while the press ends at 120.
    assert blocker["code"] == "ordering" and "frame 114" in blocker["message"]
