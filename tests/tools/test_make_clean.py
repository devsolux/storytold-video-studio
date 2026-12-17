"""`make clean` and `make clean-all` (scripts/clean.py).

clean removes caches and build output and leaves environments alone; clean-all
also removes the environments make creates. Neither may touch .env, the
workspace data or anything outside the checkout.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "clean.py"

GENERATED = [
    "src/pkg/__pycache__/mod.cpython-311.pyc",
    "tests/__pycache__/test_mod.cpython-311.pyc",
    "src/pkg/stray.pyc",
    "src/pkg.egg-info/PKG-INFO",
    ".pytest_cache/README.md",
    ".ruff_cache/CACHEDIR.TAG",
    ".mypy_cache/missing",
    ".coverage",
    "htmlcov/index.html",
    "coverage.xml",
    "build/lib/pkg/mod.py",
    "dist/pkg-1.0-py3-none-any.whl",
    "dist/pkg-1.0-plugin.zip",
    "dist/marketplace/plugins/pkg/plugin.json",
    "pytest-of-someone/pytest-0/scratch",
    ".backlot/thumb.png",
    ".npm-cache/_cacache/index",
]
ENVIRONMENTS = [
    ".venv/bin/python",
    ".venv/lib/__pycache__/site.cpython-311.pyc",
    ".ci/py3.12/bin/python",
    "node_modules/pkg/index.js",
]
KEPT = [
    ".env",
    ".env.example",
    "src/pkg/mod.py",
    "src/pkg/build/helper.py",  # only the top-level build/ is packaging output
    "projects/demo/__pycache__/keep.pyc",  # workspace data is never searched
    "music_library/track.mp3",
    ".venv-wan/lib/__pycache__/keep.pyc",  # an environment make does not create
    ".git/hooks/__pycache__/keep.pyc",
    "dist/release/1.0/SHA256SUMS",  # accepted release bundles (make release)
]


def _make_tree(root: Path, paths: list[str]) -> None:
    for rel in paths:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")


def _clean(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *args],
        capture_output=True,
        text=True,
        timeout=60,
    )


def _missing(root: Path, paths: list[str]) -> list[str]:
    return [rel for rel in paths if not (root / rel).exists()]


def _present(root: Path, paths: list[str]) -> list[str]:
    return [rel for rel in paths if (root / rel).exists()]


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    _make_tree(tmp_path, GENERATED + ENVIRONMENTS + KEPT)
    return tmp_path


def test_clean_removes_caches_and_build_output_only(checkout):
    result = _clean(checkout)

    assert result.returncode == 0, result.stdout + result.stderr
    assert _present(checkout, GENERATED) == []
    assert _missing(checkout, ENVIRONMENTS + KEPT) == []


def test_clean_all_also_removes_the_environments(checkout):
    result = _clean(checkout, "--all")

    assert result.returncode == 0, result.stdout + result.stderr
    assert _present(checkout, GENERATED + ENVIRONMENTS) == []
    assert _missing(checkout, KEPT) == []


def test_clean_all_honours_custom_environment_directories(checkout):
    _make_tree(checkout, ["envs/dev/bin/python", "ci-runs/log.txt"])

    result = _clean(checkout, "--all", "--venv-dir", "envs/dev", "--ci-dir", "ci-runs")

    assert result.returncode == 0, result.stdout + result.stderr
    assert not (checkout / "envs" / "dev").exists()
    assert not (checkout / "ci-runs").exists()
    # .venv and .ci are not this checkout's environments any more, so they stay.
    assert (checkout / ".venv" / "bin" / "python").exists()
    assert (checkout / ".ci" / "py3.12" / "bin" / "python").exists()


def test_dry_run_lists_without_removing(checkout):
    result = _clean(checkout, "--all", "--dry-run")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "would remove dist" in result.stdout
    assert "would remove .venv" in result.stdout
    assert _missing(checkout, GENERATED + ENVIRONMENTS + KEPT) == []


@pytest.mark.parametrize("venv_dir", ["..", ".", "../elsewhere", "/"])
def test_refuses_an_environment_that_is_not_inside_the_checkout(tmp_path, venv_dir):
    root = tmp_path / "checkout"
    _make_tree(tmp_path, ["elsewhere/keep.txt", "checkout/dist/pkg.whl"])

    result = _clean(root, "--all", "--venv-dir", venv_dir)

    assert result.returncode != 0
    assert "refusing to remove" in result.stderr
    assert (tmp_path / "elsewhere" / "keep.txt").exists()
    assert (root / "dist" / "pkg.whl").exists()


def test_nothing_to_clean(tmp_path):
    result = _clean(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "Nothing to clean" in result.stdout


@pytest.mark.skipif(shutil.which("make") is None, reason="make is not installed")
def test_make_targets_run_the_script(checkout):
    (checkout / "scripts").mkdir()
    shutil.copy(SCRIPT, checkout / "scripts" / "clean.py")
    shutil.copy(REPO_ROOT / "Makefile", checkout / "Makefile")

    clean = subprocess.run(
        ["make", "clean"], cwd=checkout, capture_output=True, text=True, timeout=60
    )
    assert clean.returncode == 0, clean.stdout + clean.stderr
    assert _present(checkout, GENERATED) == []
    assert _missing(checkout, ENVIRONMENTS + KEPT) == []

    # clean-all reinstalls with `make setup`; -n shows that without installing anything.
    plan = subprocess.run(
        ["make", "-n", "clean-all"], cwd=checkout, capture_output=True, text=True, timeout=60
    )
    assert plan.returncode == 0, plan.stdout + plan.stderr
    assert "scripts/clean.py --all" in plan.stdout
    assert "install -e ." in plan.stdout
    assert (checkout / ".venv" / "bin" / "python").exists()
