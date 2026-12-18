"""Eligibility must tie the connected server to one reviewed binary of the right app, and never crash."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime

from storytold_video.native import eligibility
from storytold_video.native.catalog import binary_identity
from storytold_video.native.eligibility import native_status
from storytold_video.native.registration import discover
from tests.native.conftest import write_claude_config

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


def live_inventory(server: str = "filmcraft") -> dict:
    return {
        "version": "1.0",
        "kind": "host_capability_inventory",
        "captured_at": NOW.isoformat(),
        "host": "test-host",
        "servers": [
            {
                "name": server,
                "status": "connected",
                "tools": ["command_run", "media_import"],
                "native_commands": ["timeline.place"],
            }
        ],
    }


def status_for(fake_install, tmp_path, home, apps=("filmcraft",)):
    return native_status(
        list(apps),
        inventory=live_inventory(),
        env={},
        cwd=tmp_path,
        home=home,
        catalog=fake_install.catalog(),
        now=NOW,
    )


def codes(row):
    return [b["code"] for b in row["blockers"]]


def _home(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    return home


# -- 1. one server name, several scopes ---------------------------------------------------------


def test_a_direct_user_registration_shadowed_by_a_project_bridge_is_ambiguous(
    fake_install, tmp_path
):
    home = _home(tmp_path)
    film = fake_install.install("filmcraft", "0.21.1")
    write_claude_config(home, {"filmcraft": {"command": str(film), "args": ["mcp"]}})
    (tmp_path / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"filmcraft": {"command": "npx", "args": ["some-bridge"]}}})
    )
    row = status_for(fake_install, tmp_path, home)["apps"][0]
    assert not row["eligible"]
    assert "registration_ambiguous" in codes(row)
    blocker = next(b for b in row["blockers"] if b["code"] == "registration_ambiguous")
    assert "claude_user" in blocker["message"] and "claude_project" in blocker["message"]
    assert "fix" in blocker


def test_a_project_registration_that_launches_another_app_under_the_name_is_ambiguous(
    fake_install, tmp_path
):
    home = _home(tmp_path)
    film = fake_install.install("filmcraft", "0.21.1")
    grid = fake_install.install("gridcraft", "0.20.0")
    write_claude_config(home, {"filmcraft": {"command": str(film), "args": ["mcp"]}})
    (tmp_path / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"filmcraft": {"command": str(grid), "args": ["mcp"]}}})
    )
    row = status_for(fake_install, tmp_path, home)["apps"][0]
    assert "registration_ambiguous" in codes(row)


def test_claude_local_scope_is_read_and_can_make_a_name_ambiguous(fake_install, tmp_path):
    home = _home(tmp_path)
    film = fake_install.install("filmcraft", "0.21.1")
    cfg = home / ".claude.json"
    cfg.write_text(
        json.dumps(
            {
                "mcpServers": {"filmcraft": {"command": str(film), "args": ["mcp"]}},
                "projects": {
                    str(tmp_path): {
                        "mcpServers": {"filmcraft": {"command": "npx", "args": ["bridge"]}},
                        "history": ["never-read"],
                    }
                },
            }
        )
    )
    found = discover(env={}, cwd=tmp_path, home=home, catalog=fake_install.catalog())
    assert "claude_local" in found["scopes_inspected"]
    assert {r["host"] for r in found["registrations"]} == {"claude_user", "claude_local"}
    assert "never-read" not in json.dumps(found)
    row = status_for(fake_install, tmp_path, home)["apps"][0]
    assert "registration_ambiguous" in codes(row)


def test_identical_registrations_in_several_scopes_are_not_ambiguous(fake_install, tmp_path):
    home = _home(tmp_path)
    film = fake_install.install("filmcraft", "0.21.1")
    write_claude_config(home, {"filmcraft": {"command": str(film), "args": ["mcp"]}})
    (tmp_path / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"filmcraft": {"command": str(film), "args": ["mcp"]}}})
    )
    row = status_for(fake_install, tmp_path, home)["apps"][0]
    assert row["eligible"], row["blockers"]


# -- 2. the reviewed binary must belong to this app ---------------------------------------------


def test_a_reviewed_binary_of_another_app_is_not_this_app(fake_install, tmp_path):
    home = _home(tmp_path)
    grid = fake_install.install("gridcraft", "0.21.1", payload=b"gridcraft reviewed build")
    disguised = tmp_path / "bin2" / "filmcraft-cli"
    disguised.parent.mkdir()
    disguised.write_bytes(grid.read_bytes())
    disguised.chmod(0o755)
    write_claude_config(home, {"filmcraft": {"command": str(disguised), "args": ["mcp"]}})
    row = status_for(fake_install, tmp_path, home)["apps"][0]
    assert not row["eligible"]
    assert "binary_wrong_app" in codes(row)
    assert row["observations"]["version"]["verified"] is False


def test_the_catalog_refuses_a_reviewed_binary_without_a_known_app(fake_install):
    import copy

    import pytest

    from storytold_video.native.catalog import NativeCatalog, NativeCatalogError

    data = copy.deepcopy(fake_install.catalog().data)
    digest = next(iter(data["reviewed_binaries"]))
    data["reviewed_binaries"][digest]["app"] = "notanapp"
    with pytest.raises(NativeCatalogError, match="app"):
        NativeCatalog(data)


# -- 8. the identity cache must see permission and link changes ---------------------------------


def test_identity_cache_sees_chmod_and_new_hard_links(fake_install, tmp_path):
    eligibility._identity_cached.cache_clear()
    cli = fake_install.install("filmcraft", "0.21.1")
    assert eligibility._identity(str(cli))["problems"] == []
    cli.chmod(0o775)
    assert "binary is writable by group/others" in eligibility._identity(str(cli))["problems"]
    cli.chmod(0o755)
    assert eligibility._identity(str(cli))["problems"] == []
    os.link(cli, tmp_path / "second-name")
    assert any("hard-linked" in p for p in eligibility._identity(str(cli))["problems"])


# -- 9. a NUL byte in a configured path is an unusable registration, not a crash ----------------


def test_a_nul_byte_in_a_registered_command_blocks_instead_of_crashing(fake_install, tmp_path):
    home = _home(tmp_path)
    bad = f"{tmp_path}/a\x00b/filmcraft-cli"
    write_claude_config(home, {"filmcraft": {"command": bad, "args": ["mcp"]}})
    status = native_status(
        None, inventory=None, env={}, cwd=tmp_path, home=home, catalog=fake_install.catalog()
    )
    row = next(r for r in status["apps"] if r["app"] == "filmcraft")
    assert not row["eligible"] and row["blockers"]
    reg = row["observations"]["registration"]["value"][0]
    assert any("NUL" in p for p in reg["problems"])


def test_binary_identity_reports_a_nul_path_as_a_problem(fake_install):
    ident = binary_identity("/tmp/a\x00b/filmcraft-cli", fake_install.catalog())
    assert not ident["present"] and ident["problems"]
    assert not eligibility._identity("/tmp/a\x00b/filmcraft-cli")["present"]
