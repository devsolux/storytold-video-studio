"""Pipeline manifests express native needs and name only registered tools.

Native app needs are `native_apps: [{app, role, required}]` per stage (ids from
src/storytold_video/resources/native/native_apps.json); host MCP generation needs are
`host_mcp_capabilities: [{capability, role, required}]` (categories from
src/storytold_video/native/inventory.CATEGORIES). Every composing pipeline's compose stage
requires `video_compose` and names FilmCraft as the required timeline owner.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from storytold_video.native.inventory import CATEGORIES
from storytold_video.pipeline_loader import (
    _check_native_needs,
    get_stage_host_mcp_capabilities,
    get_stage_native_apps,
    load_pipeline,
    native_app_ids,
)
from storytold_video.tools.tool_registry import registry

ROOT = Path(__file__).resolve().parents[2]
MANIFESTS = sorted(
    p.stem for p in (ROOT / "src/storytold_video/resources/pipelines").glob("*.yaml")
)
TOOL_FIELDS = (
    "required_tools",
    "optional_tools",
    "tools_available",
    "fallback_tools",
    "preferred_tools",
)


def _stages(manifest):
    for stage in manifest.get("stages", []):
        yield stage
        yield from stage.get("sub_stages", []) or []


@pytest.mark.parametrize("name", MANIFESTS)
def test_manifest_names_only_registered_tools(name):
    registry.discover()
    known = set(registry.list_all())
    manifest = load_pipeline(name)
    unknown = set()
    for stage in _stages(manifest):
        for field in TOOL_FIELDS:
            unknown |= {t for t in stage.get(field) or [] if t not in known}
    for mode in manifest.get("production_modes", []) or []:
        for field in ("required_tools", "optional_tools"):
            unknown |= {t for t in mode.get(field) or [] if t not in known}
    unknown |= {
        t
        for t in (manifest.get("reference_input") or {}).get("analysis_tools", [])
        if t not in known
    }
    assert not unknown, f"{name} names unregistered tools: {sorted(unknown)}"


@pytest.mark.parametrize("name", MANIFESTS)
def test_compose_stage_is_native(name):
    manifest = load_pipeline(name)
    compose = [s for s in manifest["stages"] if s["name"] == "compose"]
    if not compose:
        pytest.skip(f"{name} has no compose stage")
    assert "video_compose" in compose[0].get("required_tools", []), (
        f"{name} compose must require video_compose"
    )
    apps = get_stage_native_apps(manifest, "compose")
    assert any(a["app"] == "filmcraft" and a["required"] for a in apps), (
        f"{name} compose must name filmcraft as the required timeline owner"
    )


@pytest.mark.parametrize("name", MANIFESTS)
def test_native_needs_use_catalog_ids_and_inventory_categories(name):
    manifest = load_pipeline(name)
    ids = native_app_ids()
    for stage in manifest["stages"]:
        for need in get_stage_native_apps(manifest, stage["name"]):
            assert need["app"] in ids
            assert need["role"]
        for need in get_stage_host_mcp_capabilities(manifest, stage["name"]):
            assert need["capability"] in CATEGORIES
            assert need["role"]


def test_loader_rejects_unknown_native_app_and_capability():
    manifest = load_pipeline("animation")
    bad_app = copy.deepcopy(manifest)
    bad_app["stages"][0].setdefault("native_apps", []).append({"app": "unknowncraft", "role": "x"})
    with pytest.raises(ValueError, match="unknowncraft"):
        _check_native_needs(bad_app)
    bad_cap = copy.deepcopy(manifest)
    bad_cap["stages"][0].setdefault("host_mcp_capabilities", []).append(
        {"capability": "web_search", "role": "x"}
    )
    with pytest.raises(ValueError, match="web_search"):
        _check_native_needs(bad_cap)
