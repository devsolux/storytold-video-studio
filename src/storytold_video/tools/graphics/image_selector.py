"""Capability-level image selector over LOCAL image generation tools.

Discovery is automatic: every registered tool with capability="image_generation"
that runs on this machine without network access (``local_diffusion``,
``qwen_image_21``, ``comfyui_image``) is a candidate. Stock tools that share the
capability name (``pexels_image``, ``pixabay_image``) search existing photos;
they are listed as degraded fallbacks but are never ranked as generators.

Remote generation is not done from Python. When no local tool fits, the
selector returns ``{"route": "host_mcp", "capability": "image_generation",
"reason": ...}`` so the AI host can pick a connected MCP server from its
capability inventory (see ``tools.provider_routing``).

Optional per-request hooks (duck-typed, resolved with ``getattr``; tools that
don't define them keep the static behaviour):

- ``accepts_image_input(inputs) -> bool``: decides whether the tool can take a
  reference image for this request (e.g. the template/workflow it selects has
  an image input). When defined, it alone decides whether the tool stays in an
  edit request, and ``image_path`` is forwarded even if the default schema
  doesn't list it. Only ``image_path`` is covered: ``image_paths``,
  ``image_url`` and ``image_urls`` must still be declared in ``input_schema``.
- ``get_status_for(inputs) -> ToolStatus``: readiness for this request; used
  instead of ``get_status()`` when choosing a provider.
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
    host_mcp_result,
    host_mcp_route,
    is_local_generator,
    is_stock_source,
    no_local_fit_reason,
)


class ImageSelector(BaseTool):
    name = "image_selector"
    version = "0.3.0"
    tier = ToolTier.GENERATE
    capability = "image_generation"
    provider = "selector"
    stability = ToolStability.BETA
    runtime = ToolRuntime.HYBRID
    agent_skills = ["comfyui", "flux-best-practices"]
    #: Capability-inventory categories for a host_mcp route, most specific first.
    _INVENTORY_CATEGORIES = {
        "edit": ["image_edit", "image_generation"],
        "precise_edit": ["image_edit", "image_generation"],
    }

    capabilities = [
        "generate_image",
        "provider_selection",
        "text_to_image",
    ]
    supports = {
        "user_preference_routing": True,
        "offline_fallback": True,
        "host_mcp_route": True,
    }
    best_for = [
        "preflight routing — pick the best local image generator for the task",
        "automatic fallback when the preferred local tool is unavailable",
        "handing remote generation to a host-connected MCP server",
    ]

    input_schema = {
        "type": "object",
        "required": ["prompt"],
        "properties": {
            "preferred_tool": {
                "type": "string",
                "description": "Exact local tool name; never falls back to another local tool.",
            },
            "hosting_provider": {
                "type": "string",
                "description": "Required tool provider label (e.g. comfyui, local_diffusion); never falls back.",
            },
            "prompt": {
                "type": "string",
                "description": "Image description used as the generation prompt.",
            },
            "negative_prompt": {
                "type": "string",
                "description": "What to avoid in the generated image. Passed to tools that support it.",
            },
            "width": {"type": "integer", "description": "Image width in pixels"},
            "height": {"type": "integer", "description": "Image height in pixels"},
            "seed": {
                "type": "integer",
                "description": "Random seed for reproducibility.",
            },
            "n": {
                "type": "integer",
                "description": "Number of image variations to request when supported.",
            },
            "aspect_ratio": {
                "type": "string",
                "description": "Aspect ratio hint for tools that support ratio-based generation.",
            },
            "resolution": {
                "type": "string",
                "description": "Resolution tier for tools that support named resolutions.",
            },
            "model_name": {
                "type": "string",
                "description": "Tool-neutral alias of model; forwarded as model when the tool takes model.",
            },
            "model": {
                "type": "string",
                "description": "Exact model id; only tools that declare or accept it are eligible (otherwise host_mcp).",
            },
            "generation_mode": {
                "type": "string",
                "enum": ["generate", "edit", "precise_edit"],
                "default": "generate",
                "description": "Use 'edit' when providing one or more source images.",
            },
            "image_url": {
                "type": "string",
                "description": "Single source image URL for edit-capable tools.",
            },
            "image_path": {
                "type": "string",
                "description": "Single local source image path for edit-capable tools.",
            },
            "image_urls": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Multiple source image URLs for compositing edits.",
            },
            "image_paths": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Multiple local source image paths for compositing edits.",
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
            "workflow_json": {
                "type": "string",
                "description": (
                    "Optional full ComfyUI workflow JSON. Routes to a custom-workflow-capable "
                    "provider (e.g. comfyui_image) based on server availability, not bundled "
                    "model readiness. Requires output_node."
                ),
            },
            "workflow_path": {
                "type": "string",
                "description": (
                    "Optional path to a ComfyUI workflow JSON file. Routes to a custom-workflow-"
                    "capable provider based on server availability. Requires output_node."
                ),
            },
            "output_node": {
                "type": "string",
                "description": "ComfyUI output node ID for a custom workflow_json/workflow_path.",
            },
            "workflow_name": {
                "type": "string",
                "description": "Optional human-readable provenance label for a custom workflow.",
            },
            "workflow_model": {
                "type": "string",
                "description": "Optional model/provenance label for a custom workflow.",
            },
            "workflow_model_stack": {
                "type": "array",
                "items": {"type": "object"},
                "description": "Optional provenance metadata for custom workflow dependencies.",
            },
            "output_path": {"type": "string"},
        },
    }

    def _providers(self) -> list[BaseTool]:
        """Local image generators discovered from the registry (no stock, no remote)."""
        from storytold_video.tools.tool_registry import registry

        registry.ensure_discovered()
        return [
            t
            for t in registry.get_by_capability("image_generation")
            if t.name != self.name and is_local_generator(t)
        ]

    def _stock_tools(self) -> list[BaseTool]:
        """Stock photo search tools: degraded fallbacks, never ranked as generators."""
        from storytold_video.tools.tool_registry import registry

        registry.ensure_discovered()
        return [
            t
            for t in registry.get_by_capability("image_generation")
            if t.name != self.name and is_stock_source(t)
        ]

    @property
    def fallback_tools(self) -> list[str]:
        """Local generators first, then stock search as a degraded fallback."""
        return [t.name for t in self._providers()] + [t.name for t in self._stock_tools()]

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

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        import logging

        from storytold_video.planning.scoring import rank_providers

        logger = logging.getLogger(__name__)
        task_context = self._prepare_task_context(inputs)
        candidates = self._filter_candidates(inputs, self._providers())

        # Rank mode — return scored local rankings without generating
        if inputs.get("operation") == "rank":
            rankings = rank_providers(candidates, task_context)
            data: dict[str, Any] = {
                "rankings": self._serialize_rankings(candidates, rankings),
                "explanation": "\n".join(r.explain() for r in rankings[:5]),
                "normalized_task_context": task_context,
            }
            if not any(self._tool_selectable(t, inputs) for t in candidates):
                reason, details = self._host_route_args(inputs)
                data["host_mcp"] = host_mcp_route(self.capability, reason, **details)
            return ToolResult(success=True, data=data)

        # Normal generation — scored selection among local tools only
        tool, score = self._select_best_tool(inputs, candidates, task_context)
        if tool is None:
            reason, details = self._host_route_args(inputs)
            return host_mcp_result(self.capability, reason, **details)

        # Adapt input keys: stock-style tools use 'query' while generators use 'prompt'
        adapted = dict(inputs)
        if hasattr(tool, "input_schema"):
            props = tool.input_schema.get("properties", {})
            if "query" in props and "query" not in adapted:
                adapted["query"] = adapted.get("prompt", "")
            # Normalize the selector's shared reference-image inputs for
            # providers whose native contract accepts an ``images`` array.
            if "images" in props and "images" not in adapted:
                refs = list(adapted.get("image_paths") or []) + list(
                    adapted.get("image_urls") or []
                )
                refs += [adapted[k] for k in ("image_path", "image_url") if adapted.get(k)]
                if refs:
                    adapted["images"] = refs
            # The selector exposes a provider-neutral ``model_name`` field,
            # while several providers call the same input ``model``.
            if "model_name" in adapted and "model" in props and "model" not in adapted:
                adapted["model"] = adapted["model_name"]
            if "n" in adapted and "number_of_images" in props:
                adapted["number_of_images"] = adapted["n"]
            if "n" in adapted and "num_images" in props and "num_images" not in adapted:
                adapted["num_images"] = adapted["n"]

        # Strip selector-only keys that downstream tools don't understand
        adapted.pop("preferred_provider", None)
        adapted.pop("allowed_providers", None)
        adapted.pop("preferred_tool", None)
        adapted.pop("hosting_provider", None)

        # Pass through generation params only to tools that accept them.
        if hasattr(tool, "input_schema"):
            props = dict(tool.input_schema.get("properties", {}))
            accepts_image = getattr(tool, "accepts_image_input", None)
            if accepts_image is not None and accepts_image(adapted):
                props.setdefault("image_path", {})
            stripped = []
            for passthrough_key in (
                "negative_prompt",
                "width",
                "height",
                "seed",
                "n",
                "aspect_ratio",
                "resolution",
                "generation_mode",
                "image_url",
                "image_path",
                "image_urls",
                "image_paths",
                "image_list",
                "element_list",
                "api_family",
                "model_name",
                "model",
                "image_reference",
                "image_fidelity",
                "human_fidelity",
                "result_type",
                "series_amount",
                "watermark",
                "callback_url",
                "external_task_id",
                "workflow_json",
                "workflow_path",
                "output_node",
                "workflow_name",
                "workflow_model",
                "workflow_model_stack",
            ):
                if passthrough_key in adapted and passthrough_key not in props:
                    stripped.append(f"{passthrough_key}={adapted.pop(passthrough_key)}")
            if stripped:
                logger.warning(
                    "image_selector: stripped unsupported params for %s: %s",
                    tool.name,
                    ", ".join(stripped),
                )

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

    def _host_route_args(self, inputs: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        """Reason and details of the host_mcp route for an unservable request."""
        registered = self._providers()
        mode = str(inputs.get("generation_mode") or "generate")
        if mode == "generate" and any(
            inputs.get(k) for k in ("image_url", "image_path", "image_urls", "image_paths")
        ):
            mode = "edit"
        reason = no_local_fit_reason(self.capability, registered, operation=mode)
        return reason, {
            "operation": mode,
            "inventory_categories": self._INVENTORY_CATEGORIES.get(mode, [self.capability]),
            "local_tools_considered": sorted(t.name for t in registered),
        }

    def _select_best_tool(
        self,
        inputs: dict[str, Any],
        candidates: list[BaseTool],
        task_context: dict[str, Any],
    ) -> tuple[BaseTool | None, object]:
        """Select the best local tool using scored ranking."""
        from storytold_video.planning.scoring import rank_providers

        preferred = inputs.get("preferred_provider", "auto")
        allowed = set(inputs.get("allowed_providers") or [])
        if allowed:
            candidates = [tool for tool in candidates if tool.provider in allowed]
        candidates = self._filter_candidates(inputs, candidates)

        rankings = rank_providers(candidates, task_context)

        tool_by_name: dict[str, BaseTool] = {}
        for tool in candidates:
            if tool.name not in tool_by_name and self._tool_selectable(tool, inputs):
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
            prompt=inputs.get("prompt", ""),
            capability=self.capability,
            operation=inputs.get("generation_mode", inputs.get("operation", "generate")),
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
                item["supports"] = info.get("supports", {})
                item["status"] = str(tool.get_status())
            serialized.append(item)
        return serialized

    def _filter_candidates(
        self, inputs: dict[str, Any], candidates: list[BaseTool]
    ) -> list[BaseTool]:
        from storytold_video.tools.provider_routing import filter_explicit_route

        candidates = filter_explicit_route(inputs, candidates)
        exact_model = inputs.get("model")
        if exact_model:
            model_matches = [
                tool
                for tool in candidates
                if exact_model
                in getattr(tool, "input_schema", {})
                .get("properties", {})
                .get("model", {})
                .get("enum", [])
                or exact_model in tool.get_info().get("model_catalog", {})
            ]
            candidates = model_matches

        # A caller-supplied custom workflow is provider-specific (ComfyUI graph
        # JSON). Route it only to custom-workflow-capable providers whose server
        # is reachable — bundled-model readiness is irrelevant in that case.
        if self._has_custom_workflow(inputs):
            return [t for t in candidates if self._custom_workflow_eligible(t, inputs)]

        wants_edit = (
            inputs.get("generation_mode") == "edit"
            or inputs.get("image_url")
            or inputs.get("image_path")
            or inputs.get("image_urls")
            or inputs.get("image_paths")
        )
        if not wants_edit:
            return candidates

        filtered: list[BaseTool] = []
        for tool in candidates:
            # Template tools decide per request: the ``workflow`` input can pick
            # an edit template even when the default one is text-only.
            accepts_image = getattr(tool, "accepts_image_input", None)
            if accepts_image is not None:
                if accepts_image(inputs):
                    filtered.append(tool)
                continue
            props = getattr(tool, "input_schema", {}).get("properties", {})
            supports = getattr(tool, "supports", {})
            if supports.get("image_edit") or any(
                key in props
                for key in (
                    "image",
                    "images",
                    "image_url",
                    "image_path",
                    "image_urls",
                    "image_paths",
                )
            ):
                filtered.append(tool)
        return filtered

    @staticmethod
    def _has_custom_workflow(inputs: dict[str, Any]) -> bool:
        return bool(inputs.get("workflow_json") or inputs.get("workflow_path"))

    def _custom_workflow_eligible(self, tool: BaseTool, inputs: dict[str, Any]) -> bool:
        """Whether a tool can run the caller-supplied custom workflow.

        Eligibility is based on server availability, not bundled-model readiness:
        a provider qualifies when it advertises ``custom_workflow`` support, an
        ``output_node`` is supplied, and its backend is reachable (status is not
        UNAVAILABLE).
        """
        if not self._has_custom_workflow(inputs):
            return False
        if not inputs.get("output_node"):
            return False
        supports = getattr(tool, "supports", {})
        if not supports.get("custom_workflow"):
            return False
        return tool.get_status() != ToolStatus.UNAVAILABLE

    def _tool_selectable(self, tool: BaseTool, inputs: dict[str, Any]) -> bool:
        """A provider is selectable if it is AVAILABLE, or if it can serve a
        caller-supplied custom workflow even while bundled models report DEGRADED."""
        status_for = getattr(tool, "get_status_for", None)
        status = status_for(inputs) if status_for else tool.get_status()
        if status == ToolStatus.AVAILABLE:
            return True
        return self._custom_workflow_eligible(tool, inputs)
