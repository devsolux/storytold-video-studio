"""Routing regression coverage for VideoSelector (REVIEW §8 #3, #5, #7, #10).

The selector had NO routing tests, so several routing defects shipped:

- #3 Same-provider dedup race: two tools sharing one provider string were
  keyed by provider in tool_by_provider, so only the first-registered was
  ever selectable. The other was invisible.
- #5 preferred_provider had no score-gap gate: it returned the preferred
  provider on the first ranking match regardless of how far below the top it
  scored (the comment claimed "unless drastically worse" but nothing enforced it).
- #7 fallback_tools appended image_selector unconditionally — a motion-required
  brief could fall back to an image-only tool.

The selector ranks LOCAL tools only and returns a ``host_mcp`` route when
nothing local fits. ``STORYTOLD_LOCAL_MODEL`` selects the model variant, not
just a provider string.

These tests exercise _select_best_tool / estimate_cost / estimate_runtime /
fallback_tools_for directly with stub tools, patching lib.scoring.rank_providers
for deterministic rankings so we test ROUTING logic, not the scorer.
"""

from __future__ import annotations

from typing import Any

import pytest

from storytold_video.tools.base_tool import ResourceProfile, ToolResult, ToolRuntime, ToolStatus
from storytold_video.tools.video.video_selector import VideoSelector


class _StubTool:
    """Minimal stand-in satisfying what _select_best_tool / _filter_candidates touch."""

    capability = "video_generation"

    def __init__(
        self,
        name: str,
        provider: str,
        *,
        supports_image_to_video: bool = True,
        status: ToolStatus = ToolStatus.AVAILABLE,
        cost: float = 0.10,
        runtime: float = 60.0,
        model_variants: tuple[str, ...] = (),
    ) -> None:
        self.name = name
        self.provider = provider
        self.quality_score: float | None = None
        self.best_for = [name]
        self.supports = {
            "text_to_video": True,
            "image_to_video": supports_image_to_video,
        }
        self.input_schema = {"properties": {"prompt": {}}}
        if model_variants:
            self.input_schema["properties"]["model_variant"] = {"enum": list(model_variants)}
        self._status = status
        self._cost = cost
        self._runtime = runtime
        self.last_execute_inputs: dict[str, Any] | None = None

    # --- BaseTool surface used by the selector -------------------------------
    def get_status(self) -> ToolStatus:
        return self._status

    def is_operation_available(self, operation: str) -> bool:
        return self.supports.get(operation, False)

    def get_info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "provider": self.provider,
            "agent_skills": [],
            "best_for": self.best_for,
            "supports": self.supports,
            "quality_score": self.quality_score,
        }

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        return self._cost

    def estimate_runtime(self, inputs: dict[str, Any]) -> float:
        return self._runtime

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        self.last_execute_inputs = dict(inputs)
        return ToolResult(success=True, data={})


# ProviderScore.weighted_score is a read-only computed property, so we can't
# override it per-instance. Instead _ScoreStub exposes the same attribute surface
# (provider / tool_name / weighted_score) the selector reads via getattr.
class _ScoreStub:
    def __init__(self, tool_name: str, provider: str, weighted: float) -> None:
        self.tool_name = tool_name
        self.provider = provider
        self.weighted_score = weighted

    def explain(self) -> str:  # noqa: D401 - selector may call this
        return f"{self.tool_name} ({self.provider}): {self.weighted_score:.2f}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool_name": self.tool_name,
            "provider": self.provider,
            "weighted_score": self.weighted_score,
        }


@pytest.fixture()
def rankings(monkeypatch):
    """Set the ranking table the patched rank_providers returns."""
    table: list[_ScoreStub] = []

    def fake_rank(candidates, task_context):  # noqa: ANN001
        return list(table)

    monkeypatch.setattr("storytold_video.planning.scoring.rank_providers", fake_rank)
    return table


# ---------------------------------------------------------------------------
# #3 — dedup race: two tools, same provider, must both be selectable
# ---------------------------------------------------------------------------


