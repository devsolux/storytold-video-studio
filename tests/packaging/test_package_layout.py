"""Layout contract for the src/ package: one canonical home per runtime resource,
explicit package data, and centralized path resolution."""

from __future__ import annotations

import fnmatch
import os
import tomllib
from pathlib import Path, PurePosixPath

import pytest

from storytold_video import paths
from storytold_video.paths import (
    PROJECTS_ENV,
    WORKSPACE_ENV,
    UnconfiguredPath,
    WorkspaceNotConfiguredError,
    default_projects_dir,
    default_workspace,
    resolve_projects_dir,
    resolve_workspace,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_SRC = REPO_ROOT / "src" / "storytold_video"


def _package_data_globs() -> list[str]:
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return data["tool"]["setuptools"]["package-data"]["storytold_video"]


def _matches(rel: str, pattern: str) -> bool:
    parts, globs = PurePosixPath(rel).parts, PurePosixPath(pattern).parts
    return len(parts) == len(globs) and all(
        fnmatch.fnmatchcase(p, g) for p, g in zip(parts, globs, strict=True)
    )


def _resource_files() -> list[str]:
    return sorted(
        p.relative_to(PACKAGE_SRC).as_posix()
        for p in PACKAGE_SRC.rglob("*")
        if p.is_file()
        and p.suffix not in {".py", ".pyc"}
        and "__pycache__" not in p.parts
        and not p.name.startswith(".")  # OS clutter such as .DS_Store is never packaged
    )


def test_every_packaged_resource_is_declared_as_package_data():
    globs = _package_data_globs()
    undeclared = [rel for rel in _resource_files() if not any(_matches(rel, g) for g in globs)]
    assert undeclared == []


def test_every_package_data_glob_matches_something():
    resources = _resource_files()
    assert [g for g in _package_data_globs() if not any(_matches(r, g) for r in resources)] == []


@pytest.mark.parametrize(
    "old",
    [
        "lib",
        "tools",
        "schemas",
        "pipeline_defs",
        "config.yaml",
        "config/native_apps.json",
        "styles/playbook_loader.py",
        "backlot/ui",
        "backlot/server.py",
        "backlot/state.py",
    ],
)
def test_old_resource_locations_are_gone(old):
    assert not (REPO_ROOT / old).exists(), f"{old} should live only in src/storytold_video/"


def test_setup_py_only_adds_the_library_build_step():
    """Metadata, packages and package data stay in pyproject.toml; setup.py adds build_py."""
    import ast

    tree = ast.parse((REPO_ROOT / "setup.py").read_text(encoding="utf-8"))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "setup"
    ]
    assert len(calls) == 1
    assert calls[0].args == []
    assert [kw.arg for kw in calls[0].keywords] == ["cmdclass"]


def test_builtin_playbooks_are_packaged_and_only_custom_ones_stay_in_the_workspace():
    assert sorted(p.name for p in (REPO_ROOT / "styles").glob("*.yaml")) == []
    assert sorted(p.stem for p in paths.PLAYBOOKS_DIR.glob("*.yaml")) == [
        "anime-ghibli",
        "clean-professional",
        "flat-motion-graphics",
        "minimalist-diagram",
        "premium-minimalist",
    ]
    assert (REPO_ROOT / "styles" / "custom").is_dir()


def test_resource_constants_point_inside_the_package():
    for name in (
        "SCHEMAS_DIR",
        "PIPELINE_DEFS_DIR",
        "DEFAULT_CONFIG_PATH",
        "NATIVE_CATALOG_PATH",
        "COMFYUI_WORKFLOWS_DIR",
        "PLAYBOOKS_DIR",
        "BACKLOT_UI_DIR",
    ):
        value = getattr(paths, name)
        assert value.exists(), name
        assert PACKAGE_SRC in value.parents, name


def test_checkout_is_the_default_workspace():
    assert resolve_workspace({}, REPO_ROOT) == REPO_ROOT
    assert resolve_projects_dir({}, REPO_ROOT) == REPO_ROOT / "projects"


