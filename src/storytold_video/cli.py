"""storytold-video CLI: where an installed copy keeps its guide, and its Python.

    storytold-video paths            # JSON: library, guide, workspace, projects, Python
    storytold-video python [ARGS]    # run this copy's Python, for example -c "..."

The agent guide and skills name paths as they are in a checkout (``skills/...``,
``src/storytold_video/...``, ``projects/<id>/``) and run ``python``. An agent working
from an installed copy (the plugin's ``reel`` skill) runs ``paths`` first and resolves
those through ``guide_paths``, and runs Python as ``storytold-video python``, which is
the interpreter this package is installed in (a uv tool's own environment, for example).
Nothing here writes, installs or opens anything.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from storytold_video import __version__
from storytold_video.paths import (
    AGENT_GUIDE_RELPATH,
    CHECKOUT_ROOT,
    CUSTOM_PLAYBOOKS_SUBDIR,
    LIBRARY_DIR,
    MUSIC_LIBRARY_DIRNAME,
    PACKAGE_DIR,
    PROJECTS_DIR,
    WORKSPACE_ROOT,
    UnconfiguredPath,
)


def _folder(path: Path | None) -> str | None:
    """A folder as a string ending in the separator, the way the guide writes folders."""
    return None if path is None else os.path.join(str(path), "")


def describe() -> dict:
    """Where this copy's instructions, workspace and Python are."""
    projects = None if isinstance(PROJECTS_DIR, UnconfiguredPath) else Path(PROJECTS_DIR)
    workspace = WORKSPACE_ROOT
    guide = LIBRARY_DIR / AGENT_GUIDE_RELPATH
    return {
        "version": __version__,
        "source": "checkout" if CHECKOUT_ROOT is not None else "installed",
        "python": sys.executable,
        "package": str(PACKAGE_DIR),
        "library": str(LIBRARY_DIR),
        "guide": str(guide),
        "guide_found": guide.is_file(),
        "workspace": None if workspace is None else str(workspace),
        "projects": None if projects is None else str(projects),
        # Each checkout path the guide and skills name -> where it is in this copy.
        "guide_paths": {
            "docs/": _folder(LIBRARY_DIR / "docs"),
            "skills/": _folder(LIBRARY_DIR / "skills"),
            ".agents/skills/": _folder(LIBRARY_DIR / ".agents" / "skills"),
            "src/storytold_video/": _folder(PACKAGE_DIR),
            "projects/": _folder(projects),
            "music_library/": _folder(workspace and workspace / MUSIC_LIBRARY_DIRNAME),
            "styles/custom/": _folder(workspace and workspace / CUSTOM_PLAYBOOKS_SUBDIR),
        },
        # Each command the guide names -> the command to run from this copy.
        "commands": {
            "python": "storytold-video python",
            "python -m backlot": "storytold-backlot",
        },
    }


def _run_python(args: list[str]) -> int:
    sys.stdout.flush()
    sys.stderr.flush()
    if os.name == "nt":
        return subprocess.call([sys.executable, *args])
    os.execv(sys.executable, [sys.executable, *args])
    return 1  # not reached


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    # `python` hands everything after it to the interpreter unparsed (-c, -m, options).
    if argv[:1] == ["python"]:
        return _run_python(argv[1:])
    parser = argparse.ArgumentParser(
        prog="storytold-video",
        description="Locate this copy of storytold-video: its guide, workspace and Python.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser(
        "paths",
        help="print, as JSON, where the guide, skills, workspace, projects and Python are",
    )
    sub.add_parser(
        "python",
        help="run this copy's Python with the remaining arguments (for example -c CODE)",
    )
    args = parser.parse_args(argv)
    if args.command == "paths":
        info = describe()
        print(json.dumps(info, indent=2))
        if not info["guide_found"]:
            print(
                f"storytold-video: no agent guide at {info['guide']}. This copy was built "
                "without its instruction library; reinstall storytold-video from a release.",
                file=sys.stderr,
            )
            return 1
        return 0
    return 0  # pragma: no cover - argparse requires a command


if __name__ == "__main__":
    raise SystemExit(main())
