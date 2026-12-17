"""Fixtures for packaging and relocation tests (helpers: packaging_helpers.py)."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def spaced_tmp(tmp_path) -> Path:
    """A temporary folder whose path contains spaces."""
    path = tmp_path / "relocated dir with spaces"
    path.mkdir()
    return path
