"""Capability-level text-to-speech selector over LOCAL speech tools.

Discovery is automatic: every registered tool with capability="tts" that runs on
this machine without network access (today ``piper_tts``) is a candidate.

Remote speech generation is not done from Python. When no local tool fits, the
selector returns ``{"route": "host_mcp", "capability": "tts", "reason": ...}``
so the AI host can pick a connected MCP server from its capability inventory
(see ``tools.provider_routing``).
"""

from __future__ import annotations

from typing import Any

from storytold_video.tools.base_tool import (
    BaseTool,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)
from storytold_video.tools.provider_routing import (
    filter_explicit_route,
    host_mcp_result,
    host_mcp_route,
    is_local_generator,
    no_local_fit_reason,
)


class TTSSelector(BaseTool):
    name = "tts_selector"
    version = "0.3.0"
    tier = ToolTier.VOICE
    capability = "tts"
    provider = "selector"
    stability = ToolStability.BETA
    runtime = ToolRuntime.HYBRID
    # The selected tool's own agent_skills are returned as required_agent_skills.
    agent_skills: list[str] = []

    capabilities = [
        "text_to_speech",
        "provider_selection",
    ]
    supports = {
        "user_preference_routing": True,
        "offline_fallback": True,
        "multilingual": True,
        "host_mcp_route": True,
    }
    best_for = [
        "preflight tool selection among local voices",
        "user-facing recommendation flows",
        "handing remote speech generation to a host-connected MCP server",
    ]

    input_schema = {
        "type": "object",
        "required": ["text"],
        "properties": {
            "preferred_tool": {
                "type": "string",
                "description": "Exact local tool name; never falls back to another local tool.",
            },
            "hosting_provider": {
                "type": "string",
                "description": "Required tool provider label (e.g. piper); never falls back.",
            },
            "text": {"type": "string"},
            "voice_id": {
                "type": "string",
                "description": "Voice ID passed through to the selected tool when it accepts one.",
            },
            "voice": {
                "type": "string",
                "description": "Voice name or ID passed through to the selected tool when it accepts one.",
            },
            "model": {
                "type": "string",
                "description": "Exact voice/model (e.g. an installed Piper voice); only tools that vouch for it are eligible.",
            },
            "model_id": {
                "type": "string",
                "description": "Exact model id; forwarded as model_id to tools that take it.",
            },
            "speed": {
                "type": "number",
                "minimum": 0.25,
                "maximum": 4.0,
                "description": "Speaking speed hint for tools that support it.",
            },
            "language_code": {
                "type": "string",
                "description": "Language code hint, such as en-US.",
            },
            "timestamps": {
                "type": "boolean",
                "default": False,
                "description": "Request word timestamps when the selected tool supports them.",
            },
            "seed": {
                "type": "integer",
                "description": "Optional generation seed for tools that support reproducible speech.",
            },
            "voice_performance": {
                "type": "object",
                "description": "Structured voice-performance plan or section delivery cues from the script artifact.",
            },
            "sample_mode": {
                "type": "boolean",
                "default": False,
                "description": "True when generating an approval sample before batch narration.",
            },
            "output_format": {
                "type": ["string", "object"],
                "description": "Audio output format passed through to the selected tool.",
            },
            "preferred_provider": {
                "type": "string",
                "description": "Local provider name or 'auto'. Valid values are discovered at runtime from the registry.",
                "default": "auto",
            },
            "allowed_providers": {
                "type": "array",
                "items": {"type": "string"},
            },
            "operation": {
                "type": "string",
                "enum": ["generate", "rank"],
                "default": "generate",
                "description": "Operation mode. 'rank' returns scored local rankings without generating.",
            },
            "output_path": {"type": "string"},
        },
    }

    def _providers(self) -> list[BaseTool]:
        """Local speech tools discovered from the registry (no remote APIs)."""
        from storytold_video.tools.tool_registry import registry

        registry.ensure_discovered()
        return [
            t
            for t in registry.get_by_capability("tts")
            if t.name != self.name and is_local_generator(t)
        ]

    @property
    def fallback_tools(self) -> list[str]:
        """Dynamically built from the discovered local tools."""
        return [t.name for t in self._providers()]

    @property
    def provider_matrix(self) -> dict[str, dict[str, str]]:
        """Built at runtime from each local tool's best_for field."""
        matrix = {}
        for tool in self._providers():
            strength = ", ".join(tool.best_for) if tool.best_for else tool.name
            matrix[tool.provider] = {"tool": tool.name, "strength": strength}
        return matrix

    def get_status(self) -> ToolStatus:
        if any(tool.get_status() == ToolStatus.AVAILABLE for tool in self._providers()):
            return ToolStatus.AVAILABLE
        return ToolStatus.UNAVAILABLE

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        candidates = self._providers()
        if not candidates:
            return 0.0
        tool, _ = self._select_best_tool(inputs, candidates, self._prepare_task_context(inputs))
        return tool.estimate_cost(inputs) if tool else 0.0

    def _host_route_args(self) -> tuple[str, dict[str, Any]]:
        """Reason and details of the host_mcp route when no local voice fits."""
        registered = self._providers()
        reason = no_local_fit_reason(self.capability, registered)
        return reason, {
            "operation": "text_to_speech",
            "inventory_categories": [self.capability],
            "local_tools_considered": sorted(t.name for t in registered),
        }

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        from storytold_video.planning.scoring import rank_providers

        task_context = self._prepare_task_context(inputs)
        candidates = filter_explicit_route(inputs, self._providers())

        # Rank mode — return scored local rankings without generating
        if inputs.get("operation") == "rank":
            rankings = rank_providers(candidates, task_context)
            data: dict[str, Any] = {
                "rankings": self._serialize_rankings(candidates, rankings),
                "explanation": "\n".join(r.explain() for r in rankings[:5]),
                "normalized_task_context": task_context,
            }
            if not any(t.get_status() == ToolStatus.AVAILABLE for t in candidates):
                reason, details = self._host_route_args()
                data["host_mcp"] = host_mcp_route(self.capability, reason, **details)
            return ToolResult(success=True, data=data)

        # Normal generation — scored selection among local tools only
        tool, score = self._select_best_tool(inputs, candidates, task_context)
        if tool is None:
            reason, details = self._host_route_args()
            return host_mcp_result(self.capability, reason, **details)

        try:
            adapted = self._adapt_inputs(tool, inputs)
        except (ValueError, TypeError) as exc:
            return ToolResult(success=False, error=str(exc))
        result = tool.execute(adapted)
        if result.success:
            result.data.setdefault("selected_tool", tool.name)
            result.data["selected_provider"] = tool.provider
            result.data["selection_reason"] = (
                score.explain() if score else f"Selected {tool.provider} ({tool.name})"
            )
            if score:
                result.data["provider_score"] = score.to_dict()
            result.data.update(self._tool_context_payload(tool))
            result.data["alternatives_considered"] = [
                t.name
                for t in candidates
                if t.name != tool.name and t.get_status().value == "available"
            ]
        return result

    @staticmethod
    def _adapt_inputs(tool: BaseTool, inputs: dict[str, Any]) -> dict[str, Any]:
        """Translate capability-level controls to tool-native inputs."""
        adapted = dict(inputs)
        props = tool.input_schema.get("properties", {})
        if inputs.get("model") and "model_id" in props and "model" not in props:
            if inputs.get("model_id") and inputs["model_id"] != inputs["model"]:
                raise ValueError("model and model_id disagree")
            adapted["model_id"] = inputs["model"]
            adapted.pop("model", None)
        return adapted

    def _select_best_tool(
        self,
        inputs: dict[str, Any],
        candidates: list[BaseTool],
        task_context: dict[str, Any],
    ) -> tuple[BaseTool | None, object]:
        """Select the best local TTS tool using scored ranking."""
        from storytold_video.planning.scoring import rank_providers

        candidates = filter_explicit_route(inputs, candidates)
        preferred = inputs.get("preferred_provider", "auto")
        allowed = set(inputs.get("allowed_providers") or [])
        if allowed:
            candidates = [tool for tool in candidates if tool.provider in allowed]

        rankings = rank_providers(candidates, task_context)

        tool_by_name: dict[str, BaseTool] = {}
        for tool in candidates:
            if tool.name not in tool_by_name and tool.get_status() == ToolStatus.AVAILABLE:
                tool_by_name[tool.name] = tool

        if preferred != "auto":
            for score_item in rankings:
                if score_item.provider == preferred and score_item.tool_name in tool_by_name:
                    return tool_by_name[score_item.tool_name], score_item

        for score_item in rankings:
            if score_item.tool_name in tool_by_name:
                return tool_by_name[score_item.tool_name], score_item

        return None, None

    def _prepare_task_context(self, inputs: dict[str, Any]) -> dict[str, Any]:
        from storytold_video.planning.scoring import normalize_task_context

        return normalize_task_context(
            inputs.get("task_context", {}),
            prompt=inputs.get("text", ""),
            capability=self.capability,
            operation=inputs.get("operation", "generate"),
        )

    @staticmethod
    def _tool_context_payload(tool: BaseTool) -> dict[str, Any]:
        info = tool.get_info()
        return {
            "selected_tool_agent_skills": info.get("agent_skills", []),
            "required_agent_skills": info.get("agent_skills", []),
            "selected_tool_usage_location": info.get("usage_location"),
            "selected_tool_best_for": info.get("best_for", []),
        }

    def _serialize_rankings(
        self, candidates: list[BaseTool], rankings: list[object]
    ) -> list[dict[str, Any]]:
        tool_by_name = {tool.name: tool for tool in candidates}
        serialized: list[dict[str, Any]] = []
        for score in rankings:
            item = score.to_dict()
            tool = tool_by_name.get(score.tool_name)
            if tool:
                info = tool.get_info()
                item["agent_skills"] = info.get("agent_skills", [])
                item["usage_location"] = info.get("usage_location")
                item["best_for"] = info.get("best_for", [])
                item["status"] = str(tool.get_status())
            serialized.append(item)
        return serialized
