"""``python -m backlot`` stays a documented entry point in a checkout and
delegates to the packaged CLI."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_shim_is_thin():
    shim = sorted(p.name for p in (REPO_ROOT / "backlot").iterdir() if p.suffix == ".py")
    assert shim == ["__init__.py", "__main__.py"]
    assert "storytold_video.backlot.__main__" in (REPO_ROOT / "backlot" / "__main__.py").read_text(
        encoding="utf-8"
    )


def test_python_m_backlot_runs_the_packaged_cli():
    result = subprocess.run(
        [sys.executable, "-m", "backlot", "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "serve" in result.stdout and "open" in result.stdout


def test_shim_explains_a_missing_install():
    # -S skips site-packages, so the package is not importable: the shim must
    # say how to install it instead of failing with a bare traceback.
    result = subprocess.run(
        [sys.executable, "-S", "-m", "backlot", "serve"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 1
    assert "make install" in result.stderr and "Traceback" not in result.stderr