def test_two_tools_sharing_provider_are_both_selectable(rankings):
    """The higher-RANKED of two same-provider tools wins; the other isn't shadowed.

    Pre-fix, tool_by_provider keyed by provider string, so whichever of two
    same-provider tools registered second was unreachable even if it ranked higher.
    """
    first = _StubTool("wan_video", "wan")
    second = _StubTool("wan_comfy_video", "wan")
    rankings.extend(
        [
            _ScoreStub("wan_comfy_video", "wan", 0.90),  # ranked higher
            _ScoreStub("wan_video", "wan", 0.80),
        ]
    )

    tool, score = VideoSelector()._select_best_tool(
        {"preferred_provider": "auto"}, [first, second], {}
    )
    assert tool is not None
    assert tool.name == "wan_comfy_video", "higher-ranked same-provider tool must win"


def test_lower_ranked_same_provider_still_reachable_when_higher_unavailable(rankings):
    """If the top-ranked same-provider tool is unavailable, the other is selected.

    Pre-fix the unavailable one could shadow the available one in tool_by_provider
    depending on registration order.
    """
    first = _StubTool("wan_video", "wan", status=ToolStatus.UNAVAILABLE)
    second = _StubTool("wan_comfy_video", "wan")
    rankings.extend(
        [
            _ScoreStub("wan_video", "wan", 0.95),  # ranked higher but unavailable
            _ScoreStub("wan_comfy_video", "wan", 0.80),
        ]
    )

    tool, score = VideoSelector()._select_best_tool(
        {"preferred_provider": "auto"}, [first, second], {}
    )
    assert tool is not None
    assert tool.name == "wan_comfy_video"


# ---------------------------------------------------------------------------
# #5 — preferred_provider score-gap gate
# ---------------------------------------------------------------------------


def test_preferred_provider_honored_when_within_gap(rankings):
    """Preferred provider ranked #2 but within the gap → selected."""
    wan = _StubTool("wan_video", "wan")
    hunyuan = _StubTool("hunyuan_video", "hunyuan")
    rankings.extend(
        [
            _ScoreStub("wan_video", "wan", 0.90),
            _ScoreStub("hunyuan_video", "hunyuan", 0.80),  # 0.10 below top, within default 0.15 gap
        ]
    )

    tool, score = VideoSelector()._select_best_tool(
        {"preferred_provider": "hunyuan"}, [wan, hunyuan], {}
    )
    assert tool.name == "hunyuan_video"


def test_preferred_provider_ignored_when_drastically_worse(rankings):
    """Preferred provider far below top → top-ranked provider wins instead.

    Pre-fix the preferred provider was returned on the first ranking match
    regardless of the gap (no gate), silently dragging selection to a worse tool.
    """
    wan = _StubTool("wan_video", "wan")
    hunyuan = _StubTool("hunyuan_video", "hunyuan")
    rankings.extend(
        [
            _ScoreStub("wan_video", "wan", 0.95),
            _ScoreStub("hunyuan_video", "hunyuan", 0.50),  # 0.45 below top, outside 0.15 gap
        ]
    )

    tool, score = VideoSelector()._select_best_tool(
        {"preferred_provider": "hunyuan"}, [wan, hunyuan], {}
    )
    assert tool.name == "wan_video", "preference must yield to a drastically better top"


def test_preferred_provider_gap_is_configurable(rankings):
    """A wider gap lets an otherwise-too-low preferred provider win."""
    wan = _StubTool("wan_video", "wan")
    hunyuan = _StubTool("hunyuan_video", "hunyuan")
    rankings.extend(
        [
            _ScoreStub("wan_video", "wan", 0.95),
            _ScoreStub("hunyuan_video", "hunyuan", 0.70),  # 0.25 below top
        ]
    )

    # default gap (0.15) → wan wins
    tool_default, _ = VideoSelector()._select_best_tool(
        {"preferred_provider": "hunyuan"}, [wan, hunyuan], {}
    )
    assert tool_default.name == "wan_video"

    # widened gap (0.30) → hunyuan wins
    tool_wide, _ = VideoSelector()._select_best_tool(
        {"preferred_provider": "hunyuan", "preferred_provider_gap": 0.30}, [wan, hunyuan], {}
    )
    assert tool_wide.name == "hunyuan_video"


