"""Helpers for packaging and relocation tests.

They copy the package (and, for a checkout, its pyproject.toml) to temporary
paths and run Python in a subprocess, so path resolution is checked from
scratch rather than through the modules this test session already imported.
Nothing here installs packages, uses the network or launches native apps.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_SRC = REPO_ROOT / "src" / "storytold_video"

# Settings that would make a subprocess resolve paths the way this machine is
# configured instead of from its own location.
_PATH_ENV = (
    "STORYTOLD_VIDEO_WORKSPACE",
    "STORYTOLD_VIDEO_PROJECTS_DIR",
    "PYTHONPATH",
    "MUSIC_LIBRARY_DIR",
)


def _ignore(directory: str, names: list[str]) -> set[str]:
    return {n for n in names if n == "__pycache__" or n.endswith((".pyc", ".egg-info"))}


def copy_package(site: Path) -> Path:
    """Copy src/storytold_video into ``site`` (a folder that goes on PYTHONPATH)."""
    site.mkdir(parents=True, exist_ok=True)
    shutil.copytree(PACKAGE_SRC, site / "storytold_video", ignore=_ignore)
    return site


def copy_checkout(root: Path) -> Path:
    """A minimal checkout at ``root``: pyproject.toml plus src/storytold_video."""
    copy_package(root / "src")
    shutil.copy2(REPO_ROOT / "pyproject.toml", root / "pyproject.toml")
    return root


def run_python(
    code: str,
    *,
    pythonpath: Path,
    cwd: Path,
    env: dict[str, str] | None = None,
    args: list[str] | None = None,
    timeout: int = 120,
) -> subprocess.CompletedProcess:
    full_env = {k: v for k, v in os.environ.items() if k not in _PATH_ENV}
    full_env["PYTHONPATH"] = str(pythonpath)
    full_env["PYTHONDONTWRITEBYTECODE"] = "1"
    # A temporary home folder (HOME on macOS and Linux, USERPROFILE on Windows),
    # so the ~/storytold-video default never reaches the real one.
    home = str(Path(cwd) / "home")
    full_env["HOME"] = full_env["USERPROFILE"] = home
    full_env.update(env or {})
    command = [sys.executable, *(args or ["-c", code])]
    return subprocess.run(
        command, cwd=cwd, env=full_env, capture_output=True, text=True, timeout=timeout
    )


def load_plugin_package():
    """scripts/plugin_package.py as a module (it is a script, not part of the package)."""
    import importlib.util

    if "plugin_package" in sys.modules:
        return sys.modules["plugin_package"]
    spec = importlib.util.spec_from_file_location(
        "plugin_package", REPO_ROOT / "scripts" / "plugin_package.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["plugin_package"] = module
    spec.loader.exec_module(module)
    return module


def run_json(code: str, **kwargs) -> dict:
    """Run ``code`` (which prints one JSON object last) and return that object."""
    result = run_python(code, **kwargs)
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def load_setup():
    """setup.py as a module, without running setup() (it runs only as __main__)."""
    import importlib.util

    if "storytold_setup" in sys.modules:
        return sys.modules["storytold_setup"]
    spec = importlib.util.spec_from_file_location("storytold_setup", REPO_ROOT / "setup.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["storytold_setup"] = module
    spec.loader.exec_module(module)
    return module


def copy_library(dest: Path) -> list[str]:
    """Copy the files the wheel's instruction library carries into ``dest``."""
    files = load_setup().library_files(REPO_ROOT)
    for rel in files:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, target)
    return files


def tree_files(root: Path) -> list[str]:
    """Every file below ``root``, as sorted POSIX paths relative to it."""
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
