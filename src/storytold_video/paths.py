"""Canonical paths for storytold-video: every location is resolved here.

Two kinds of location, kept strictly apart:

* **Package resources** (read-only, shipped in the wheel): pipeline manifests,
  JSON schemas, the default config, the reviewed native catalog, built-in
  style playbooks, ComfyUI workflows and the Backlot UI.
* **The workspace** (writable, never inside the installed package): ``.env``,
  ``projects/``, ``music_library/``, custom playbooks in ``styles/custom/``,
  an optional ``config.yaml`` override and the ``.backlot/`` cache.

Workspace resolution, first match wins:

1. ``STORYTOLD_VIDEO_WORKSPACE``: an explicit folder (``~`` is expanded).
2. The source checkout this package was imported from
   (``<checkout>/src/storytold_video`` beside the project's ``pyproject.toml``),
   so a checkout or an editable install needs no setup.
3. ``~/storytold-video``: the ``storytold-video`` folder in the user's home
   folder, on every OS (``$HOME`` on macOS and Linux, ``%USERPROFILE%`` on
   Windows). This is the default for an installed copy. It is deliberately not
   inside ``~/storytold``, the folder Storytold's ``setup`` gives the native apps
   as their work root since Storytold v1.6.14: those apps may read everything
   below it, and Storytold refuses to stage an original that lies inside it.
4. None, only when no home folder can be determined. Operations that need a
   workspace then raise :class:`WorkspaceNotConfiguredError` with the fix in
   the message.

Resolving a workspace never creates it: folders are made when something is
first written there.

Projects root, first match wins:

1. ``STORYTOLD_VIDEO_PROJECTS_DIR`` (``~`` is expanded).
2. ``<workspace>/projects``: ``~/storytold-video/projects`` with the default
   workspace.

It is resolved once, at import, so checkpoint writes, tool-event attribution
and the Backlot board always use the same root.

The instruction library (the agent guide, the docs it cites, ``skills/`` and
``.agents/skills/``) is read-only, like the package resources: the checkout
itself, or for an installed copy the ``library/`` folder the wheel carries,
which holds the same files at the same relative paths (built by setup.py).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from pathlib import Path

WORKSPACE_ENV = "STORYTOLD_VIDEO_WORKSPACE"
PROJECTS_ENV = "STORYTOLD_VIDEO_PROJECTS_DIR"
DISTRIBUTION_NAME = "storytold-video"

# ---- Package resources (read-only) ----

PACKAGE_DIR = Path(__file__).resolve().parent
RESOURCES_DIR = PACKAGE_DIR / "resources"
SCHEMAS_DIR = PACKAGE_DIR / "schemas"
PIPELINE_DEFS_DIR = RESOURCES_DIR / "pipelines"
DEFAULT_CONFIG_PATH = RESOURCES_DIR / "config.yaml"
NATIVE_CATALOG_PATH = RESOURCES_DIR / "native" / "native_apps.json"
COMFYUI_WORKFLOWS_DIR = RESOURCES_DIR / "comfyui" / "workflows"
PLAYBOOKS_DIR = PACKAGE_DIR / "playbooks"
BACKLOT_UI_DIR = PACKAGE_DIR / "backlot" / "ui"

# ---- Workspace layout (writable) ----

ENV_FILENAME = ".env"
PROJECTS_DIRNAME = "projects"
MUSIC_LIBRARY_DIRNAME = "music_library"
CUSTOM_PLAYBOOKS_SUBDIR = Path("styles") / "custom"
USER_CONFIG_FILENAME = "config.yaml"
BACKLOT_CACHE_DIRNAME = ".backlot"
#: The default workspace and its projects folder, relative to the user's home folder.
DEFAULT_WORKSPACE_SUBDIR = Path("storytold-video")
DEFAULT_PROJECTS_SUBDIR = DEFAULT_WORKSPACE_SUBDIR / PROJECTS_DIRNAME


class WorkspaceNotConfiguredError(RuntimeError):
    """An operation needs a writable workspace and none is configured."""


def workspace_hint(what: str) -> str:
    return (
        f"storytold-video needs a workspace for {what}, and none is configured: "
        "no home folder was found for the default, ~/storytold-video. "
        f"Set {WORKSPACE_ENV} to a writable folder (it holds .env, projects/, "
        f"music_library/ and styles/custom/), or set {PROJECTS_ENV} to the projects "
        "folder, or run from a storytold-video checkout."
    )


class UnconfiguredPath(os.PathLike):
    """Stands in for a workspace path that is not configured.

    Any use (joining, ``str()``, ``resolve()``, ``is_dir()``...) raises
    :class:`WorkspaceNotConfiguredError`, so code written against a plain
    ``Path`` fails with the fix instead of a ``TypeError`` or a stray folder.
    """

    def __init__(self, what: str) -> None:
        object.__setattr__(self, "_what", what)

    def _fail(self, *_args, **_kwargs):
        raise WorkspaceNotConfiguredError(workspace_hint(self._what))

    __fspath__ = __str__ = __truediv__ = __rtruediv__ = _fail

    def __getattr__(self, name: str):
        if name.startswith("__"):
            raise AttributeError(name)
        self._fail()

    def __repr__(self) -> str:
        return f"<unconfigured {self._what}>"


def find_checkout_root(package_dir: Path = PACKAGE_DIR) -> Path | None:
    """The source checkout this package runs from, or None for an installed copy."""
    if package_dir.parent.name != "src":
        return None
    root = package_dir.parent.parent
    try:
        text = (root / "pyproject.toml").read_text(encoding="utf-8")
    except OSError:
        return None
    return root if f'name = "{DISTRIBUTION_NAME}"' in text else None


CHECKOUT_ROOT = find_checkout_root()

# ---- Instruction library (read-only) ----

#: The agent guide, relative to the library root (as in a checkout).
AGENT_GUIDE_RELPATH = Path("docs") / "AGENT_GUIDE.md"


def library_root(
    checkout_root: Path | None = CHECKOUT_ROOT, package_dir: Path = PACKAGE_DIR
) -> Path:
    """Where the guide, ``skills/`` and ``.agents/skills/`` are: the checkout, else the wheel's copy."""
    return checkout_root if checkout_root is not None else package_dir / "library"