def test_preferred_provider_not_in_rankings_falls_through(rankings):
    """An unknown/preferred provider that doesn't rank yields the top provider."""
    wan = _StubTool("wan_video", "wan")
    rankings.append(_ScoreStub("wan_video", "wan", 0.90))

    tool, _ = VideoSelector()._select_best_tool({"preferred_provider": "nonexistent"}, [wan], {})
    assert tool.name == "wan_video"


# ---------------------------------------------------------------------------
# #7 — fallback_tools gate for motion-required briefs
# ---------------------------------------------------------------------------


def test_fallback_excludes_image_selector_for_image_to_video():
    sel = VideoSelector()
    fallback = sel.fallback_tools_for({"operation": "image_to_video"})
    assert "image_selector" not in fallback


def test_fallback_excludes_image_selector_for_reference_to_video():
    sel = VideoSelector()
    fallback = sel.fallback_tools_for({"operation": "reference_to_video"})
    assert "image_selector" not in fallback


def test_fallback_keeps_image_selector_for_text_to_video():
    """A still-image degraded fallback is acceptable for a non-motion brief."""
    sel = VideoSelector()
    fallback = sel.fallback_tools_for({"operation": "text_to_video"})
    assert "image_selector" in fallback


def test_static_fallback_tools_property_still_lists_image_selector():
    """The input-agnostic property preserves the old shape for external consumers."""
    assert "image_selector" in VideoSelector().fallback_tools


# ---------------------------------------------------------------------------
# #10 — estimate_cost / estimate_runtime delegate to the selected provider
# ---------------------------------------------------------------------------


def test_estimate_cost_uses_selected_provider(rankings):
    wan = _StubTool("wan_video", "wan", cost=0.42)
    hunyuan = _StubTool("hunyuan_video", "hunyuan", cost=0.99)
    rankings.append(_ScoreStub("wan_video", "wan", 0.90))
    rankings.append(_ScoreStub("hunyuan_video", "hunyuan", 0.50))

    sel = VideoSelector()
    sel._providers = lambda: [wan, hunyuan]  # type: ignore[assignment]
    assert sel.estimate_cost({"prompt": "x"}) == pytest.approx(0.42)


def test_estimate_runtime_uses_selected_provider(rankings):
    wan = _StubTool("wan_video", "wan", runtime=123.0)
    rankings.append(_ScoreStub("wan_video", "wan", 0.90))

    sel = VideoSelector()
    sel._providers = lambda: [wan]  # type: ignore[assignment]
    assert sel.estimate_runtime({"prompt": "x"}) == pytest.approx(123.0)


def test_estimate_cost_zero_when_no_providers():
    sel = VideoSelector()
    sel._providers = lambda: []  # type: ignore[assignment]
    assert sel.estimate_cost({"prompt": "x"}) == 0.0


def test_local_reference_routes_without_any_upload(rankings, monkeypatch, tmp_path):
    """A local first frame stays a local path, even for a tool that also takes URLs."""
    local = _StubTool("wan_video", "wan")
    local.input_schema = {
        "properties": {
            "prompt": {},
            "image_url": {},
            "reference_image_path": {},
            "reference_image_url": {},
        }
    }
    rankings.append(_ScoreStub("wan_video", "wan", 0.99))
    image_path = tmp_path / "anchor.png"
    image_path.write_bytes(b"not-read-by-selector")

    selector = VideoSelector()
    selector._providers = lambda: [local]  # type: ignore[assignment]
    result = selector.execute(
        {
            "prompt": "motion",
            "operation": "image_to_video",
            "preferred_provider": "wan",
            "allowed_providers": ["wan"],
            "reference_image_path": str(image_path),
        }
    )

    assert result.success is True
    assert local.last_execute_inputs is not None
    assert local.last_execute_inputs["reference_image_path"] == str(image_path)
    assert "image_url" not in local.last_execute_inputs
    assert result.data["selected_tool"] == "wan_video"
    assert result.data["selected_provider"] == "wan"


# ---------------------------------------------------------------------------
# A first frame without an operation means image_to_video (otherwise an
# image-only provider is filtered out: "No video generation provider available")
# ---------------------------------------------------------------------------


