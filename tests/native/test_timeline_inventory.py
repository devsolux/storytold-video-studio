"""Exact timing, host inventory freshness and MCP policy."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from fractions import Fraction

import jsonschema
import pytest

from storytold_video.native import inventory as inv
from storytold_video.native.eligibility import native_status
from storytold_video.native.timeline import (
    FILMCRAFT_TICKS_PER_SECOND,
    clip_count,
    frames_to_ticks,
    parse_fps,
    seconds_to_frames,
    ticks_to_frames,
    timecode,
)
from tests.native.conftest import write_claude_config

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


def test_ticks_are_exact_for_common_and_ntsc_rates():
    assert FILMCRAFT_TICKS_PER_SECOND == 254_016_000_000
    for label, num, den in [
        (24, 24, 1),
        (30, 30, 1),
        (25, 25, 1),
        (60, 60, 1),
        (23.976, 24000, 1001),
        (29.97, 30000, 1001),
        ("59.94", 60000, 1001),
    ]:
        fps = parse_fps(label)
        assert fps == Fraction(num, den)
        ticks = frames_to_ticks(1001, fps)
        assert ticks_to_frames(ticks, fps) == 1001
    assert frames_to_ticks(48, parse_fps(24)) == 2 * FILMCRAFT_TICKS_PER_SECOND
    assert seconds_to_frames(2.0, parse_fps(24)) == 48
    assert timecode(24 * 61 + 5, parse_fps(24)) == "00:01:01:05"


def test_unsupported_rate_is_refused():
    with pytest.raises(ValueError):
        parse_fps(0)
    with pytest.raises(ValueError):
        frames_to_ticks(1, Fraction(11))


def test_clip_count_comes_from_limits_not_a_fixed_number():
    assert clip_count(1800, 10) == 180
    assert clip_count(1800, 10, non_generated_seconds=600) == 120
    assert clip_count(30, 10, overlap_seconds=1) == 4
    assert clip_count(5, 10) == 1 and clip_count(10, 10, non_generated_seconds=10) == 0
    with pytest.raises(ValueError):
        clip_count(10, 5, overlap_seconds=5)


def inventory(servers, captured=NOW):
    return {
        "version": "1.0",
        "kind": "host_capability_inventory",
        "captured_at": captured.isoformat(),
        "host": "test-host",
        "servers": servers,
    }


def test_inventory_schema_and_freshness():
    good = inventory([{"name": "filmcraft", "status": "connected", "tools": ["command_run"]}])
    inv.validate_inventory(good)
    assert inv.freshness(good, now=NOW)["value"] == "fresh"
    assert inv.freshness(good, now=NOW + timedelta(hours=3))["value"] == "stale"
    assert inv.freshness(good, now=NOW - timedelta(hours=1))["value"] == "future"
    assert inv.freshness(None)["value"] == "absent"
    with pytest.raises(jsonschema.ValidationError):
        inv.validate_inventory({**good, "servers": [{"name": "x", "status": "maybe"}]})


@pytest.mark.parametrize(
    "entry,constraints,ok",
    [
        (
            {"execution": "remote", "cost": "unknown", "data_transfer": "uploads_inputs"},
            {"no_paid": True},
            False,
        ),
        (
            {"execution": "remote", "cost": "free", "data_transfer": "uploads_inputs"},
            {"no_paid": True},
            True,
        ),
        (
            {"execution": "unknown", "cost": "free", "data_transfer": "none"},
            {"local_only": True},
            False,
        ),
        (
            {"execution": "local", "cost": "free", "data_transfer": "unknown"},
            {"no_external_asset_transfer": True},
            False,
        ),
        (
            {"execution": "local", "cost": "free", "data_transfer": "none"},
            {"fully_offline": True},
            True,
        ),
        (
            {"execution": "remote", "cost": "free", "data_transfer": "none"},
            {"fully_offline": True},
            False,
        ),
        (
            {"execution": "local", "cost": "free", "data_transfer": "none", "authorized": False},
            {},
            False,
        ),
    ],
)
def test_policy_unknown_cost_is_not_free_and_constraints_are_distinct(entry, constraints, ok):
    assert inv.policy_admits(entry, constraints)[0] is ok


def test_connected_native_app_with_live_commands_is_eligible(fake_install, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    film = fake_install.install("filmcraft", "0.21.1")
    write_claude_config(home, {"filmcraft": {"command": str(film), "args": ["mcp"]}})
    live = inventory(
        [
            {
                "name": "filmcraft",
                "status": "connected",
                "tools": ["command_run", "media_import"],
                "native_commands": ["timeline.place", "file.exportMedia"],
            },
            {
                "name": "gen-video",
                "status": "connected",
                "capabilities": ["video_generation"],
                "execution": "remote",
                "cost": "unknown",
                "data_transfer": "uploads_inputs",
            },
        ]
    )
    req = {
        "filmcraft": {"tools": ["command_run"], "commands": ["timeline.place", "file.exportMedia"]}
    }
    status = native_status(
        ["filmcraft"],
        inventory=live,
        env={},
        cwd=tmp_path,
        home=home,
        catalog=fake_install.catalog(),
        now=NOW,
        requirements=req,
    )
    assert status["eligible"] == ["filmcraft"]
    assert status["external_mcp"]["video_generation"][0]["server"] == "gen-video"

    missing = {
        "filmcraft": {"tools": ["command_run"], "commands": ["essentialSound.generateDucking"]}
    }
    blocked = native_status(
        ["filmcraft"],
        inventory=live,
        env={},
        cwd=tmp_path,
        home=home,
        catalog=fake_install.catalog(),
        now=NOW,
        requirements=missing,
    )
    assert [b["code"] for b in blocked["apps"][0]["blockers"]] == ["required_command_missing"]

    stale = native_status(
        ["filmcraft"],
        inventory=live,
        env={},
        cwd=tmp_path,
        home=home,
        catalog=fake_install.catalog(),
        now=NOW + timedelta(hours=5),
        requirements=req,
    )
    assert [b["code"] for b in stale["apps"][0]["blockers"]] == ["inventory_stale"]

    failed = inventory([{"name": "filmcraft", "status": "failed", "error": "CONNECTION_CLOSED"}])
    down = native_status(
        ["filmcraft"],
        inventory=failed,
        env={},
        cwd=tmp_path,
        home=home,
        catalog=fake_install.catalog(),
        now=NOW,
    )
    assert [b["code"] for b in down["apps"][0]["blockers"]] == ["not_connected"]