LIBRARY_DIR = library_root()


def _home_folder(home: Callable[[], Path]) -> Path | None:
    """The user's home folder, or None when it cannot be determined.

    :meth:`pathlib.Path.home` finds it on every OS: ``$HOME`` on macOS and
    Linux, ``%USERPROFILE%`` on Windows. A home folder that is not absolute or
    is a filesystem root does not count, so a default never lands in an
    unexpected place.
    """
    try:
        base = Path(home())
    except (RuntimeError, KeyError, OSError):
        return None
    if not base.is_absolute() or base == Path(base.anchor):
        return None
    return base


def default_workspace(home: Callable[[], Path] = Path.home) -> Path | None:
    """``~/storytold-video`` in the user's home folder, or None without a home folder."""
    base = _home_folder(home)
    return (base / DEFAULT_WORKSPACE_SUBDIR).resolve() if base is not None else None


def default_projects_dir(home: Callable[[], Path] = Path.home) -> Path | None:
    """``~/storytold-video/projects`` in the user's home folder, or None without a home folder."""
    base = _home_folder(home)
    return (base / DEFAULT_PROJECTS_SUBDIR).resolve() if base is not None else None


def resolve_workspace(
    environ: Mapping[str, str] = os.environ,
    checkout_root: Path | None = CHECKOUT_ROOT,
    home: Callable[[], Path] = Path.home,
) -> Path | None:
    """Explicit workspace, else the checkout, else ``~/storytold-video``, else None."""
    explicit = (environ.get(WORKSPACE_ENV) or "").strip()
    if explicit:
        return Path(explicit).expanduser().resolve()
    if checkout_root is not None:
        return checkout_root
    return default_workspace(home)


def resolve_projects_dir(
    environ: Mapping[str, str] = os.environ,
    workspace: Path | None = None,
) -> Path | None:
    """``STORYTOLD_VIDEO_PROJECTS_DIR``, else ``<workspace>/projects``, else None."""
    # Resolved like the workspace: a relative value must not follow later chdir()s.
    explicit = (environ.get(PROJECTS_ENV) or "").strip()
    if explicit:
        return Path(explicit).expanduser().resolve()
    if workspace is None:
        return None
    return workspace / PROJECTS_DIRNAME


WORKSPACE_ROOT: Path | None = resolve_workspace()

# Overridable for staging/screenshots/tests. Everything (checkpoint writes,
# event attribution, the Backlot board) follows the same root.
PROJECTS_DIR = resolve_projects_dir(workspace=WORKSPACE_ROOT) or UnconfiguredPath(
    "the projects folder"
)


def workspace_root(what: str = "this operation") -> Path:
    """The workspace folder, or a clear error when none is configured."""
    if WORKSPACE_ROOT is None:
        raise WorkspaceNotConfiguredError(workspace_hint(what))
    return WORKSPACE_ROOT


def projects_dir() -> Path:
    """The projects root, or a clear error when none is configured."""
    if isinstance(PROJECTS_DIR, UnconfiguredPath):
        PROJECTS_DIR._fail()
    return PROJECTS_DIR


def env_file() -> Path | None:
    """The workspace ``.env`` (it may not exist), or None without a workspace."""
    return WORKSPACE_ROOT / ENV_FILENAME if WORKSPACE_ROOT is not None else None


def user_config_path() -> Path | None:
    """The workspace ``config.yaml`` override (it may not exist), or None."""
    return WORKSPACE_ROOT / USER_CONFIG_FILENAME if WORKSPACE_ROOT is not None else None


def music_library_dir() -> Path:
    """The workspace ``music_library/`` (personal tracks)."""
    return workspace_root("the music library") / MUSIC_LIBRARY_DIRNAME


def custom_playbooks_dir(required: bool = False) -> Path | None:
    """The workspace ``styles/custom/`` folder for generated playbooks.

    Lookups pass ``required=False`` and simply skip custom playbooks without a
    workspace; saving a playbook passes ``required=True``.
    """
    if WORKSPACE_ROOT is None:
        if required:
            raise WorkspaceNotConfiguredError(workspace_hint("saving a custom playbook"))
        return None
    return WORKSPACE_ROOT / CUSTOM_PLAYBOOKS_SUBDIR


def backlot_cache_dir() -> Path:
    """Backlot's thumbnail cache: ``<workspace>/.backlot``, else the user cache."""
    if WORKSPACE_ROOT is not None:
        return WORKSPACE_ROOT / BACKLOT_CACHE_DIRNAME
    base = (
        Path(os.environ["XDG_CACHE_HOME"])
        if os.environ.get("XDG_CACHE_HOME")
        else Path.home() / ".cache"
    )
    return base / DISTRIBUTION_NAME / "backlot"