def test_explicit_settings_win(tmp_path):
    workspace = tmp_path / "work space"
    assert resolve_workspace({WORKSPACE_ENV: str(workspace)}, REPO_ROOT) == workspace.resolve()
    assert resolve_workspace({WORKSPACE_ENV: "  "}, REPO_ROOT) == REPO_ROOT
    projects = tmp_path / "elsewhere"
    assert resolve_projects_dir({PROJECTS_ENV: str(projects)}, workspace) == projects
    assert resolve_projects_dir({PROJECTS_ENV: str(projects)}, None) == projects


def test_installed_copy_defaults_to_storytold_video_in_the_home_folder(tmp_path):
    home = tmp_path / "home dir"
    workspace = resolve_workspace({}, None, home=lambda: home)
    assert workspace == (home / "storytold-video").resolve()
    assert resolve_projects_dir({}, workspace) == (home / "storytold-video" / "projects").resolve()
    assert not (home / "storytold-video").exists(), "resolving the defaults must not create them"


def test_default_workspace_stays_outside_the_storytold_app_work_root(tmp_path):
    # Storytold v1.6.14 gives the native apps ~/storytold as their work root: they may read
    # everything below it, and staging refuses originals inside it.
    home = tmp_path / "home"
    app_root = (home / "storytold").resolve()
    for path in (default_workspace(lambda: home), default_projects_dir(lambda: home)):
        assert path is not None and path != app_root and app_root not in path.parents


def test_every_workspace_keeps_its_projects_inside(tmp_path):
    explicit = (tmp_path / "chosen").resolve()
    assert resolve_projects_dir({}, REPO_ROOT) == REPO_ROOT / "projects"
    assert resolve_projects_dir({}, explicit) == explicit / "projects"


def test_projects_setting_wins_over_the_home_default(tmp_path):
    home = tmp_path / "home"
    workspace = default_workspace(lambda: home)
    projects = tmp_path / "elsewhere"
    assert resolve_projects_dir({PROJECTS_ENV: str(projects)}, workspace) == projects


def test_default_projects_folder_uses_the_os_home_folder(monkeypatch, tmp_path):
    home = tmp_path / "user"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    assert default_projects_dir() == (home / "storytold-video" / "projects").resolve()
    assert resolve_projects_dir({}, default_workspace()) == default_projects_dir()


def test_checkout_and_explicit_setting_win_over_the_home_default(tmp_path):
    home = tmp_path / "home"
    assert resolve_workspace({}, REPO_ROOT, home=lambda: home) == REPO_ROOT
    explicit = tmp_path / "chosen"
    assert resolve_workspace({WORKSPACE_ENV: str(explicit)}, None, home=lambda: home) == (
        explicit.resolve()
    )


def test_home_default_uses_the_os_home_folder(monkeypatch, tmp_path):
    home = tmp_path / "user"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    assert default_workspace() == (home / "storytold-video").resolve()


def test_tilde_is_expanded_in_both_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert resolve_workspace({WORKSPACE_ENV: "~/my work"}, None) == (tmp_path / "my work").resolve()
    assert resolve_projects_dir({PROJECTS_ENV: "~/films"}, None) == tmp_path / "films"


def _no_home() -> Path:
    raise RuntimeError("Could not determine home directory.")


@pytest.mark.parametrize("home", [_no_home, lambda: Path("relative"), lambda: Path("/")])
def test_no_usable_home_folder_means_no_workspace(home):
    assert default_workspace(home) is None
    assert default_projects_dir(home) is None
    assert resolve_workspace({}, None, home=home) is None
    assert resolve_projects_dir({}, None) is None


def test_unconfigured_path_fails_with_a_clear_error_on_any_use():
    missing = UnconfiguredPath("the projects folder")
    assert "unconfigured" in repr(missing)
    for use in (
        lambda: os.fspath(missing),
        lambda: str(missing),
        lambda: missing / "demo",
        lambda: missing.exists(),
        lambda: Path(missing),
    ):
        with pytest.raises(WorkspaceNotConfiguredError) as info:
            use()
        assert WORKSPACE_ENV in str(info.value) and PROJECTS_ENV in str(info.value)


def test_a_relative_projects_dir_is_resolved_once(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    resolved = resolve_projects_dir({PROJECTS_ENV: "  projs  "}, None)
    assert resolved == (tmp_path / "projs").resolve()
    assert resolved.is_absolute()
