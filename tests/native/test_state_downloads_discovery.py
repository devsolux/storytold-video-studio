"""Production state, model-download authorization, MCP-first discovery and Backlot exposure."""

from __future__ import annotations

import hashlib

import pytest

from storytold_video.state.model_downloads import gate, required_downloads
from storytold_video.state.production_state import ProductionState, StateError
from storytold_video.tools.base_tool import BaseTool, ToolResult

# ---------------------------------------------------------------- production state


def test_dependencies_approvals_and_single_owner(tmp_path):
    ps = ProductionState(tmp_path / "proj")
    apr = ps.request_approval(
        "paid_mcp", "video_generation", summary="3 clips via a paid MCP server", cost_usd=1.5
    )
    ps.add_task("gen", kind="generation", title="hero clips", requires_approvals=[apr])
    ps.add_task("edit", kind="native_operation", title="FilmCraft timeline", depends_on=["gen"])
    assert ps.ready() == []
    with pytest.raises(StateError, match="blocked"):
        ps.start_attempt("gen", owner="host")
    with pytest.raises(StateError, match="user only"):
        ps.decide_approval(apr, True, decided_by="agent")
    ps.decide_approval(apr, True)
    assert ps.ready() == ["gen"]
    ps.start_attempt("gen", owner="host")
    with pytest.raises(StateError, match="already running"):
        ps.start_attempt("gen", owner="other-host")
    ps.finish_attempt("gen", "succeeded", outputs=["clip.mp4"])
    assert ps.ready() == ["edit"]
    with pytest.raises(StateError, match="cycle|unknown task"):
        ps.add_task("loop", kind="x", title="x", depends_on=["missing"])


def test_unknown_outcome_must_be_reconciled_from_evidence(tmp_path):
    ps = ProductionState(tmp_path / "proj")
    ps.add_task("export", kind="native_operation", title="export")
    ps.start_attempt("export", owner="host", invocation={"command": "file.exportMedia"})
    ps.finish_attempt("export", "unknown", error="connection closed during export")
    with pytest.raises(StateError, match="unknown outcome"):
        ps.start_attempt("export", owner="host")
    out = tmp_path / "final.mp4"
    assert (
        ps.reconcile("export", evidence={"outputs": {str(out): None}}) == "unknown"
    )  # nothing on disk yet
    out.write_bytes(b"rendered")
    digest = hashlib.sha256(b"rendered").hexdigest()
    assert (
        ps.reconcile("export", evidence={"outputs": {str(out): "0" * 64}}) == "unknown"
    )  # wrong hash
    assert ps.reconcile("export", evidence={"outputs": {str(out): digest}}) == "succeeded"
    attempts = ps.read()["tasks"]["export"]["attempts"]
    assert len(attempts) == 1 and len(attempts[0]["reconciliations"]) == 3


def test_assets_revisions_and_staleness(tmp_path):
    ps = ProductionState(tmp_path / "proj")
    a = tmp_path / "v1.png"
    a.write_bytes(b"one")
    first = ps.register_asset(a, kind="image")
    b = tmp_path / "v2.png"
    b.write_bytes(b"two")
    second = ps.register_asset(
        b, kind="image", supersedes=first, reason="user asked for warmer light"
    )
    assert [x["id"] for x in ps.current_assets()] == [second]
    assert ps.read()["assets"][second]["revision"] == 2
    b.write_bytes(b"changed outside the pipeline")
    assert [x["id"] for x in ps.stale_assets()] == [second]


# ---------------------------------------------------------------- model downloads


