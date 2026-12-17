#!/usr/bin/env python3
"""Remove generated files from the checkout (``make clean`` and ``make clean-all``).

``make clean`` removes bytecode, tool caches, coverage output and packaging
output. ``make clean-all`` (``--all``) also removes the environments make
creates (the virtual environment, ``.ci/`` and ``node_modules/``) so that
``make setup`` can start again from nothing.

Neither touches ``.env``, the workspace data (``projects/``, ``output/``,
``music_library/`` and the rest), accepted release bundles in ``dist/release/`` or
environments make does not create (such as ``.venv-wan/``), and nothing outside the
checkout is ever removed.

    python scripts/clean.py [--all] [--dry-run] [--venv-dir .venv] [--ci-dir .ci]
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import shutil
import sys
from pathlib import Path

# Removed wherever they appear, except inside the directories that are never searched.
CACHE_DIRS = ("__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", "*.egg-info")
CACHE_FILES = ("*.pyc", "*.pyo", ".coverage", ".coverage.*")
# Removed at the top of the checkout only: a build/ inside the sources is source.
TOP_LEVEL = (
    "build",
    ".eggs",
    "htmlcov",
    "coverage.xml",
    "pytest-of-*",
    ".backlot",  # Backlot's thumbnail cache
    ".npm-cache",  # NPM_CONFIG_CACHE, see .env.example
)
# Never searched: git data, environments and the workspace data.
SKIP_ANYWHERE = {".git", ".venv", "venv", ".venv-wan", ".ci", "node_modules", ".tox", ".nox"}
SKIP_TOP_LEVEL = {
    "projects",
    "output",
    "pipeline",
    "corpus",
    "music_library",
    "scratch",
    "internal",
}
BYTECODE = ("__pycache__", "*.pyc", "*.pyo")
# dist/ is build output (wheels, plugin ZIPs, the local marketplace) except dist/release/,
# which holds accepted release bundles (make release): clean and clean-all keep it.
DIST = "dist"
DIST_KEEP = {"release"}


def _matches(name: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns)


def _exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def environment_path(root: Path, value: str) -> Path:
    """Resolve --venv-dir/--ci-dir against the checkout; refuse anything outside it."""
    path = Path(os.path.normpath(root / value))
    if root not in path.parents:
        raise SystemExit(
            f"ERROR: {value!r} is not a directory inside {root}; refusing to remove it. "
            "Remove it yourself if you mean to."
        )
    return path


def find_targets(root: Path, *, everything: bool, venv_dir: Path, ci_dir: Path) -> list[Path]:
    targets = [root / name for name in sorted(os.listdir(root)) if _matches(name, TOP_LEVEL)]
    dist = root / DIST
    if dist.is_dir() and not dist.is_symlink():
        targets += [dist / name for name in sorted(os.listdir(dist)) if name not in DIST_KEEP]
    elif _exists(dist):
        targets.append(dist)
    if everything:
        targets += [path for path in (venv_dir, ci_dir, root / "node_modules") if _exists(path)]

    skip = {venv_dir, ci_dir, root / ".claude" / "worktrees", dist, *targets}
    skip.update(root / name for name in SKIP_TOP_LEVEL)
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        searched = []
        for name in sorted(dirnames):
            path = here / name
            if name in SKIP_ANYWHERE or path in skip:
                continue
            if _matches(name, CACHE_DIRS):
                targets.append(path)
            else:
                searched.append(name)
        dirnames[:] = searched
        targets += [here / name for name in sorted(filenames) if _matches(name, CACHE_FILES)]
    return targets


def remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--all", action="store_true", help="also remove the environments")
    parser.add_argument("--dry-run", action="store_true", help="list what would be removed")
    parser.add_argument("--venv-dir", default=".venv", help="the virtual environment (VENV_DIR)")
    parser.add_argument("--ci-dir", default=".ci", help="the local CI environments (CI_DIR)")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="the checkout (default: the one this script is in)",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    venv_dir = environment_path(root, args.venv_dir)
    ci_dir = environment_path(root, args.ci_dir)
    # Windows cannot delete the interpreter that is running this script.
    prefix = Path(sys.prefix).resolve()
    if args.all and os.name == "nt" and (prefix == venv_dir or venv_dir in prefix.parents):
        raise SystemExit(
            f"ERROR: this Python runs from {venv_dir}; deactivate it, then run make clean-all again."
        )

    targets = find_targets(root, everything=args.all, venv_dir=venv_dir, ci_dir=ci_dir)
    if not targets:
        print("==> Nothing to clean.")
        return 0

    verb = "Would remove" if args.dry_run else "Removed"
    bytecode = 0
    for path in targets:
        if not args.dry_run:
            remove(path)
        if _matches(path.name, BYTECODE):
            bytecode += 1
        else:
            print(f"    {verb.lower()} {path.relative_to(root).as_posix()}")
    if bytecode:
        print(f"    {verb.lower()} {bytecode} bytecode cache(s) (__pycache__, *.pyc, *.pyo)")
    print(f"==> {verb} {len(targets)} path(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