def _i2v_only(name: str = "i2v_only_video") -> _StubTool:
    tool = _StubTool(name, "i2v_only", supports_image_to_video=True)
    tool.supports["text_to_video"] = False
    tool.input_schema = {"properties": {"prompt": {}, "reference_image_path": {}}}
    return tool


@pytest.mark.parametrize("key", ["reference_image_path", "reference_image_url", "image_url"])
def test_single_image_without_operation_routes_as_image_to_video(rankings, key, monkeypatch):
    local = _i2v_only()
    rankings.append(_ScoreStub(local.name, local.provider, 0.9))
    selector = VideoSelector()
    selector._providers = lambda: [local]  # type: ignore[assignment]

    result = selector.execute({"prompt": "she turns", key: "frame.png"})

    assert result.success, result.error
    assert local.last_execute_inputs["operation"] == "image_to_video"
    assert "image_selector" not in selector.fallback_tools_for({"prompt": "x", key: "frame.png"})


def test_explicit_operation_is_never_overridden(rankings):
    local = _i2v_only()
    local.supports["reference_to_video"] = True
    rankings.append(_ScoreStub(local.name, local.provider, 0.9))
    selector = VideoSelector()
    selector._providers = lambda: [local]  # type: ignore[assignment]

    result = selector.execute(
        {"prompt": "x", "operation": "reference_to_video", "reference_image_path": "a.png"}
    )

    assert result.success, result.error
    assert local.last_execute_inputs["operation"] == "reference_to_video"


def test_no_image_keeps_text_to_video():
    assert "image_selector" in VideoSelector().fallback_tools_for({"prompt": "x"})


# ---------------------------------------------------------------------------
# Local-only selection: nothing local fits -> structured host_mcp route
# ---------------------------------------------------------------------------


def test_host_mcp_route_when_no_local_tool_fits(rankings):
    """No ready local tool: a structured route to a host MCP server, not a remote call."""
    offline = _StubTool("wan_video", "wan", status=ToolStatus.UNAVAILABLE)
    rankings.append(_ScoreStub("wan_video", "wan", 0.9))
    selector = VideoSelector()
    selector._providers = lambda: [offline]  # type: ignore[assignment]

    result = selector.execute({"prompt": "a lighthouse at dusk"})

    assert result.success is False
    assert offline.last_execute_inputs is None
    assert result.data["route"] == "host_mcp"
    assert result.data["capability"] == "video_generation"
    assert result.data["reason"]
    assert result.data["operation"] == "text_to_video"
    assert "server" not in result.data, "the selector must not invent an MCP server name"
    assert "api key" not in (result.error or "").lower()


def test_host_mcp_route_for_image_to_video_names_the_specific_category(rankings):
    t2v_only = _StubTool("cogvideo_video", "cogvideo", supports_image_to_video=False)
    rankings.append(_ScoreStub("cogvideo_video", "cogvideo", 0.9))
    selector = VideoSelector()
    selector._providers = lambda: [t2v_only]  # type: ignore[assignment]

    result = selector.execute(
        {"prompt": "she turns", "operation": "image_to_video", "reference_image_path": "a.png"}
    )

    assert result.success is False
    assert t2v_only.last_execute_inputs is None
    assert result.data["route"] == "host_mcp"
    assert result.data["capability"] == "video_generation"
    assert result.data["inventory_categories"][0] == "image_to_video"


def test_unknown_exact_model_routes_to_host_mcp_instead_of_a_local_tool(rankings):
    local = _StubTool("wan_video", "wan")
    rankings.append(_ScoreStub("wan_video", "wan", 0.9))
    selector = VideoSelector()
    selector._providers = lambda: [local]  # type: ignore[assignment]

    result = selector.execute({"prompt": "x", "model": "some-hosted-model-v9"})

    assert result.success is False
    assert local.last_execute_inputs is None
    assert result.data["route"] == "host_mcp"


def test_exact_model_pins_the_declaring_candidate():
    declares = _StubTool("comfyui_video", "comfyui")
    declares.input_schema["properties"]["model"] = {"enum": ["wan2.2-t2v"]}
    other = _StubTool("cogvideo_video", "cogvideo")
    other.input_schema["properties"]["model"] = {"enum": ["vendor/other"]}

    filtered = VideoSelector()._filter_candidates(
        {"model": "wan2.2-t2v", "operation": "text_to_video"}, [other, declares]
    )
    assert filtered == [declares]


