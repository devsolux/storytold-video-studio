"""Fixtures for the native layer. Nothing here launches an app or touches real host configs."""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path

import pytest

from storytold_video.native.catalog import NativeCatalog, load_catalog
from storytold_video.paths import NATIVE_CATALOG_PATH

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def base_catalog() -> NativeCatalog:
    return load_catalog()


def make_cli(directory: Path, executable: str, payload: bytes) -> Path:
    path = directory / executable
    path.write_bytes(payload)
    path.chmod(0o755)
    return path


@pytest.fixture
def fake_install(tmp_path):
    """A fake bin folder plus a catalog that 'reviewed' the fake binaries at chosen versions."""
    data = json.loads(NATIVE_CATALOG_PATH.read_text())
    bindir = tmp_path / "bin"
    bindir.mkdir()

    def install(app: str, version: str | None, payload: bytes | None = None) -> Path:
        row = next(a for a in data["apps"] if a["id"] == app)
        cli = make_cli(bindir, row["executable"], payload or f"{app}-{version}".encode())
        if version is not None:
            digest = hashlib.sha256(cli.read_bytes()).hexdigest()
            data["reviewed_binaries"][digest] = {
                "app": app,
                "version": version,
                "asset": "fixture",
                "archive_sha256": "0" * 64,
                "first_reviewed_in": "v0.0.0",
                "reviewed_in": ["v0.0.0"],
            }
        return cli

    def catalog() -> NativeCatalog:
        return NativeCatalog(copy.deepcopy(data))

    return type(
        "FakeInstall",
        (),
        {
            "bindir": bindir,
            "install": staticmethod(install),
            "catalog": staticmethod(catalog),
            "root": tmp_path,
        },
    )


def write_claude_config(home: Path, servers: dict) -> Path:
    path = home / ".claude.json"
    path.write_text(json.dumps({"mcpServers": servers, "oauthAccount": {"secret": "never-read"}}))
    os.utime(path, (1_700_000_000, 1_700_000_000))
    return path
