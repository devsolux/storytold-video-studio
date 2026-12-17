"""No third-party native-app launcher, forwarding server or alternate catalog is required or recommended (§16)."""

from __future__ import annotations

import re
from pathlib import Path

from storytold_video.paths import NATIVE_CATALOG_PATH

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN = re.compile(
    r"mcp-remote|supergateway|mcp-proxy|mcp_proxy|mcp-bridge|craft-launcher|smithery|toolhive",
    re.IGNORECASE,
)
# Git-ignored output folders at the checkout root, which hold copies of package files.
BUILD_OUTPUT = {"build", "dist", ".venv", ".ci", ".venv-wan"}
SURFACES = [
    "pyproject.toml",
    "Makefile",
    ".env.example",
    "src/storytold_video/resources/native/native_apps.json",
    "README.md",
    "docs/AGENT_GUIDE.md",
    "docs/NATIVE_CATALOG.md",
]


def test_dependency_and_setup_surfaces_name_no_intermediary():
    hits = []
    for rel in SURFACES:
        path = ROOT / rel
        if path.is_file():
            hits += [
                f"{rel}: {m.group(0)}" for m in FORBIDDEN.finditer(path.read_text(encoding="utf-8"))
            ]
    for card in (ROOT / "skills" / "native").rglob("*.md"):
        hits += [
            f"{card.relative_to(ROOT)}: {m.group(0)}"
            for m in FORBIDDEN.finditer(card.read_text(encoding="utf-8"))
        ]
    assert hits == []


def test_catalog_is_the_only_native_catalog_and_launches_are_direct():
    import json

    data = json.loads(NATIVE_CATALOG_PATH.read_text())
    assert data["source"]["repository"].endswith("devsolux/storytold")
    for app in data["apps"]:
        assert app["executable"] == f"{app['id']}-cli"
    others = [
        p
        for p in ROOT.rglob("*apps*.json")
        if "node_modules" not in p.parts
        and p != NATIVE_CATALOG_PATH
        and "tests" not in p.parts
        # Build output (a wheel built in place copies the catalog into build/lib/).
        and p.relative_to(ROOT).parts[0] not in BUILD_OUTPUT
    ]
    assert others == []
