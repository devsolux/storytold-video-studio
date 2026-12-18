"""Inventory timestamps, video_compose verdicts and hosted platform names."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import jsonschema
import pytest

from storytold_video.native import filmcraft
from storytold_video.native import inventory as inv
from storytold_video.native.eligibility import native_status
from storytold_video.native.hosted_routing import (
    MULTI_MODEL_PLATFORMS,
    PENDING,
    Offer,
    Requirement,
    check_offer,
    decide,
    proposal_order,
)
from storytold_video.native.timeline import frames_to_seconds, parse_fps
from storytold_video.tools.native.native_app_status import NativeAppStatus
from storytold_video.tools.video.video_compose import VideoCompose
from tests.native.conftest import write_claude_config

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
NAIVE = "2026-12-16T12:00:00"


def inventory(captured: str = NOW.isoformat(), servers=None) -> dict:
    return {
        "version": "1.0",
        "kind": "host_capability_inventory",
        "captured_at": captured,
        "host": "test-host",
        "servers": servers
        if servers is not None
        else [{"name": "filmcraft", "status": "connected", "tools": ["command_run"]}],
    }


# -- 7. a naive or unreadable timestamp is invalid, never a crash -------------------------------


@pytest.mark.parametrize("captured", [NAIVE, "yesterday", "2026-12-16"])
def test_the_schema_requires_a_timezone(captured):
    with pytest.raises(jsonschema.ValidationError):
        inv.validate_inventory(inventory(captured))


@pytest.mark.parametrize(
    "captured", ["2026-12-16T12:00:00+00:00", "2026-12-16T12:00:00Z", "2026-12-16T12:00:00.5-05:00"]
)
def test_the_schema_accepts_zoned_timestamps(captured):
    inv.validate_inventory(inventory(captured))


@pytest.mark.parametrize("captured", [NAIVE, "yesterday"])
def test_freshness_of_an_unvalidated_naive_inventory_is_invalid(captured):
    assert inv.freshness(inventory(captured), now=NOW)["value"] == "invalid"


def test_native_status_with_a_naive_inventory_blocks_instead_of_crashing(fake_install, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    film = fake_install.install("filmcraft", "0.21.1")
    write_claude_config(home, {"filmcraft": {"command": str(film), "args": ["mcp"]}})
    status = native_status(
        ["filmcraft"],
        inventory=inventory(NAIVE),
        env={},
        cwd=tmp_path,
        home=home,
        catalog=fake_install.catalog(),
        now=NOW,
    )
    assert not status["apps"][0]["eligible"]
    assert status["inventory"]["value"] == "invalid"


def test_hosted_routing_with_a_naive_inventory_is_pending():
    offer = Offer(platform="muapi", server="muapi", tool="t", operation="video_generation")
    verdict = check_offer(
        offer,
        Requirement(operation="video_generation"),
        inventory=inventory(NAIVE),
        usable_budget_usd=10,
        now=NOW,
    )
    assert verdict.status == PENDING


def test_native_app_status_tool_refuses_a_naive_inventory():
    result = NativeAppStatus().execute({"apps": ["filmcraft"], "inventory": inventory(NAIVE)})
    assert not result.success and "Invalid capability inventory" in result.error


@pytest.mark.parametrize("operation", ["preflight", "plan"])
def test_video_compose_refuses_an_invalid_inventory(tmp_path, operation):
    clip = tmp_path / "a.png"
    clip.write_bytes(b"png")
    edit = {
        "version": "1.0",
        "render_runtime": "native",
        "renderer_family": "explainer-data",
        "cuts": [{"id": "c1", "source": str(clip), "in_seconds": 0, "out_seconds": 2}],
    }
    result = VideoCompose().execute(
        {
            "operation": operation,
            "edit_decisions": edit,
            "project_dir": str(tmp_path / "proj"),
            "inventory": inventory(NAIVE),
        }
    )
    assert not result.success and "Invalid capability inventory" in result.error
    assert not (tmp_path / "proj" / "renders" / "native_composition_plan.json").exists()


# -- 6. verify succeeds only for a verified export ----------------------------------------------


@pytest.fixture
def planned(tmp_path, monkeypatch):
    clip = tmp_path / "a.png"
    clip.write_bytes(b"png")
    edit = {
        "version": "1.0",
        "render_runtime": "native",
        "renderer_family": "explainer-data",
        "cuts": [{"id": "c1", "source": str(clip), "in_seconds": 0, "out_seconds": 2}],
    }
    proj = tmp_path / "proj"
    made = VideoCompose().execute(
        {
            "operation": "plan",
            "edit_decisions": edit,
            "project_dir": str(proj),
            "sequence": {"width": 640, "height": 360, "fps": 24},
        }
    )
    assert made.success, made.error
    plan = json.loads((proj / "renders" / "native_composition_plan.json").read_text())
    (proj / "renders" / "final.mp4").write_bytes(b"\x00" * 64)
    frames = plan["expected"]["duration_frames"]
    monkeypatch.setattr(
        filmcraft,
        "ffprobe",
        lambda path: {
            "streams": [
                {
                    "codec_type": "video",
                    "width": 640,
                    "height": 360,
                    "avg_frame_rate": "24/1",
                    "nb_frames": str(frames),
                    "codec_name": "h264",
                }
            ],
            "format": {"duration": str(frames / 24)},
        },
    )
    return proj, plan


def test_verify_with_pending_gates_is_not_a_success_and_writes_no_render_report(planned):
    proj, plan = planned
    result = VideoCompose().execute(
        {"operation": "verify", "plan": plan, "receipts": {}, "project_dir": str(proj)}
    )
    assert result.data["verification"]["status"] == "incomplete"
    assert not result.success
    assert "pending" in result.error.lower()
    assert (proj / "renders" / "native_export_verification.json").is_file()
    assert not (proj / "renders" / "render_report.json").exists()


def test_verify_with_every_gate_passed_is_a_success(planned, monkeypatch):
    proj, plan = planned
    monkeypatch.setattr(VideoCompose, "_run_final_review", lambda self, out, **kw: {"ok": True})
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
    result = VideoCompose().execute(
        {"operation": "verify", "plan": plan, "receipts": receipts, "project_dir": str(proj)}
    )
    assert result.success, (result.error, result.data["verification"]["gates"])
    assert (proj / "renders" / "render_report.json").is_file()


# -- 12. platform display names are platform ids ------------------------------------------------


@pytest.mark.parametrize(
    "label,platform",
    [
        ("MuAPI", "muapi"),
        ("FAL", "fal"),
        ("Atlas Cloud", "atlas_cloud"),
        ("comfy-cloud", "comfy_cloud"),
        (" Replicate ", "replicate"),
    ],
)
def test_platform_display_names_normalise_to_ids(label, platform):
    offer = Offer(platform=label, server="s", tool="t", operation="video_generation")
    assert offer.platform == platform and offer.multi_model
    assert Requirement(operation="video_generation", platform=label).platform == platform
    assert proposal_order([label]) == [platform]


def test_specialist_labels_are_left_as_given():
    assert Offer(platform="ElevenLabs", server="s", tool="t", operation="tts").platform == (
        "ElevenLabs"
    )


def test_a_display_named_muapi_offer_outranks_replicate():
    servers = [
        {
            "name": name,
            "status": "connected",
            "tools": ["gen"],
            "capabilities": ["video_generation"],
            "execution": "remote",
            "cost": "paid",
            "data_transfer": "uploads_inputs",
            "authorized": True,
        }
        for name in ("muapi-server", "replicate-server")
    ]
    common = dict(
        tool="gen",
        operation="video_generation",
        model="m",
        model_listed=True,
        entitled=True,
        units=1.0,
        balance=10.0,
        usd=0.1,
    )
    offers = [
        Offer(platform="Replicate", server="replicate-server", account="r", **common),
        Offer(platform="MuAPI", server="muapi-server", account="m", **common),
    ]
    decision = decide(
        Requirement(operation="video_generation"),
        offers,
        inventory=inv.validate_inventory(inventory(servers=servers)),
        usable_budget_usd=10.0,
        now=NOW,
    )
    assert decision.selected.platform == "muapi" and not decision.specialist
    assert MULTI_MODEL_PLATFORMS[0] == "muapi"
