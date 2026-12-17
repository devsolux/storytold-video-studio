"""Contracts for 3D asset generation.

3D generation goes through a host-connected MCP server with the
``3d_generation`` capability; the asset manifest records generated meshes.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from storytold_video.tools.tool_registry import ToolRegistry


def test_registry_discovers_separate_3d_capabilities():
    registry = ToolRegistry()
    registry.discover("storytold_video.tools")
    assert not registry.get_by_capability("3d_asset_generation")
    assert not registry.get_by_capability("3d_world_rendering")


def test_asset_manifest_accepts_generated_mesh_type():
    schema = json.loads(
        Path("src/storytold_video/schemas/artifacts/asset_manifest.schema.json").read_text(
            encoding="utf-8"
        )
    )
    jsonschema.validate(
        {
            "version": "1.0",
            "assets": [
                {
                    "id": "hero-cottage",
                    "type": "3d_asset",
                    "path": "assets/3d/hero-cottage.glb",
                    "source_tool": "host_mcp:3d_generation",
                    "scene_id": "village",
                }
            ],
        },
        schema,
    )