def test_uncached_weights_need_approval_cached_do_not(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    inputs = {"prompt": "a lighthouse", "model": "org/some-model"}
    request = gate("local_diffusion", inputs)
    assert request["code"] == "model_download_authorization_required"
    assert request["downloads"][0]["id"] == "org/some-model"
    snap = tmp_path / "hub" / "models--org--some-model" / "snapshots" / "abc"
    snap.mkdir(parents=True)
    (snap / "model_index.json").write_text("{}")
    # Config files alone are what an interrupted first download leaves behind.
    assert gate("local_diffusion", inputs) is not None
    (snap / "unet").mkdir()
    (snap / "unet" / "diffusion_pytorch_model.safetensors").write_bytes(b"w")
    assert gate("local_diffusion", inputs) is None
    assert (
        required_downloads("piper_tts", {"text": "hi"}) == []
    )  # tools without downloads are untouched


def test_project_calls_need_a_recorded_user_approval(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    project = tmp_path / "projects" / "demo"
    project.mkdir(parents=True)
    inputs = {
        "input_path": str(project / "a.wav"),
        "model_size": "small",
        "project_dir": str(project),
    }
    assert gate("transcriber", {**inputs, "allow_model_download": True})["reason"].startswith(
        "inside a project"
    )
    ps = ProductionState(project)
    apr = ps.request_approval(
        "model_download", "transcriber", summary="faster-whisper small (~480 MB)"
    )
    assert (
        gate("transcriber", {**inputs, "model_download_approval_id": apr}) is not None
    )  # requested, not decided
    ps.decide_approval(apr, True)
    assert gate("transcriber", {**inputs, "model_download_approval_id": apr}) is None
    other = ps.request_approval("model_download", "upscale", summary="x")
    ps.decide_approval(other, True)
    assert gate("transcriber", {**inputs, "model_download_approval_id": other}) is not None


def test_gate_runs_before_any_tool_executes(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    calls = []

    class FakeDiffusion(BaseTool):
        name = "local_diffusion"

        def execute(self, inputs):
            calls.append(inputs)
            return ToolResult(success=True)

    result = FakeDiffusion().execute({"prompt": "x", "model": "org/uncached"})
    assert not result.success and result.data["authorization_required"]["tool"] == "local_diffusion"
    assert calls == []


# ---------------------------------------------------------------- discovery and Backlot


def test_discovery_summary_is_mcp_first_without_provider_menus(monkeypatch, tmp_path):
    from storytold_video.tools.tool_registry import ToolRegistry

    monkeypatch.setenv("HOME", str(tmp_path))
    registry = ToolRegistry()
    inventory = {
        "version": "1.0",
        "kind": "host_capability_inventory",
        "host": "t",
        "captured_at": "2999-01-01T00:00:00+00:00",
        "servers": [
            {
                "name": "gen",
                "status": "connected",
                "capabilities": ["image_generation"],
                "execution": "remote",
                "cost": "unknown",
                "data_transfer": "uploads_inputs",
            }
        ],
    }
    summary = registry.discovery_summary(inventory=inventory, constraints={"no_paid": True})
    assert summary["composition"]["render_runtime"] == "native"
    assert "setup_offers" not in summary and "composition_runtimes" not in summary
    entry = summary["mcp_capabilities"]["image_generation"][0]
    assert entry["admitted"] is False and "unknown" in entry["reason"]
    assert (
        any(n["tool"] == "local_diffusion" for n in summary["local_model_downloads"])
        or "local_diffusion" not in registry._tools
    )
    assert registry.discovery_summary(inventory=inventory)["methodology"] == [
        "discover",
        "enhance",
        "execute",
    ]


def test_backlot_reads_production_and_native_state(tmp_path):
    from storytold_video.backlot.state import load_board_state, summarize_project

    project = tmp_path / "demo"
    ps = ProductionState(project)
    ps.request_approval("publish", "youtube", summary="upload final.mp4")
    ps.add_task("export", kind="native_operation", title="export")
    state = load_board_state(project)
    assert state["production"]["summary"]["pending_approvals"][0]["kind"] == "publish"
    assert state["native"] is None
    assert summarize_project(project)["pending_approvals"] == 1


def test_subprocess_avatar_tools_ask_before_their_repos_fetch_weights(tmp_path, monkeypatch):
    """SadTalker (facexlib) and Wav2Lip (s3fd) download face-detection weights on first use."""
    from storytold_video.state.model_downloads import required_downloads

    sad = tmp_path / "SadTalker"
    (sad / "checkpoints").mkdir(parents=True)
    monkeypatch.setenv("SADTALKER_PATH", str(sad))
    missing = {n["id"] for n in required_downloads("talking_head", {"model": "sadtalker"})}
    assert missing == {
        "SadTalker detection_Resnet50_Final.pth",
        "SadTalker alignment_WFLW_4HG.pth",
        "SadTalker checkpoints",
    }
    (sad / "checkpoints" / "SadTalker_V0.0.2_256.safetensors").write_bytes(b"x")
    (sad / "gfpgan" / "weights").mkdir(parents=True)
    for name in ("detection_Resnet50_Final.pth", "alignment_WFLW_4HG.pth"):
        (sad / "gfpgan" / "weights" / name).write_bytes(b"x")
    assert required_downloads("talking_head", {"model": "sadtalker"}) == []

    w2l = tmp_path / "Wav2Lip"
    monkeypatch.setenv("WAV2LIP_PATH", str(w2l))
    assert [n["id"] for n in required_downloads("lip_sync", {})] == ["Wav2Lip s3fd.pth"]
    (w2l / "face_detection" / "detection" / "sfd").mkdir(parents=True)
    (w2l / "face_detection" / "detection" / "sfd" / "s3fd.pth").write_bytes(b"x")
    assert required_downloads("lip_sync", {}) == []


def test_partial_hub_downloads_are_not_cached(tmp_path, monkeypatch):
    from storytold_video.state.model_downloads import hf_need

    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    repo = tmp_path / "hub" / "models--org--clip"
    snap = repo / "snapshots" / "rev"
    snap.mkdir(parents=True)
    (snap / "preprocessor_config.json").write_text("{}")
    (repo / "blobs").mkdir()
    (repo / "blobs" / "abc.incomplete").write_bytes(b"part")
    (snap / "model.safetensors").symlink_to(repo / "blobs" / "abc")  # dangling: not finished
    assert hf_need("org/clip")["cached"] is False
    (repo / "blobs" / "abc.incomplete").rename(repo / "blobs" / "abc")
    assert hf_need("org/clip")["cached"] is True


def test_a_sharded_checkpoint_needs_every_shard(tmp_path, monkeypatch):
    import json

    from storytold_video.state.model_downloads import hf_need

    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    snap = tmp_path / "hub" / "models--org--big" / "snapshots" / "rev"
    snap.mkdir(parents=True)
    shards = ["model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"]
    (snap / "model.safetensors.index.json").write_text(
        json.dumps({"weight_map": {"a": shards[0], "b": shards[1]}})
    )
    (snap / shards[0]).write_bytes(b"1")
    assert hf_need("org/big")["cached"] is False
    (snap / shards[1]).write_bytes(b"2")
    assert hf_need("org/big")["cached"] is True


def test_image_to_video_without_its_checkpoint_asks_for_no_download(tmp_path, monkeypatch):
    from storytold_video.state.model_downloads import required_downloads

    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    i2v = {"prompt": "x", "operation": "image_to_video", "model_variant": "cogvideo-5b"}
    assert required_downloads("cogvideo_video", i2v) == []
    t2v = {"prompt": "x", "operation": "text_to_video", "model_variant": "cogvideo-5b"}
    assert [n["id"] for n in required_downloads("cogvideo_video", t2v)] == ["THUDM/CogVideoX-5b"]
    wan = {"prompt": "x", "operation": "image_to_video", "model_variant": "wan2.2-ti2v-5b"}
    assert [n["id"] for n in required_downloads("wan_video", wan)] == [
        "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
    ]
