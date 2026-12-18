"""Passive native app status: what storytold-video may route to FilmCraft, SoundCraft and the rest.

Reads host MCP registrations (command and args only), hashes the registered
executables against the Storytold-reviewed binaries, applies the adopted launch
rules and, when the host supplies one, a fresh capability inventory. It never
launches an app, registers, installs, upgrades or edits a host configuration;
every fix it reports is a proposal for the user to approve.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from storytold_video.tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)


class NativeAppStatus(BaseTool):
    name = "native_app_status"
    version = "1.0.0"
    tier = ToolTier.CORE
    capability = "native_discovery"
    provider = "storytold-video"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC
    runtime = ToolRuntime.LOCAL
    capabilities = ["native_status", "registration_guidance", "external_mcp_capabilities"]
    best_for = [
        "Discover: which native apps are installed, direct, launch-compliant, version-verified and connected",
        "showing the exact registration command a user may approve",
    ]
    input_schema = {
        "type": "object",
        "properties": {
            "apps": {"type": "array", "items": {"type": "string"}},
            "inventory": {
                "type": ["object", "string"],
                "description": "host capability_inventory (src/storytold_video/schemas/artifacts/capability_inventory) or its path",
            },
            "requirements": {
                "type": "object",
                "description": "{app: {tools: [...], commands: [...]}}",
            },
        },
    }
    resource_profile = ResourceProfile(
        cpu_cores=1, ram_mb=64, vram_mb=0, disk_mb=0, network_required=False
    )
    side_effects: list[str] = []

    def get_status(self) -> ToolStatus:
        return ToolStatus.AVAILABLE

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        from storytold_video.native.eligibility import native_status
        from storytold_video.native.inventory import validate_inventory

        inventory = inputs.get("inventory")
        if inventory is not None:
            try:
                if isinstance(inventory, str):
                    inventory = json.loads(Path(inventory).read_text(encoding="utf-8"))
                validate_inventory(inventory)
            except Exception as exc:  # noqa: BLE001 - report, never guess
                return ToolResult(success=False, error=f"Invalid capability inventory: {exc}")
        status = native_status(
            inputs.get("apps"), inventory=inventory, requirements=inputs.get("requirements")
        )
        return ToolResult(success=True, data=status)
