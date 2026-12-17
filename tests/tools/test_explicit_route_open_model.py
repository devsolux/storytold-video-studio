"""An explicit model must not eliminate a tool whose model field is open-ended.

``filter_explicit_route`` decides model support from declared vocabularies
(schema ``enum``, ``_MODELS``, ``_MODEL_ALIASES``, ``model_catalog``). Tools such
as ``piper_tts`` and ``local_diffusion`` take a free-form model string, so they
declare no vocabulary — and were dropped for *every* model, including their own
schema default — even when the caller named the tool or its provider.
``tts_selector(preferred_provider=..., model=...)`` then answered "No TTS
provider available." although it worked before the routing filter was added.

An open field cannot vouch for a model, so it is honored only when the caller
targeted that tool and no other candidate declares the model; in auto mode an
unknown model must still fail cleanly rather than land on whichever free-form
tool ranks first.

The registry is iterated so a tool added later is covered automatically, and
each tool's own schema default is the independent witness of a model it accepts.
"""

from unittest import mock

import pytest

from storytold_video.tools.base_tool import ResourceProfile, ToolResult, ToolRuntime, ToolStatus
from storytold_video.tools.provider_routing import filter_explicit_route
from storytold_video.tools.tool_registry import registry

MODEL_FIELDS = ("model", "model_id", "model_name")
ROUTED_CAPABILITIES = ("tts", "image_generation", "video_generation")


def _default_model_cases():
    registry.discover()
    cases = []
    for name, tool in sorted(registry._tools.items()):
        if tool.capability not in ROUTED_CAPABILITIES or name.endswith("selector"):
            continue
        props = tool.input_schema.get("properties", {})
        for field in MODEL_FIELDS:
            default = props.get(field, {}).get("default")
            if isinstance(default, str) and default:
                cases.append((name, field, default))
    return cases


CASES = _default_model_cases()


def test_default_model_cases_found():
    # The open-ended fields this test exists for must be among them, plus a
    # local tool that declares its vocabulary.
    assert {"piper_tts", "local_diffusion", "qwen_image_21"} <= {c[0] for c in CASES}


@pytest.mark.parametrize(("name", "field", "default"), CASES)
def test_targeted_tool_survives_its_own_default_model(name, field, default):
    tool = registry._tools[name]
    assert filter_explicit_route({field: default, "preferred_tool": name}, [tool]) == [tool]


def test_open_field_tool_needs_targeting():
    registry.discover()
    piper = registry._tools["piper_tts"]
    assert filter_explicit_route({"model": "tts-1-hd"}, [piper]) == []


def test_tool_without_model_field_is_still_excluded():
    registry.discover()
    wan = registry._tools["wan_video"]
    assert not any(f in wan.input_schema.get("properties", {}) for f in MODEL_FIELDS)
    assert filter_explicit_route({"model": "tts-1-hd"}, [wan]) == []


def test_declared_vocabulary_still_rejects_unknown_model():
    registry.discover()
    qwen = registry._tools["qwen_image_21"]
    assert qwen.input_schema["properties"]["model"].get("enum")
    assert filter_explicit_route({"model": "not-a-model"}, [qwen]) == []


def test_tts_selector_forwards_explicit_model_to_open_field_tool(monkeypatch):
    registry.discover()
    selector = registry._tools["tts_selector"]
    piper = registry._tools["piper_tts"]
    calls = []

    def fake_execute(inputs):
        calls.append(inputs)
        return ToolResult(success=True, data={})

    with (
        mock.patch.object(piper, "execute", fake_execute),
        mock.patch.object(piper, "get_status", lambda: ToolStatus.AVAILABLE),
        mock.patch.object(piper, "vouches_for_model", lambda model: False),
    ):
        result = selector.execute(
            {"text": "hi", "preferred_provider": "piper", "model": "de_DE-thorsten-high"}
        )

    assert result.success, result.error
    assert result.data["selected_tool"] == "piper_tts"
    assert calls[0]["model"] == "de_DE-thorsten-high"


def test_tts_selector_auto_mode_does_not_misroute_unknown_model(monkeypatch):
    registry.discover()
    selector = registry._tools["tts_selector"]
    calls = []
    for tool in selector._providers():
        monkeypatch.setattr(tool, "get_status", lambda: ToolStatus.AVAILABLE)
        monkeypatch.setattr(
            tool,
            "execute",
            lambda inputs, name=tool.name: calls.append(name) or ToolResult(success=True, data={}),
        )

    result = selector.execute({"text": "hi", "model": "tts-1-hd"})

    assert calls == []
    assert not result.success
    assert result.data["route"] == "host_mcp"


class _DeclaredVoiceTool:
    """A second local TTS tool that DECLARES its model vocabulary."""

    name = "declared_voice_tts"
    provider = "declared_voice"
    capability = "tts"
    runtime = ToolRuntime.LOCAL
    resource_profile = ResourceProfile(network_required=False)
    best_for = ["declared voices"]
    supports: dict = {}
    input_schema = {"properties": {"text": {}, "model": {"enum": ["voice-declared-v2"]}}}

    def get_status(self):
        return ToolStatus.AVAILABLE

    def get_info(self):
        return {"name": self.name, "provider": self.provider, "agent_skills": []}

    def estimate_cost(self, inputs):
        return 0.0

    def execute(self, inputs):
        return ToolResult(success=True, data={})


def test_declared_model_beats_preferred_open_field_provider(monkeypatch):
    """preferred_provider is soft: a tool that declares the model must win."""
    registry.discover()
    selector = registry._tools["tts_selector"]
    piper = registry._tools["piper_tts"]
    declared = _DeclaredVoiceTool()
    monkeypatch.setattr(selector, "_providers", lambda: [piper, declared])
    calls = []
    for tool in (piper, declared):
        monkeypatch.setattr(tool, "get_status", lambda: ToolStatus.AVAILABLE)
        monkeypatch.setattr(
            tool,
            "execute",
            lambda inputs, name=tool.name: calls.append(name) or ToolResult(success=True, data={}),
        )

    result = selector.execute(
        {
            "text": "hi",
            "preferred_provider": "piper",
            "model": "voice-declared-v2",
        }
    )

    assert result.success, result.error
    assert calls and calls[0] != "piper_tts"
    assert calls[0] == "declared_voice_tts"
