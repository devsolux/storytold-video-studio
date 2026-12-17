"""Relocation: a checkout moved to another path (with spaces), and an installed
copy with an explicit workspace or the defaults (~/storytold-video, with projects
in ~/storytold-video/projects). Checkpoint writes and Backlot must agree on one project
root in every case."""

from __future__ import annotations

import os
from pathlib import Path

from packaging_helpers import copy_checkout, copy_package, run_json

# Writes a synthetic project through the real checkpoint API, then reads it back
# through Backlot (state module, server helpers and HTTP API, no browser).
PROBE = r"""
import json, os, sys
from pathlib import Path
import storytold_video
from storytold_video import paths
from storytold_video.state import checkpoint
from storytold_video.events import emit_event
from storytold_video.backlot import server, state
from fastapi.testclient import TestClient

project = checkpoint.init_project("relocated-demo", title="Relocated", pipeline_type="cinematic")
written = checkpoint.write_checkpoint(checkpoint.PROJECTS_DIR, "relocated-demo", "research", "in_progress", {},
                                      pipeline_type="cinematic")
emit_event(project, {"type": "probe"})

async def no_watch():
    return None
server._watch_projects = no_watch
with TestClient(server.create_app(), base_url="http://127.0.0.1:4750") as client:
    health = client.get("/api/health").json()
    listed = [p["project_id"] for p in client.get("/api/projects").json()]
    board = client.get("/api/project/relocated-demo/state")
    ui = client.get("/ui/board.css")

print(json.dumps({
    "package": storytold_video.__file__,
    "checkout": str(paths.CHECKOUT_ROOT) if paths.CHECKOUT_ROOT else None,
    "workspace": str(paths.WORKSPACE_ROOT) if paths.WORKSPACE_ROOT else None,
    "checkpoint_projects": str(checkpoint.PROJECTS_DIR),
    "backlot_projects": str(state.PROJECTS_DIR),
    "server_projects": str(server.PROJECTS_DIR),
    "server_root": server._projects_root_str(),
    "thumbs": str(server.THUMB_CACHE_DIR),
    "project": str(project),
    "checkpoint": str(written),
    "events": (project / "events.jsonl").is_file(),
    "health": health,
    "listed": listed,
    "board_status": board.status_code,
    "ui_status": ui.status_code,
}))
"""


def _assert_one_root(report: dict, projects: Path) -> None:
    projects = projects.resolve()
    for key in ("checkpoint_projects", "backlot_projects", "server_projects"):
        assert Path(report[key]).resolve() == projects, key
    assert report["server_root"] == os.path.normcase(str(projects))
    assert Path(report["project"]).resolve() == projects / "relocated-demo"
    assert Path(report["checkpoint"]).resolve().parent == projects / "relocated-demo"
    assert report["events"] is True
    assert report["health"] == {"ok": True, "app": "backlot"}
    assert "relocated-demo" in report["listed"]
    assert report["board_status"] == 200
    assert report["ui_status"] == 200


def test_moved_checkout_with_spaces_resolves_everything_from_its_new_location(spaced_tmp):
    root = copy_checkout(spaced_tmp / "storytold-video-studio")
    report = run_json(PROBE, pythonpath=root / "src", cwd=root)

    assert Path(report["package"]).resolve().is_relative_to(root.resolve())
    assert Path(report["checkout"]) == root.resolve()
    assert Path(report["workspace"]) == root.resolve()
    _assert_one_root(report, root / "projects")
    assert Path(report["thumbs"]) == root.resolve() / ".backlot" / "thumbs"


def test_projects_dir_setting_still_wins_over_the_checkout(spaced_tmp):
    root = copy_checkout(spaced_tmp / "checkout")
    elsewhere = spaced_tmp / "projects elsewhere"
    report = run_json(
        PROBE,
        pythonpath=root / "src",
        cwd=spaced_tmp,
        env={"STORYTOLD_VIDEO_PROJECTS_DIR": str(elsewhere)},
    )
    _assert_one_root(report, elsewhere)
    assert not (root / "projects").exists()


def test_installed_copy_uses_the_explicit_workspace(spaced_tmp):
    site = copy_package(spaced_tmp / "site-packages")
    workspace = spaced_tmp / "my workspace"
    report = run_json(
        PROBE, pythonpath=site, cwd=spaced_tmp, env={"STORYTOLD_VIDEO_WORKSPACE": str(workspace)}
    )
    assert report["checkout"] is None
    assert Path(report["workspace"]) == workspace.resolve()
    _assert_one_root(report, workspace / "projects")
    assert Path(report["thumbs"]) == workspace.resolve() / ".backlot" / "thumbs"


def test_installed_copy_without_a_setting_uses_the_storytold_video_home_folder(spaced_tmp):
    site = copy_package(spaced_tmp / "site-packages")
    home = spaced_tmp / "home folder"
    report = run_json(
        PROBE, pythonpath=site, cwd=spaced_tmp, env={"HOME": str(home), "USERPROFILE": str(home)}
    )
    workspace = (home / "storytold-video").resolve()
    assert report["checkout"] is None
    assert Path(report["workspace"]) == workspace
    _assert_one_root(report, home / "storytold-video" / "projects")
    assert Path(report["thumbs"]) == workspace / ".backlot" / "thumbs"


def test_installed_copy_reads_resources_without_creating_the_default_workspace(spaced_tmp):
    site = copy_package(spaced_tmp / "site-packages")
    home = spaced_tmp / "home folder"
    home.mkdir()
    code = r"""
import json
from storytold_video import paths
from storytold_video.config_model import StorytoldVideoConfig
from storytold_video.env_loader import load_env
from storytold_video.native.catalog import load_catalog
from storytold_video.playbooks.playbook_loader import list_playbooks
from storytold_video.tools.tool_registry import registry

load_env()
registry.discover()
print(json.dumps({
    "workspace": paths.WORKSPACE_ROOT, "projects": paths.projects_dir(),
    "config_loaded": bool(StorytoldVideoConfig.load()), "apps": len(load_catalog().apps),
    "playbooks": len(list_playbooks()), "tools": len(registry.list_all()),
}, default=str))
"""
    report = run_json(
        code, pythonpath=site, cwd=spaced_tmp, env={"HOME": str(home), "USERPROFILE": str(home)}
    )
    workspace = (home / "storytold-video").resolve()
    assert Path(report["workspace"]) == workspace
    assert Path(report["projects"]) == (home / "storytold-video" / "projects").resolve()
    assert (
        report["config_loaded"]
        and report["apps"] == 11
        and report["playbooks"] >= 5
        and report["tools"] > 0
    )
    assert list(home.iterdir()) == [], "reading must not create the default workspace"