def test_registry_candidates_are_local_generators_only():
    """Stock search tools and selectors are never ranked as video generators."""
    providers = VideoSelector()._providers()
    names = {t.name for t in providers}
    assert names, "expected the local video tools to be discovered"
    assert not names & {"pexels_video", "pixabay_video", "video_selector"}
    for tool in providers:
        assert tool.runtime in (ToolRuntime.LOCAL, ToolRuntime.LOCAL_GPU), tool.name
        assert not tool.resource_profile.network_required, tool.name
    # Stock search stays available as a degraded fallback, after the generators.
    fallback = VideoSelector().fallback_tools_for({"prompt": "x"})
    assert fallback.index("pexels_video") > max(fallback.index(n) for n in names)


# ---------------------------------------------------------------------------
# STORYTOLD_LOCAL_MODEL selects the model VARIANT of the tool that declares it
# ---------------------------------------------------------------------------


def test_configured_local_model_variant_is_passed_to_its_tool(rankings, monkeypatch):
    monkeypatch.setenv("STORYTOLD_LOCAL_MODEL", "wan2.1-1.3b")
    wan = _StubTool("wan_video", "wan", model_variants=("wan2.2-ti2v-5b", "wan2.1-1.3b"))
    hunyuan = _StubTool("hunyuan_video", "hunyuan", model_variants=("hunyuan-1.5",))
    rankings.extend(
        [
            _ScoreStub("hunyuan_video", "hunyuan", 0.90),
            _ScoreStub("wan_video", "wan", 0.85),  # within the default gap of the top
        ]
    )
    selector = VideoSelector()
    selector._providers = lambda: [hunyuan, wan]  # type: ignore[assignment]

    result = selector.execute({"prompt": "a red kite"})

    assert result.success, result.error
    assert result.data["selected_tool"] == "wan_video"
    assert wan.last_execute_inputs["model_variant"] == "wan2.1-1.3b"
    assert result.data["model_variant_source"] == "STORYTOLD_LOCAL_MODEL"
    assert hunyuan.last_execute_inputs is None


def test_configured_variant_is_never_sent_to_a_tool_that_does_not_declare_it(rankings, monkeypatch):
    monkeypatch.setenv("STORYTOLD_LOCAL_MODEL", "hunyuan-1.5")
    wan = _StubTool("wan_video", "wan", model_variants=("wan2.2-ti2v-5b",))
    hunyuan = _StubTool(
        "hunyuan_video",
        "hunyuan",
        model_variants=("hunyuan-1.5",),
        status=ToolStatus.UNAVAILABLE,
    )
    rankings.extend(
        [
            _ScoreStub("hunyuan_video", "hunyuan", 0.95),
            _ScoreStub("wan_video", "wan", 0.80),
        ]
    )
    selector = VideoSelector()
    selector._providers = lambda: [hunyuan, wan]  # type: ignore[assignment]

    result = selector.execute({"prompt": "a red kite"})

    assert result.success, result.error
    assert result.data["selected_tool"] == "wan_video"
    assert "model_variant" not in wan.last_execute_inputs
    assert "model_variant_source" not in result.data


def test_caller_model_variant_wins_over_configured_variant(rankings, monkeypatch):
    monkeypatch.setenv("STORYTOLD_LOCAL_MODEL", "wan2.1-1.3b")
    wan = _StubTool("wan_video", "wan", model_variants=("wan2.2-ti2v-5b", "wan2.1-1.3b"))
    rankings.append(_ScoreStub("wan_video", "wan", 0.9))
    selector = VideoSelector()
    selector._providers = lambda: [wan]  # type: ignore[assignment]

    result = selector.execute({"prompt": "x", "model_variant": "wan2.2-ti2v-5b"})

    assert result.success, result.error
    assert wan.last_execute_inputs["model_variant"] == "wan2.2-ti2v-5b"


