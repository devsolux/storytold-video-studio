"""Selectors choose only among LOCAL tools and hand everything else to the host.

Remote generation happens through MCP servers the AI host has connected, discovered
from the host-reported capability inventory. So when no local tool fits, a
selector returns a structured ``host_mcp`` route instead of calling an API —
it never invents a server name and never asks for an API key.

Video-specific routing (including STORYTOLD_LOCAL_MODEL) lives in
test_video_selector_routing.py.
"""

from __future__ import annotations

from typing import Any

import pytest

from storytold_video.native.inventory import CATEGORIES
from storytold_video.tools.audio.tts_selector import TTSSelector
from storytold_video.tools.base_tool import ResourceProfile, ToolResult, ToolRuntime, ToolStatus
from storytold_video.tools.graphics.image_selector import ImageSelector
from storytold_video.tools.provider_routing import (
    host_mcp_result,
    host_mcp_route,
    is_local_generator,
    is_stock_source,
)
from storytold_video.tools.tool_registry import registry


class _Stub:
    def __init__(
        self,
        name: str,
        capability: str,
        *,
        provider: str | None = None,
        status: ToolStatus = ToolStatus.AVAILABLE,
        runtime: ToolRuntime = ToolRuntime.LOCAL_GPU,
        network: bool = False,
        props: tuple[str, ...] = ("prompt", "text"),
    ) -> None:
        self.name = name
        self.capability = capability
        self.provider = provider or name
        self.runtime = runtime
        self.resource_profile = ResourceProfile(network_required=network)
        self.capabilities: list[str] = []
        self.supports: dict[str, Any] = {}
        self.best_for = [name]
        self.input_schema = {"properties": {k: {} for k in props}}
        self._status = status
        self.calls: list[dict[str, Any]] = []

    def get_status(self) -> ToolStatus:
        return self._status

    def get_info(self) -> dict[str, Any]:
        return {"name": self.name, "provider": self.provider, "agent_skills": []}

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        return 0.0

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        self.calls.append(dict(inputs))
        return ToolResult(success=True, data={})


def _assert_host_route(result: ToolResult, capability: str) -> None:
    assert result.success is False, "nothing was generated, so the call is not a success"
    assert result.data["route"] == "host_mcp"
    assert result.data["capability"] == capability
    assert capability in CATEGORIES, "capability must be a capability-inventory category"
    assert isinstance(result.data["reason"], str) and result.data["reason"]
    assert "server" not in result.data, "the selector must not invent an MCP server name"
    text = f"{result.data['reason']} {result.error}".lower()
    assert "api key" not in text and "api_key" not in text


# --- helpers -----------------------------------------------------------------


def test_host_mcp_route_shape_and_category_check():
    route = host_mcp_route("tts", "nothing local", operation="text_to_speech", extra=None)
    assert route == {
        "route": "host_mcp",
        "capability": "tts",
        "reason": "nothing local",
        "operation": "text_to_speech",
    }
    with pytest.raises(ValueError):
        host_mcp_route("not_a_category", "x")
    result = host_mcp_result("image_generation", "No local tool.")
    assert result.success is False and result.data["route"] == "host_mcp"
    assert "capability inventory" in result.error


def test_local_generator_and_stock_classification():
    assert is_local_generator(_Stub("local", "image_generation"))
    assert is_local_generator(_Stub("cpu", "tts", runtime=ToolRuntime.LOCAL))
    assert not is_local_generator(_Stub("remote", "image_generation", runtime=ToolRuntime.API))
    assert not is_local_generator(_Stub("hybrid", "image_generation", runtime=ToolRuntime.HYBRID))
    assert not is_local_generator(_Stub("needs_net", "image_generation", network=True))
    assert not is_local_generator(_Stub("sel", "image_generation", provider="selector"))
    stock = _Stub("stock", "image_generation", runtime=ToolRuntime.API, network=True)
    stock.capabilities = ["search_image", "stock_image"]
    assert is_stock_source(stock) and not is_local_generator(stock)


# --- image_selector ----------------------------------------------------------


def test_image_selector_routes_to_host_mcp_when_nothing_local_fits(monkeypatch):
    offline = _Stub("local_diffusion", "image_generation", status=ToolStatus.UNAVAILABLE)
    selector = ImageSelector()
    monkeypatch.setattr(selector, "_providers", lambda: [offline])

    result = selector.execute({"prompt": "a red kite over dunes"})

    _assert_host_route(result, "image_generation")
    assert result.data["operation"] == "generate"
    assert offline.calls == []


def test_image_edit_with_no_local_editor_names_the_edit_category(monkeypatch):
    text_only = _Stub("local_diffusion", "image_generation", props=("prompt",))
    selector = ImageSelector()
    monkeypatch.setattr(selector, "_providers", lambda: [text_only])
    monkeypatch.setattr(
        "storytold_video.planning.scoring.rank_providers",
        lambda candidates, ctx: [],
    )

    result = selector.execute({"prompt": "make it blue", "image_path": "ref.png"})

    _assert_host_route(result, "image_generation")
    assert result.data["inventory_categories"][0] == "image_edit"
    assert text_only.calls == []


def test_image_selector_ranks_only_local_generators():
    registry.ensure_discovered()
    names = {t.name for t in ImageSelector()._providers()}
    assert names >= {"local_diffusion", "comfyui_image", "qwen_image_21"}
    assert not names & {"pexels_image", "pixabay_image", "image_selector"}
    # Stock search stays a degraded fallback, listed after the generators.
    fallback = ImageSelector().fallback_tools
    assert fallback.index("pexels_image") > max(fallback.index(n) for n in names)


# --- tts_selector ------------------------------------------------------------


def test_tts_selector_routes_to_host_mcp_when_nothing_local_fits(monkeypatch):
    offline = _Stub("piper_tts", "tts", runtime=ToolRuntime.LOCAL, status=ToolStatus.UNAVAILABLE)
    selector = TTSSelector()
    monkeypatch.setattr(selector, "_providers", lambda: [offline])

    result = selector.execute({"text": "Hello there."})

    _assert_host_route(result, "tts")
    assert offline.calls == []


def test_tts_rank_reports_host_route_when_no_local_voice_is_ready(monkeypatch):
    offline = _Stub("piper_tts", "tts", runtime=ToolRuntime.LOCAL, status=ToolStatus.UNAVAILABLE)
    selector = TTSSelector()
    monkeypatch.setattr(selector, "_providers", lambda: [offline])

    result = selector.execute({"text": "Hello.", "operation": "rank"})

    assert result.success is True
    assert result.data["host_mcp"]["route"] == "host_mcp"
    assert result.data["host_mcp"]["capability"] == "tts"


def test_tts_selector_uses_a_ready_local_voice(monkeypatch):
    piper = _Stub("piper_tts", "tts", runtime=ToolRuntime.LOCAL)
    selector = TTSSelector()
    monkeypatch.setattr(selector, "_providers", lambda: [piper])

    result = selector.execute({"text": "Hello."})

    assert result.success, result.error
    assert result.data["selected_tool"] == "piper_tts"
    assert "route" not in result.data
    assert piper.calls and piper.calls[0]["text"] == "Hello."


def test_tts_selector_ranks_only_local_tools():
    registry.ensure_discovered()
    providers = TTSSelector()._providers()
    assert {t.name for t in providers} == {"piper_tts"}
    assert all(is_local_generator(t) for t in providers)
