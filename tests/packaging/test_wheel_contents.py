"""The built distribution carries the whole package, every runtime resource and the
instruction library (guide, skills, Layer 3 packs), and nothing from the checkout-only
workspace. Built offline from a temporary copy (sdist first, then the wheel from the
sdist), so the checkout is untouched."""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile

import pytest
from packaging_helpers import PACKAGE_SRC, REPO_ROOT, copy_library, copy_package, load_setup

pytest.importorskip("build")
pytest.importorskip("setuptools")


@pytest.fixture(scope="module")
def wheel(tmp_path_factory) -> zipfile.ZipFile:
    source = tmp_path_factory.mktemp("wheel source")
    copy_package(source / "src")
    for name in ("pyproject.toml", "setup.py", "README.md", "LICENSE", "NOTICE.md"):
        shutil.copy2(REPO_ROOT / name, source / name)
    copy_library(source)
    out = tmp_path_factory.mktemp("dist")
    result = subprocess.run(
        [sys.executable, "-m", "build", "--no-isolation", "--outdir", str(out), str(source)],
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout[-4000:] + result.stderr[-4000:]
    assert len(list(out.glob("*.tar.gz"))) == 1
    (path,) = out.glob("storytold_video-*-py3-none-any.whl")
    with zipfile.ZipFile(path) as zf:
        yield zf


def _expected_files() -> set[str]:
    package = {
        "storytold_video/" + p.relative_to(PACKAGE_SRC).as_posix()
        for p in PACKAGE_SRC.rglob("*")
        if p.is_file()
        and "__pycache__" not in p.parts
        and not p.name.startswith(".")
        and p.suffix != ".pyc"
    }
    library = {f"storytold_video/library/{rel}" for rel in load_setup().library_files(REPO_ROOT)}
    return package | library


def test_wheel_has_every_module_and_resource(wheel):
    names = set(wheel.namelist())
    assert _expected_files() - names == set()


def test_wheel_has_only_the_package(wheel):
    tops = {n.split("/", 1)[0] for n in wheel.namelist()}
    dist_info = {t for t in tops if t.endswith(".dist-info")}
    assert tops - dist_info == {"storytold_video"}
    packaged = {n for n in wheel.namelist() if n.startswith("storytold_video/")}
    assert packaged - _expected_files() == set()


def test_wheel_metadata_and_entry_points(wheel):
    dist_info = next(n.split("/", 1)[0] for n in wheel.namelist() if ".dist-info/" in n)
    metadata = wheel.read(f"{dist_info}/METADATA").decode()
    assert "Name: storytold-video" in metadata
    assert "Requires-Python: >=3.11" in metadata
    assert "License-Expression: MIT" in metadata.splitlines()
    for extra in ("dev", "gpu", "tts"):
        assert f"Provides-Extra: {extra}" in metadata
    for license_file in ("LICENSE", "NOTICE.md"):
        assert f"License-File: {license_file}" in metadata
        packaged_license = wheel.read(f"{dist_info}/licenses/{license_file}")
        assert packaged_license == (REPO_ROOT / license_file).read_bytes()
    entry_points = wheel.read(f"{dist_info}/entry_points.txt").decode()
    assert "storytold-backlot = storytold_video.backlot.__main__:main" in entry_points
    assert "storytold-video = storytold_video.cli:main" in entry_points


def test_wheel_carries_the_instruction_library(wheel):
    names = set(wheel.namelist())
    library = "storytold_video/library/"
    for rel in ("docs/AGENT_GUIDE.md", "skills/INDEX.md", ".agents/skills/ffmpeg/SKILL.md"):
        assert library + rel in names
        assert wheel.read(library + rel) == (REPO_ROOT / rel).read_bytes()
    assert not any("storytold-release-sync" in n for n in names)
    assert not any(n.startswith(library) and n.rsplit("/", 1)[-1].startswith(".") for n in names)