def test_explicit_model_variant_only_keeps_the_declaring_tool():
    wan = _StubTool("wan_video", "wan", model_variants=("wan2.2-ti2v-5b",))
    ltx = _StubTool("ltx_video_local", "ltx", model_variants=("ltx2-local",))
    comfy = _StubTool("comfyui_video", "comfyui")

    filtered = VideoSelector()._filter_candidates(
        {"model_variant": "ltx2-local", "operation": "text_to_video"}, [wan, ltx, comfy]
    )
    assert filtered == [ltx]


class _RemoteLtxStub(_StubTool):
    """A remote API tool sharing the 'ltx' provider string (what ltx2-local used to hit)."""

    runtime = ToolRuntime.API
    resource_profile = ResourceProfile(network_required=True)

    def __init__(self) -> None:
        super().__init__("ltx_remote_api_video", "ltx")


def test_ltx2_local_never_routes_to_a_remote_tool(monkeypatch):
    """STORYTOLD_LOCAL_MODEL=ltx2-local mapped to provider 'ltx', which a remote
    API tool shared. Even with such a tool registered and ranked first, the
    variant reaches only ltx_video_local, with model_variant passed through."""
    from storytold_video.tools.tool_registry import registry

    registry.ensure_discovered()
    remote = _RemoteLtxStub()
    monkeypatch.setitem(registry._tools, remote.name, remote)
    monkeypatch.setenv("STORYTOLD_LOCAL_MODEL", "ltx2-local")

    selector = VideoSelector()
    local_names = {t.name for t in selector._providers()}
    assert remote.name not in local_names
    assert "ltx_video_local" in local_names

    calls: list[tuple[str, dict[str, Any]]] = []
    for tool in [remote, *selector._providers()]:
        monkeypatch.setattr(tool, "get_status", lambda: ToolStatus.AVAILABLE)
        monkeypatch.setattr(tool, "is_operation_available", lambda op: True, raising=False)
        monkeypatch.setattr(
            tool,
            "execute",
            lambda inputs, name=tool.name: (
                calls.append((name, dict(inputs))) or ToolResult(success=True, data={})
            ),
        )

    def remote_first(candidates, task_context):  # noqa: ANN001
        order = [remote.name, "wan_video", "ltx_video_local"]
        names = [c.name for c in candidates]
        ranked = [n for n in order if n in names] + [n for n in names if n not in order]
        return [
            _ScoreStub(n, "ltx" if "ltx" in n else "x", 0.9 - i * 0.01)
            for i, n in enumerate(ranked)
        ]

    monkeypatch.setattr("storytold_video.planning.scoring.rank_providers", remote_first)
    result = selector.execute({"prompt": "a quick draft clip"})

    assert result.success, result.error
    assert [name for name, _ in calls] == ["ltx_video_local"]
    assert calls[0][1]["model_variant"] == "ltx2-local"
    assert result.data["selected_tool"] == "ltx_video_local"

    # With the local LTX tool unavailable, the answer is another LOCAL tool or a
    # host_mcp route -- never the remote tool.
    calls.clear()
    ltx_local = next(t for t in selector._providers() if t.name == "ltx_video_local")
    monkeypatch.setattr(ltx_local, "get_status", lambda: ToolStatus.UNAVAILABLE)
    result = selector.execute({"prompt": "a quick draft clip"})
    assert remote.name not in [name for name, _ in calls]
    assert all("model_variant" not in inputs for _, inputs in calls)


def test_configured_variant_that_cannot_do_the_operation_is_not_forwarded(rankings, monkeypatch):
    """wan2.1-1.3b is text-to-video only: an image_to_video call uses the tool's default variant."""
    monkeypatch.setenv("STORYTOLD_LOCAL_MODEL", "wan2.1-1.3b")
    wan = _StubTool("wan_video", "wan", model_variants=("wan2.2-ti2v-5b", "wan2.1-1.3b"))
    rankings.append(_ScoreStub("wan_video", "wan", 0.9))
    selector = VideoSelector()
    selector._providers = lambda: [wan]  # type: ignore[assignment]

    result = selector.execute(
        {"prompt": "x", "operation": "image_to_video", "reference_image_path": "/tmp/a.png"}
    )

    assert result.success, result.error
    assert "model_variant" not in wan.last_execute_inputs
    t2v = selector.execute({"prompt": "x"})
    assert t2v.success and wan.last_execute_inputs["model_variant"] == "wan2.1-1.3b"
