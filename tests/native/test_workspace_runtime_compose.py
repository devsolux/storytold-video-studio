"""Workspace staging (ported from Storytold), runtime policy and the native video_compose tool."""

from __future__ import annotations

import json

import jsonschema
import pytest

from storytold_video.native import workspace as ws
from storytold_video.native.runtime_policy import UnsupportedRuntimeError, require_native
from storytold_video.tools.video.video_compose import VideoCompose


def test_stage_copies_read_only_and_proves_originals_unchanged(tmp_path):
    original = tmp_path / "src" / "clip.mp4"
    original.parent.mkdir()
    original.write_bytes(b"original bytes")
    root = tmp_path / "work"
    ws.init_workspace(root)
    receipt = ws.stage(root, original)
    staged = root / "inputs" / "clip.mp4"
    assert staged.read_bytes() == b"original bytes" and (staged.stat().st_mode & 0o777) == 0o400
    assert ws.verify_inputs(root)["all_unchanged"]
    original.write_bytes(b"edited elsewhere")
    with pytest.raises(ws.WorkspaceError, match="original changed"):
        ws.verify_inputs(root)
    assert receipt["sha256"] and receipt["os_immutable"] is False


def test_workspace_refuses_adoption_overwrite_and_symlinks(tmp_path):
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(ws.WorkspaceError):
        ws.init_workspace(existing)
    root = tmp_path / "work"
    ws.init_workspace(root)
    src = tmp_path / "a.wav"
    src.write_bytes(b"x")
    ws.stage(root, src)
    with pytest.raises(ws.WorkspaceError, match="overwrite"):
        ws.stage(root, src)
    link = tmp_path / "link.wav"
    link.symlink_to(src)
    with pytest.raises(ws.WorkspaceError, match="symlink"):
        ws.stage(root, link, name="b.wav")
    with pytest.raises(ws.WorkspaceError):
        ws.stage(root, root / "inputs" / "a.wav", name="c.wav")


def test_verify_artifact_claims_only_what_it_checked(tmp_path):
    root = tmp_path / "work"
    ws.init_workspace(root)
    (root / "outputs" / "notes.json").write_text(json.dumps({"ok": True}))
    report = ws.verify_artifact(root, "outputs/notes.json", "json")
    assert report["check_level"] == "parsed"
    assert report["native_reopen_verified"] is False and report["format_fidelity_verified"] is False
    with pytest.raises(ws.WorkspaceError, match="digest mismatch"):
        ws.verify_artifact(root, "outputs/notes.json", "json", expected_sha256="")


def test_only_the_native_runtime_is_accepted():
    require_native({"edit_decisions": {"render_runtime": "native"}})
    with pytest.raises(UnsupportedRuntimeError, match="native FilmCraft timeline"):
        require_native({"edit_decisions": {"render_runtime": "other"}})
    with pytest.raises(UnsupportedRuntimeError):
        require_native({"proposal_packet": {"production_plan": {"render_runtime": "other"}}})
    from storytold_video.schemas.artifacts import validate_artifact

    validate_artifact("edit_decisions", {"version": "1.0", "cuts": [], "render_runtime": "native"})
    with pytest.raises(jsonschema.ValidationError):
        validate_artifact(
            "edit_decisions", {"version": "1.0", "cuts": [], "render_runtime": "other"}
        )


def test_checkpoint_write_with_a_non_native_runtime_is_refused(tmp_path):
    from storytold_video.state.checkpoint import CheckpointValidationError, write_checkpoint

    edit = {
        "version": "1.0",
        "render_runtime": "other",
        "cuts": [{"id": "c1", "source": "a", "in_seconds": 0, "out_seconds": 1}],
    }
    with pytest.raises(CheckpointValidationError):
        write_checkpoint(tmp_path, "p1", "edit", "in_progress", {"edit_decisions": edit})


def test_video_compose_offers_exactly_preflight_plan_verify():
    tool = VideoCompose()
    assert tool.input_schema["properties"]["operation"]["enum"] == ["preflight", "plan", "verify"]
    for op in ("compose", "render", "encode", None):
        result = tool.execute({"operation": op})
        assert not result.success and "Unknown operation" in result.error
    info = tool.get_info()
    assert info["provider"] == "filmcraft" and list(info["render_engines"]) == ["native"]


def test_plan_operation_refuses_a_non_native_edit(tmp_path):
    edit = {
        "version": "1.0",
        "render_runtime": "other",
        "renderer_family": "explainer-data",
        "cuts": [{"id": "c1", "source": "a.mp4", "in_seconds": 0, "out_seconds": 1}],
    }
    result = VideoCompose().execute(
        {"operation": "plan", "edit_decisions": edit, "project_dir": str(tmp_path)}
    )
    assert not result.success and result.data["blockers"] == [{"code": "unsupported_runtime"}]
    assert not (tmp_path / "renders" / "native_composition_plan.json").exists()


def test_plan_operation_writes_plan_and_blocks_missing_family(tmp_path):
    clip = tmp_path / "a.png"
    clip.write_bytes(b"png")
    edit = {
        "version": "1.0",
        "render_runtime": "native",
        "cuts": [{"id": "c1", "source": str(clip), "in_seconds": 0, "out_seconds": 2}],
    }
    blocked = VideoCompose().execute(
        {"operation": "plan", "edit_decisions": edit, "project_dir": str(tmp_path)}
    )
    assert not blocked.success and "renderer_family" in blocked.error
    edit["renderer_family"] = "explainer-data"
    ok = VideoCompose().execute(
        {
            "operation": "plan",
            "edit_decisions": edit,
            "project_dir": str(tmp_path),
            "sequence": {"width": 1080, "height": 1920, "fps": 30},
        }
    )
    assert ok.success, ok.error
    plan = json.loads((tmp_path / "renders" / "native_composition_plan.json").read_text())
    assert plan["sequence"]["width"] == 1080 and plan["sequence"]["duration_frames"] == 60


def test_plan_counts_motion_of_cuts_that_name_manifest_assets(tmp_path):
    clip = tmp_path / "assets" / "scene-1.mp4"
    clip.parent.mkdir()
    clip.write_bytes(b"mp4")
    edit = {
        "version": "1.0",
        "render_runtime": "native",
        "renderer_family": "explainer-teacher",
        "cuts": [{"id": "c1", "source": "video-scene-1", "in_seconds": 0, "out_seconds": 2}],
        "metadata": {"delivery_promise": {"promise_type": "motion_led", "motion_required": True}},
    }
    manifest = {
        "version": "1.0",
        "assets": [
            {
                "id": "video-scene-1",
                "type": "video",
                "path": "assets/scene-1.mp4",
                "source_tool": "test",
                "scene_id": "scene-1",
            }
        ],
    }
    from storytold_video.tools.video.video_compose import creative_gates

    blocked, _ = creative_gates(edit, None)
    assert any("Delivery promise violation" in b for b in blocked)
    assert creative_gates(edit, None, manifest)[0] == []
