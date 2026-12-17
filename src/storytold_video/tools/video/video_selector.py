"""Capability-level video selector over LOCAL video generation tools.

Discovery is automatic: every registered tool with capability="video_generation"
that runs on this machine without network access (``wan_video``,
``hunyuan_video``, ``ltx_video_local``, ``cogvideo_video``, ``comfyui_video``)
is a candidate. Stock tools that share the capability name (``pexels_video``,
``pixabay_video``) search existing footage; they are listed as degraded
fallbacks but are never ranked as generators.

Remote generation is not done from Python. When no local tool fits, the
selector returns ``{"route": "host_mcp", "capability": "video_generation",
"reason": ...}`` so the AI host can pick a connected MCP server from its
capability inventory (see ``tools.provider_routing``).

``STORYTOLD_LOCAL_MODEL`` names the preferred local model variant (for example
``wan2.2-ti2v-5b`` or ``ltx2-local``). The tool whose ``model_variant`` enum
declares it is preferred, and the variant is passed to that tool as
``model_variant`` unless the caller set one.
"""

from __future__ import annotations

import os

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


class VideoSelector(BaseTool):
    name = "video_selector"
    version = "0.4.0"
    tier = ToolTier.GENERATE
    capability = "video_generation"
    provider = "selector"
    stability = ToolStability.BETA
    runtime = ToolRuntime.HYBRID
    agent_skills = ["comfyui"]

    # Operations that REQUIRE motion: an image-only tool (image_selector) is not
    # an acceptable last-resort fallback for these, so fallback_tools_for() drops it.
    MOTION_REQUIRED_OPERATIONS = frozenset(
        {
            "image_to_video",
            "reference_to_video",
            "video_edit",
            "video_to_video_edit",
            "video_to_video_reference",
        }
    )
    # Default score gap for the preferred_provider override (see input_schema).
    PREFERRED_PROVIDER_GAP = 0.15
    #: Preferred local model variant (e.g. wan2.2-ti2v-5b, hunyuan-1.5, ltx2-local).
    LOCAL_MODEL_ENV = "STORYTOLD_LOCAL_MODEL"
    #: Capability-inventory categories for a host_mcp route, most specific first.
    _INVENTORY_CATEGORIES = {
        "image_to_video": ["image_to_video", "video_generation"],
    }

    capabilities = [
        "text_to_video",
        "image_to_video",
        "reference_to_video",
        "video_edit",
        "video_to_video_edit",
        "video_to_video_reference",
        "provider_selection",
    ]
    supports = {
        "user_preference_routing": True,
        "offline_fallback": True,
        "reference_image": True,
        "host_mcp_route": True,
    }
    best_for = [
        "preflight routing among local video generators",
        "user-facing recommendation flows",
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
                "description": "Required tool provider label (e.g. wan, comfyui); never falls back.",
            },
            "prompt": {"type": "string"},
            "preferred_provider": {
                "type": "string",
                "description": "Local provider name or 'auto'. Valid values are discovered at runtime from the registry.",
                "default": "auto",
            },
            "preferred_provider_gap": {
                "type": "number",
                "minimum": 0,
                "maximum": 1,
                "default": 0.15,
                "description": (
                    "Max weighted-score gap (0-1) within which an explicit preferred_provider "
                    "overrides the top-ranked provider. If the preferred provider's best score "
                    "falls more than this far below the overall top, the preference is ignored "
                    "and the top-ranked provider wins. Default 0.15 — honors a preference unless "
                    "it would drag selection to a drastically worse provider."
                ),
            },
            "allowed_providers": {"type": "array", "items": {"type": "string"}},
            "operation": {
                "type": "string",
                "enum": [
                    "text_to_video",
                    "image_to_video",
                    "reference_to_video",
                    "video_edit",
                    "video_to_video_edit",
                    "video_to_video_reference",
                    "rank",
                ],
                "default": "text_to_video",
            },
            "target_operation": {
                "type": "string",
                "enum": [
                    "text_to_video",
                    "image_to_video",
                    "reference_to_video",
                    "video_edit",
                    "video_to_video_edit",
                    "video_to_video_reference",
                ],
                "description": "Operation to score when operation='rank'.",
                "default": "text_to_video",
            },
            "aspect_ratio": {
                "type": "string",
                "enum": ["16:9", "9:16", "1:1"],
                "default": "16:9",
                "description": "Video aspect ratio. Passed through to the selected tool.",
            },
            "duration": {
                "type": "string",
                "description": "Duration hint (e.g., '5', '10'). Passed through to the selected tool.",
            },
            "reference_image_path": {
                "type": "string",
                "description": "Local path to a reference image for image_to_video. Passed to local tools as a path; never uploaded.",
            },
            "reference_image_url": {
                "type": "string",
                "description": "URL of a reference image for image_to_video.",
            },
            "reference_image_urls": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Reference image URLs for reference-conditioned video.",
            },
            "reference_image_paths": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Local reference image paths for reference-conditioned video.",
            },
            "reference_video_url": {
                "type": "string",
                "description": "Reference video URL for video-conditioned generation.",
            },
            "reference_video_path": {
                "type": "string",
                "description": "Local reference video path for video-conditioned generation.",
            },
            "reference_video_urls": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Reference video URLs for mixed-media generation.",
            },
            "reference_video_paths": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Local reference video paths for mixed-media generation.",
            },
            "reference_audio_urls": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Reference audio URLs for mixed-media generation.",
            },
            "reference_audio_paths": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Local reference audio paths for mixed-media generation.",
            },
            "last_image_url": {
                "type": "string",
                "description": "Optional final frame for first/last-frame generation.",
            },
            "last_image_path": {
                "type": "string",
                "description": "Optional local final frame.",
            },
            "video_url": {
                "type": "string",
                "description": "Source video URL for video editing.",
            },
            "video_path": {
                "type": "string",
                "description": "Local source video for video editing.",
            },
            "image_url": {
                "type": "string",
                "description": "Alias for reference_image_url.",
            },
            "resolution": {
                "type": "string",
                "description": "Resolution hint for tools that support named output resolutions.",
            },
            "model_name": {
                "type": "string",
                "description": "Exact model name; only tools that declare it are eligible.",
            },
            "model": {
                "type": "string",
                "description": "Exact model id; only tools that declare it are eligible (otherwise host_mcp).",
            },
            "model_variant": {
                "type": "string",
                "description": (
                    "Local model variant (e.g. wan2.2-ti2v-5b, hunyuan-1.5, ltx2-local, cogvideo-5b). "
                    "Only the tool that declares it is eligible. Defaults to STORYTOLD_LOCAL_MODEL "
                    "when that variant belongs to the selected tool."
                ),
            },
            "workflow_json": {
                "type": "string",
                "description": (
                    "Optional full ComfyUI workflow JSON. Routes to a custom-workflow-capable "
                    "provider (e.g. comfyui_video) based on server availability, not bundled "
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
        """Local video generators discovered from the registry (no stock, no remote)."""
        from storytold_video.tools.tool_registry import registry

        registry.ensure_discovered()
        return [
            t
            for t in registry.get_by_capability("video_generation")
            if t.name != self.name and is_local_generator(t)
        ]

    def _stock_tools(self) -> list[BaseTool]:
        """Stock footage search tools: degraded fallbacks, never ranked as generators."""
        from storytold_video.tools.tool_registry import registry

        registry.ensure_discovered()
        return [
            t
            for t in registry.get_by_capability("video_generation")
            if t.name != self.name and is_stock_source(t)
        ]

    @property
    def fallback_tools(self) -> list[str]:
        """Static (input-agnostic) fallback list for external consumers / contracts.

        See :meth:`fallback_tools_for` for the input-aware form used during
        routing, which drops ``image_selector`` for motion-required briefs.
        """
        return self._fallback_names() + ["image_selector"]

    def _fallback_names(self) -> list[str]:
        return [t.name for t in self._providers()] + [t.name for t in self._stock_tools()]

    #: one first-frame image and no operation means image_to_video; without this the
    #: call scored as text_to_video and an image-only provider was filtered out
    _FIRST_FRAME_KEYS = ("reference_image_path", "reference_image_url", "image_url")

    @classmethod
    def _with_operation(cls, inputs: dict[str, object]) -> dict[str, object]:
        if inputs.get("operation") or not any(inputs.get(k) for k in cls._FIRST_FRAME_KEYS):
            return inputs
        return {**inputs, "operation": "image_to_video"}

    def fallback_tools_for(self, inputs: dict[str, object]) -> list[str]:
        """Input-aware fallback list used during routing.

        ``image_selector`` is a legitimate degraded last-resort for a still-image
        brief (text_to_video with no motion requirement), but for motion-required
        operations (image_to_video / reference_to_video) an image-only fallback
        silently defeats the brief. Gate it here at the selector layer so a direct
        caller — with no director skill enforcing the prohibition — still cannot
        fall back to an image tool when motion was requested.
        """
        tools = self._fallback_names()
        operation = self._with_operation(inputs).get("operation", "text_to_video")
        if operation in self.MOTION_REQUIRED_OPERATIONS:
            return tools
        return tools + ["image_selector"]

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

    def estimate_cost(self, inputs: dict[str, object]) -> float:
        inputs = self._with_operation(inputs)
        candidates = self._filter_candidates(inputs, self._providers())
        if not candidates:
            return 0.0
        tool, _ = self._select_best_tool(inputs, candidates, self._prepare_task_context(inputs))
        return tool.estimate_cost(inputs) if tool else 0.0

    def estimate_runtime(self, inputs: dict[str, object]) -> float:
        inputs = self._with_operation(inputs)
        candidates = self._providers()
        if not candidates:
            return 0.0
        tool, _ = self._select_best_tool(inputs, candidates, self._prepare_task_context(inputs))
        return tool.estimate_runtime(inputs) if tool else 0.0

    def _host_route_details(self, operation: str, candidates: list[BaseTool]) -> dict[str, object]:
        return {
            "operation": operation,
            "inventory_categories": self._INVENTORY_CATEGORIES.get(operation, [self.capability]),
            "local_tools_considered": sorted(t.name for t in candidates),
        }

    def execute(self, inputs: dict[str, object]) -> ToolResult:
        from storytold_video.planning.scoring import rank_providers

        inputs = self._with_operation(inputs)
        candidates = self._providers()

        # Rank mode — return scored local rankings without generating
        if inputs.get("operation") == "rank":
            rank_inputs = self._rank_inputs(inputs)
            task_context = self._prepare_task_context(rank_inputs)
            ranked = self._filter_candidates(rank_inputs, candidates)
            rankings = rank_providers(ranked, task_context)
            data: dict[str, object] = {
                "rankings": self._serialize_rankings(ranked, rankings),
                "explanation": "\n".join(r.explain() for r in rankings[:5]),
                "normalized_task_context": task_context,
            }
            if not any(self._tool_selectable(t, rank_inputs) for t in ranked):
                operation = str(rank_inputs.get("operation", "text_to_video"))
                data["host_mcp"] = host_mcp_route(
                    self.capability,
                    no_local_fit_reason(self.capability, candidates, operation=operation),
                    **self._host_route_details(operation, candidates),
                )
            return ToolResult(success=True, data=data)

        # Normal generation — scored selection among local tools only
        task_context = self._prepare_task_context(inputs)
        tool, score = self._select_best_tool(inputs, candidates, task_context)
        if tool is None:
            operation = str(inputs.get("operation", "text_to_video"))
            return host_mcp_result(
                self.capability,
                no_local_fit_reason(self.capability, candidates, operation=operation),
                **self._host_route_details(operation, candidates),
            )

        # Adapt input keys: stock-style tools use 'query' while generators use 'prompt'
        adapted = dict(inputs)
        tool_props = getattr(tool, "input_schema", {}).get("properties", {})
        if "query" in tool_props and "query" not in adapted:
            adapted["query"] = adapted.get("prompt", "")
        # ``image_url`` is the selector-level alias of ``reference_image_url``.
        if (
            adapted.get("image_url")
            and "image_url" not in tool_props
            and "reference_image_url" in tool_props
            and not adapted.get("reference_image_url")
        ):
            adapted["reference_image_url"] = adapted["image_url"]
        # Local reference images stay local: reference_image_path is passed as a
        # path and is never uploaded anywhere.
        variant = self._configured_variant_for(tool, inputs)
        if variant:
            adapted["model_variant"] = variant

        result = tool.execute(adapted)
        if result.success:
            result.data.setdefault("selected_tool", tool.name)
            result.data["selected_provider"] = tool.provider
            result.data["selection_reason"] = (
                score.explain() if score else f"Selected {tool.provider} ({tool.name})"
            )
            if score:
                result.data["provider_score"] = score.to_dict()
            if variant:
                result.data["model_variant_source"] = self.LOCAL_MODEL_ENV
            result.data.update(self._tool_context_payload(tool))
            result.data["alternatives_considered"] = [
                t.name
                for t in candidates
                if t.name != tool.name and t.get_status().value == "available"
            ]
            # Input-aware fallback list (drops image_selector for motion-required briefs).
            result.data.setdefault("fallback_tools", self.fallback_tools_for(inputs))
        return result

    # ---- STORYTOLD_LOCAL_MODEL -------------------------------------------

    @staticmethod
    def _declared_variants(tool: BaseTool) -> list[str]:
        """The model variants a tool declares in its ``model_variant`` enum."""
        prop = getattr(tool, "input_schema", {}).get("properties", {}).get("model_variant", {})
        enum = prop.get("enum") if isinstance(prop, dict) else None
        return [str(v) for v in enum or []]

    @classmethod
    def _configured_local_variant(cls) -> str:
        return os.environ.get(cls.LOCAL_MODEL_ENV, "").strip().lower()

    @classmethod
    def _variant_of(cls, tool: BaseTool, variant: str) -> str | None:
        """The tool's canonical spelling of ``variant`` if the tool declares it."""
        if not variant:
            return None
        return next(
            (v for v in cls._declared_variants(tool) if v.lower() == variant.lower()),
            None,
        )

    def _configured_variant_for(self, tool: BaseTool, inputs: dict[str, object]) -> str | None:
        """STORYTOLD_LOCAL_MODEL as ``model_variant`` when it belongs to ``tool``.

        A caller-supplied ``model_variant`` always wins; a configured variant that
        the chosen tool does not declare is never forwarded to it.
        """
        if inputs.get("model_variant"):
            return None
        variant = self._variant_of(tool, self._configured_local_variant())
        operation = str(self._with_operation(dict(inputs)).get("operation", "text_to_video"))
        if variant and not self._variant_supports(variant, operation):
            # e.g. wan2.1-1.3b for image_to_video: let the tool use its default variant
            # instead of forwarding a variant it would refuse.
            return None
        return variant

    @staticmethod
    def _variant_supports(variant: str, operation: str) -> bool:
        """Whether the variant's declared operations include ``operation`` (undeclared = assume yes)."""
        from storytold_video.tools.video import _shared

        for table in (
            "WAN_VARIANTS",
            "HUNYUAN_VARIANTS",
            "LTX_LOCAL_VARIANTS",
            "COGVIDEO_VARIANTS",
        ):
            meta = getattr(_shared, table, {}).get(variant)
            if meta is not None:
                ops = meta.get("operations")
                return ops is None or operation in ops
        return True

    def _configured_variant_owner(
        self, inputs: dict[str, object], candidates: list[BaseTool]
    ) -> BaseTool | None:
        if inputs.get("model_variant") or inputs.get("preferred_tool"):
            return None
        variant = self._configured_local_variant()
        return next((t for t in candidates if self._variant_of(t, variant)), None)

    def _select_best_tool(
        self,
        inputs: dict[str, object],
        candidates: list[BaseTool],
        task_context: dict[str, object],
    ) -> tuple[BaseTool | None, object]:
        """Select the best local tool using scored ranking.

        ``preferred_provider`` (or, in auto mode, the tool that owns the
        ``STORYTOLD_LOCAL_MODEL`` variant) is honored when its score is within
        ``preferred_provider_gap`` of the top; the scoring engine drives the rest.
        """
        from storytold_video.planning.scoring import rank_providers

        preferred = inputs.get("preferred_provider", "auto")
        allowed = set(inputs.get("allowed_providers") or [])
        if allowed:
            candidates = [tool for tool in candidates if tool.provider in allowed]
        candidates = self._filter_candidates(inputs, candidates)

        # STORYTOLD_LOCAL_MODEL names a model variant; prefer the TOOL that declares
        # it (keyed by tool name, never by provider string, so a variant can only
        # ever steer selection toward the local tool that actually runs it).
        preferred_tool_name = None
        if preferred == "auto":
            owner = self._configured_variant_owner(inputs, candidates)
            preferred_tool_name = owner.name if owner else None

        rankings = rank_providers(candidates, task_context)

        # Selectable tools, keyed by NAME (not provider). Keying by provider
        # string shadowed one of two tools that legitimately share a provider,
        # so only the first-registered was ever reachable. Keying by name keeps
        # every tool selectable; ranking picks the best.
        selectable_by_name: dict[str, BaseTool] = {
            tool.name: tool for tool in candidates if self._tool_selectable(tool, inputs)
        }

        def _tool_for(score: object) -> BaseTool | None:
            return selectable_by_name.get(getattr(score, "tool_name", None))

        def _is_preferred(score: object) -> bool:
            if preferred_tool_name is not None:
                return getattr(score, "tool_name", None) == preferred_tool_name
            return getattr(score, "provider", None) == preferred

        # A preference is honored ONLY when its best ranked tool is within a
        # configurable score gap of the overall top.
        if (preferred != "auto" or preferred_tool_name) and rankings:
            try:
                gap = float(inputs.get("preferred_provider_gap", self.PREFERRED_PROVIDER_GAP))
            except (TypeError, ValueError):
                gap = self.PREFERRED_PROVIDER_GAP
            top_score = rankings[0].weighted_score
            preferred_score = next(
                (s for s in rankings if _is_preferred(s) and _tool_for(s) is not None),
                None,
            )
            if preferred_score is not None and preferred_score.weighted_score >= top_score - gap:
                return _tool_for(preferred_score), preferred_score

        # Return the highest-scored selectable tool
        for score in rankings:
            tool = _tool_for(score)
            if tool is not None:
                return tool, score

        return None, None

    def _prepare_task_context(self, inputs: dict[str, object]) -> dict[str, object]:
        from storytold_video.planning.scoring import normalize_task_context

        return normalize_task_context(
            inputs.get("task_context", {}),
            prompt=str(inputs.get("prompt", "")),
            capability=self.capability,
            operation=str(inputs.get("operation", "text_to_video")),
        )

    @staticmethod
    def _rank_inputs(inputs: dict[str, object]) -> dict[str, object]:
        rank_inputs = dict(inputs)
        rank_inputs["operation"] = inputs.get("target_operation", "text_to_video")
        return rank_inputs

    @staticmethod
    def _tool_context_payload(tool: BaseTool) -> dict[str, object]:
        info = tool.get_info()
        return {
            "selected_tool_agent_skills": info.get("agent_skills", []),
            "required_agent_skills": info.get("agent_skills", []),
            "selected_tool_usage_location": info.get("usage_location"),
            "selected_tool_best_for": info.get("best_for", []),
        }

    def _serialize_rankings(
        self, candidates: list[BaseTool], rankings: list[object]
    ) -> list[dict[str, object]]:
        tool_by_name = {tool.name: tool for tool in candidates}
        serialized: list[dict[str, object]] = []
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
        self,
        inputs: dict[str, object],
        candidates: list[BaseTool],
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

        # An explicit model_variant is a hard constraint: only the tool that
        # declares the variant can run it, so nothing else stays eligible.
        exact_variant = inputs.get("model_variant")
        if exact_variant:
            candidates = [tool for tool in candidates if self._variant_of(tool, str(exact_variant))]

        # A caller-supplied custom workflow is provider-specific (ComfyUI graph
        # JSON). Route it only to custom-workflow-capable providers whose server
        # is reachable — bundled-model readiness is irrelevant in that case.
        if self._has_custom_workflow(inputs):
            return [t for t in candidates if self._custom_workflow_eligible(t, inputs)]

        operation = inputs.get("operation", "text_to_video")
        if operation == "rank":
            operation = inputs.get("target_operation", "text_to_video")

        # Only tools that can actually perform the operation stay eligible. There
        # is no "nobody claims it, so keep everyone" fallback any more: a local
        # tool that cannot honor the operation does not fit, and the request
        # goes to a host-connected MCP server (host_mcp route) instead.
        filtered: list[BaseTool] = []
        for tool in candidates:
            supports = getattr(tool, "supports", {})
            props = getattr(tool, "input_schema", {}).get("properties", {})

            if operation == "image_to_video":
                if (
                    supports.get("image_to_video")
                    or "image_url" in props
                    or "reference_image_url" in props
                ) and self._operation_ready(tool, "image_to_video"):
                    filtered.append(tool)
                continue

            if operation == "reference_to_video":
                if supports.get("reference_to_video") or "reference_image_urls" in props:
                    filtered.append(tool)
                continue

            # A tool that enumerates its operations cannot run one outside the list.
            declared = props.get("operation", {})
            declared_ops = declared.get("enum") if isinstance(declared, dict) else None
            if declared_ops and operation not in declared_ops:
                continue
            if self._operation_ready(tool, str(operation)):
                filtered.append(tool)

        return filtered

    @staticmethod
    def _operation_ready(tool: BaseTool, operation: str) -> bool:
        checker = getattr(tool, "is_operation_available", None)
        if not callable(checker):
            return True
        return bool(checker(operation))

    @staticmethod
    def _has_custom_workflow(inputs: dict[str, object]) -> bool:
        return bool(inputs.get("workflow_json") or inputs.get("workflow_path"))

    def _custom_workflow_eligible(self, tool: BaseTool, inputs: dict[str, object]) -> bool:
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

    def _tool_selectable(self, tool: BaseTool, inputs: dict[str, object]) -> bool:
        """A provider is selectable if it is AVAILABLE, or if it can serve a
        caller-supplied custom workflow even while bundled models report DEGRADED."""
        if tool.get_status() == ToolStatus.AVAILABLE:
            return True
        return self._custom_workflow_eligible(tool, inputs)
