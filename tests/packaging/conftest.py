"""Fixtures for packaging and relocation tests (helpers: packaging_helpers.py)."""

from __future__ import annotations

from pathlib import Path

import pytest
from packaging_helpers import REPO_ROOT, load_plugin_package


@pytest.fixture
def spaced_tmp(tmp_path) -> Path:
    """A temporary folder whose path contains spaces."""
    path = tmp_path / "relocated dir with spaces"
    path.mkdir()
    return path


@pytest.fixture
def plugin_cache(spaced_tmp: Path) -> Path:
    """The plugin as a host cache holds it: extracted from the ZIP users receive."""
    pp = load_plugin_package()
    src = pp.load_source(REPO_ROOT)
    zip_path = spaced_tmp / "build output" / src.zip_name
    pp.build_zip(src, zip_path)
    cache = spaced_tmp / "plugin cache" / src.name / src.version
    pp.extract_zip(zip_path, cache)
    pp.validate_package(cache, src)
    return cache
