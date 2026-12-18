"""Tool registry with status, stability, and support-envelope reporting.

The registry discovers all registered tools, reports their availability,
and lets the orchestrator/agents query capabilities by tier, status, etc.
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from collections.abc import Iterable
from types import ModuleType
from typing import Any

from storytold_video.tools.base_tool import BaseTool, ToolStability, ToolStatus, ToolTier

TOOLS_PACKAGE = "storytold_video.tools"
# Package names from before the src layout, accepted by discover().
_LEGACY_PACKAGE_NAMES = {"tools": TOOLS_PACKAGE}


# Unicode punctuation that breaks on Windows cp1252 stdout. Map each to an
# ASCII equivalent. This only touches strings rendered by registry helpers
# that an agent is likely to print to the user at preflight — not docstrings,
# comments, or markdown.
_UNICODE_DASH_REPLACEMENTS = {
    "\u2014": "--",  # em dash
    "\u2013": "-",  # en dash
    "\u2212": "-",  # minus sign
    "\u2018": "'",  # left single quote
    "\u2019": "'",  # right single quote
    "\u201c": '"',  # left double quote
    "\u201d": '"',  # right double quote
    "\u2026": "...",  # ellipsis
}


def _scrub_unicode_dashes(value: Any) -> Any:
    """Recursively normalize unicode punctuation in str leaves to ASCII.

    Used to keep `discovery_summary()` output readable on Windows cp1252
    stdout. Does NOT modify dict/list structure or non-string values.
    """
    if isinstance(value, str):
        out = value
        for needle, repl in _UNICODE_DASH_REPLACEMENTS.items():
            if needle in out:
                out = out.replace(needle, repl)
        return out
    if isinstance(value, list):
        return [_scrub_unicode_dashes(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_scrub_unicode_dashes(item) for item in value)
    if isinstance(value, dict):
        return {k: _scrub_unicode_dashes(v) for k, v in value.items()}
    return value


class ToolRegistry:
    """Central registry of all storytold-video tools."""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}
        self._discovered_packages: set[str] = set()

    def register(self, tool: BaseTool) -> None:
        """Register a tool instance."""
        if not tool.name:
            raise ValueError("Tool must have a non-empty name")
        self._tools[tool.name] = tool

    def clear(self) -> None:
        """Clear registered tools and discovery state."""
        self._tools.clear()
        self._discovered_packages.clear()

    def register_module(self, module: ModuleType) -> list[str]:
        """Register all concrete BaseTool subclasses defined in a module."""
        registered: list[str] = []
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if cls is BaseTool or not issubclass(cls, BaseTool):
                continue
            if cls.__module__ != module.__name__ or inspect.isabstract(cls):
                continue
            tool = cls()
            self.register(tool)
            registered.append(tool.name)
        return registered

    @staticmethod
    def _load_dotenv() -> None:
        """Load the workspace .env into os.environ if present, so tools can find API keys."""
        import os

        from storytold_video.paths import env_file

        env_path = env_file()
        if env_path is None or not env_path.is_file():
            return
        import re

        with open(env_path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip()
                # Quoted value: take the content inside the quotes verbatim.
                if value[:1] in ("'", '"'):
                    quote = value[0]
                    end = value.find(quote, 1)
                    value = value[1:end] if end != -1 else value[1:]
                else:
                    # Strip an inline comment ('#' at line start or after
                    # whitespace) so "KEY=   # note" yields "" not "# note".
                    match = re.search(r"(^|\s)#", value)
                    if match:
                        value = value[: match.start()]
                    value = value.strip()
                if key and (key not in os.environ or not os.environ[key].strip()):
                    os.environ[key] = value

    def discover(self, package_name: str = TOOLS_PACKAGE) -> list[str]:
        """Import a package tree and register any concrete tools it defines.

        ``"tools"`` (the pre-package name) is accepted as an alias of
        ``storytold_video.tools``.
        """
        package_name = _LEGACY_PACKAGE_NAMES.get(package_name, package_name)
        self._load_dotenv()
        package = importlib.import_module(package_name)
        discovered: list[str] = []
        package_paths = getattr(package, "__path__", None)
        if package_paths is None:
            return self.register_module(package)

        for module_info in pkgutil.walk_packages(package_paths, f"{package.__name__}."):
            if module_info.name.endswith(".base_tool") or module_info.name.endswith(
                ".tool_registry"
            ):
                continue
            module = importlib.import_module(module_info.name)
            discovered.extend(self.register_module(module))

        self._discovered_packages.add(package_name)
        return discovered

    def ensure_discovered(self, package_name: str = TOOLS_PACKAGE) -> None:
        """Load tool modules once before reporting capabilities."""
        package_name = _LEGACY_PACKAGE_NAMES.get(package_name, package_name)
        if package_name not in self._discovered_packages:
            self.discover(package_name)

    def get(self, name: str) -> BaseTool | None:
        """Get a tool by name."""
        return self._tools.get(name)

    def list_all(self) -> list[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def get_by_tier(self, tier: ToolTier) -> list[BaseTool]:
        """Get all tools in a given tier."""
        return [t for t in self._tools.values() if t.tier == tier]

    def get_by_capability(self, capability: str) -> list[BaseTool]:
        """Get all tools registered for a top-level capability family."""
        return [t for t in self._tools.values() if t.capability == capability]

    def capability_coverage(self, tool_names: Iterable[str]) -> dict[str, dict[str, int]]:
        """Count available concrete providers for capabilities touched by tools.

        Selector tools identify a capability but are excluded from its provider
        totals, and so are stock search tools (Pexels, Pixabay): they find existing
        media, so they do not provide generation, and the selectors never rank them
        as generators. Unknown tool names are ignored so stale optional manifest
        entries do not hide coverage for tools that are still registered.
        """
        from storytold_video.tools.provider_routing import is_stock_source

        self.ensure_discovered()
        capabilities = {
            tool.capability for name in tool_names if (tool := self._tools.get(name)) is not None
        }
        coverage: dict[str, dict[str, int]] = {}
        for capability in sorted(capabilities):
            providers = [
                tool
                for tool in self._tools.values()
                if tool.capability == capability
                and tool.provider != "selector"
                and not is_stock_source(tool)
            ]
            coverage[capability] = {
                "available": sum(tool.get_status() == ToolStatus.AVAILABLE for tool in providers),
                "total": len(providers),
            }
        return coverage

    def uncovered_capabilities(self, tool_names: Iterable[str]) -> list[str]:
        """Return touched capability families with no available provider."""
        return [
            capability
            for capability, counts in self.capability_coverage(tool_names).items()
            if counts["available"] == 0
        ]

    def get_by_provider(self, provider: str) -> list[BaseTool]:
        """Get all tools backed by a specific provider."""
        return [t for t in self._tools.values() if t.provider == provider]

    def get_by_status(self, status: ToolStatus) -> list[BaseTool]:
        """Get all tools with a given status."""
        return [t for t in self._tools.values() if t.get_status() == status]

    def get_available(self) -> list[BaseTool]:
        """Get all tools that are currently available."""
        return self.get_by_status(ToolStatus.AVAILABLE)

    def get_unavailable(self) -> list[BaseTool]:
        """Get all tools that are currently unavailable."""
        return self.get_by_status(ToolStatus.UNAVAILABLE)

    def get_by_stability(self, stability: ToolStability) -> list[BaseTool]:
        """Get all tools at a given stability level."""
        return [t for t in self._tools.values() if t.stability == stability]

    def find_by_capability(self, capability: str) -> list[BaseTool]:
        """Find tools that declare a given capability."""
        return [t for t in self._tools.values() if capability in t.capabilities]

    def find_fallback(self, tool_name: str) -> BaseTool | None:
        """Find the fallback tool for a given tool, if declared and available."""
        tool = self.get(tool_name)
        if tool is None:
            return None
        candidates = list(tool.fallback_tools or [])
        if tool.fallback and tool.fallback not in candidates:
            candidates.append(tool.fallback)
        for name in candidates:
            fb = self.get(name)
            if fb and fb.get_status() == ToolStatus.AVAILABLE:
                return fb
        return None

    def support_envelope(self) -> dict[str, Any]:
        """Generate a full support-envelope report for all tools.

        Returns a dict mapping tool name to its contract info + live status.
        This is the primary report the orchestrator uses to understand
        what the system can and cannot do.
        """
        self.ensure_discovered()
        report: dict[str, Any] = {}
        for name, tool in self._tools.items():
            info = tool.get_info()
            report[name] = info
        return report

    def capability_catalog(self) -> dict[str, list[dict[str, Any]]]:
        """Group the support envelope by top-level capability."""
        self.ensure_discovered()
        grouped: dict[str, list[dict[str, Any]]] = {}
        for tool in self._tools.values():
            grouped.setdefault(tool.capability, []).append(tool.get_info())
        for items in grouped.values():
            items.sort(key=lambda item: (item["provider"], item["name"]))
        return dict(sorted(grouped.items()))

    def provider_catalog(self) -> dict[str, list[dict[str, Any]]]:
        """Group the support envelope by provider."""
        self.ensure_discovered()
        grouped: dict[str, list[dict[str, Any]]] = {}
        for tool in self._tools.values():
            grouped.setdefault(tool.provider, []).append(tool.get_info())
        for items in grouped.values():
            items.sort(key=lambda item: (item["capability"], item["name"]))
        return dict(sorted(grouped.items()))

    def tier_summary(self) -> dict[str, dict[str, int]]:
        """Summarize tool counts by tier and status.

        Returns:
            {"core": {"available": 5, "unavailable": 2, "degraded": 0}, ...}
        """
        summary: dict[str, dict[str, int]] = {}
        for tier in ToolTier:
            tier_tools = self.get_by_tier(tier)
            counts = {"available": 0, "unavailable": 0, "degraded": 0}
            for t in tier_tools:
                status = t.get_status().value
                counts[status] = counts.get(status, 0) + 1
            if tier_tools:
                summary[tier.value] = counts
        return summary

    def provider_menu(self) -> dict[str, dict[str, Any]]:
        """Generate a capability-grouped provider menu for user-facing display.

        Returns a dict like:
        {
            "video_generation": {
                "available": [{"name": ..., "provider": ..., "best_for": ...}],
                "unavailable": [{"name": ..., "provider": ..., "install_instructions": ...}],
                "total": 12,
                "configured": 2,
            },
            ...
        }

        This powers the agent's preflight provider menu — the agent reads this
        output and presents it to the user.  Adding a new tool to src/storytold_video/tools/ is
        enough; this method auto-discovers it.
        """
        self.ensure_discovered()
        menu: dict[str, dict[str, Any]] = {}

        # Skip selectors — they aggregate, they aren't providers themselves
        tools = [t for t in self._tools.values() if t.provider != "selector"]

        for tool in tools:
            cap = tool.capability
            if cap not in menu:
                menu[cap] = {"available": [], "unavailable": [], "total": 0, "configured": 0}

            info = tool.get_info()
            status = tool.get_status()
            entry = {
                "name": tool.name,
                "provider": tool.provider,
                "runtime": tool.runtime.value,
                "best_for": tool.best_for,
                "dependencies": info.get("dependencies", []),
                "install_instructions": tool.install_instructions,
                "status": status.value,
            }
            for extra_key in (
                "source_provider_menu",
                "source_provider_summary",
                "render_engines",
                "provider_matrix",
                "setup_offer",
                "operation_statuses",
                "resource_profiles",
                "resource_profile_note",
            ):
                if extra_key in info:
                    entry[extra_key] = info[extra_key]

            if status == ToolStatus.AVAILABLE:
                menu[cap]["available"].append(entry)
                menu[cap]["configured"] += 1
            else:
                menu[cap]["unavailable"].append(entry)
            menu[cap]["total"] += 1

        for bucket in menu.values():
            bucket["available"].sort(key=lambda entry: (entry["provider"], entry["name"]))
            bucket["unavailable"].sort(key=lambda entry: (entry["provider"], entry["name"]))

        return dict(sorted(menu.items()))

    def discovery_summary(
        self,
        inventory: dict[str, Any] | None = None,
        constraints: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Discover-phase rollup, MCP-first. Passive: nothing is launched, installed or registered.

        Order of preference the agent presents to the user:

        1. ``native_apps`` - Storytold-reviewed native apps (FilmCraft owns the
           timeline and export) with every blocker and the fix it would take;
        2. ``mcp_capabilities`` - capabilities of other MCP servers the host
           reports as connected (from ``inventory``), each judged against the
           user's ``constraints`` (no_paid, local_only, no_external_asset_transfer,
           fully_offline; unknown cost is never treated as free);
        3. ``local_capabilities`` - local inference, source acquisition and
           analysis tools in this repo, with the model downloads that would need
           the user's authorization at Execute.

        There are no provider menus or API-key setup offers: remote generation
        is reached only through MCP servers the user connected to the host.
        """
        from storytold_video.native.eligibility import native_status
        from storytold_video.native.inventory import external_capabilities, policy_admits
        from storytold_video.state.model_downloads import download_notes

        self.ensure_discovered()
        constraints = dict(constraints or {})
        status = native_status(inventory=inventory)
        native_apps = [
            {
                "app": row["app"],
                "name": row["name"],
                "roles": row["roles"],
                "eligible": row["eligible"],
                "server": row["server"],
                "version": (row["observations"].get("version") or {}).get("value"),
                "blockers": [
                    {k: b[k] for k in ("code", "message", "fix") if k in b} for b in row["blockers"]
                ],
            }
            for row in status["apps"]
        ]
        film = next((a for a in native_apps if a["app"] == "filmcraft"), None)
        composition = {
            "render_runtime": "native",
            "timeline_owner": "filmcraft",
            "ready": bool(film and film["eligible"]),
            "blockers": film["blockers"]
            if film
            else [{"code": "not_adopted", "message": "FilmCraft missing from catalog"}],
        }

        native_servers = {a["server"] for a in native_apps if a["server"]}
        mcp: dict[str, list[dict[str, Any]]] = {}
        for category, entries in external_capabilities(inventory, native_servers).items():
            judged = []
            for entry in entries:
                admitted, reason = policy_admits(entry, constraints)
                judged.append({**entry, "admitted": admitted, "reason": reason})
            mcp[category] = judged

        local: list[dict[str, Any]] = []
        local_setup_offers: list[dict[str, Any]] = []
        runtime_warnings: list[str] = []
        for cap, bucket in self.provider_menu().items():
            # Only structured offers a local tool declares (e.g. start a local ComfyUI server).
            # No env-var/API-key heuristics: remote access goes through host MCP servers.
            for entry in bucket["unavailable"]:
                if entry.get("setup_offer"):
                    local_setup_offers.append(
                        {
                            "capability": cap,
                            "tool": entry["name"],
                            "runtime": entry.get("runtime"),
                            **entry["setup_offer"],
                        }
                    )
            local.append(
                {
                    "capability": cap,
                    "available": sorted(e["name"] for e in bucket["available"]),
                    "unavailable": [
                        {"tool": e["name"], "install": e.get("install_instructions") or ""}
                        for e in bucket["unavailable"]
                    ],
                }
            )
            for entry in bucket["available"] + bucket["unavailable"]:
                if entry.get("resource_profile_note"):
                    runtime_warnings.append(f"{entry['name']}: {entry['resource_profile_note']}")

        result = {
            "methodology": ["discover", "enhance", "execute"],
            "native_apps": native_apps,
            "composition": composition,
            "mcp_capabilities": mcp,
            "inventory": status["inventory"],
            "constraints": constraints,
            "local_capabilities": local,
            "local_setup_offers": local_setup_offers,
            "local_model_downloads": download_notes(self._tools),
            "host_config_errors": status["host_config_errors"],
            "runtime_warnings": runtime_warnings,
            "notice": (
                "Passive discovery. Registrations, installs, upgrades and model downloads are proposals: "
                "each needs the user's explicit approval and is never done automatically."
            ),
        }
        return _scrub_unicode_dashes(result)

    # Post-hoc fix: narrow helper that keeps the registry output stdout-safe on
    # Windows cp1252 without imposing a new style rule on every tool author.

    def gpu_required_tools(self) -> list[str]:
        """List tools that require GPU (VRAM > 0)."""
        return [t.name for t in self._tools.values() if t.resource_profile.vram_mb > 0]

    def network_required_tools(self) -> list[str]:
        """List tools that require network access."""
        return [t.name for t in self._tools.values() if t.resource_profile.network_required]


# Singleton registry instance
registry = ToolRegistry()
