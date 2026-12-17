"""Remote generation is reached only through host MCP servers, never Python provider wrappers."""

from __future__ import annotations

from storytold_video.tools.tool_registry import ToolRegistry
from storytold_video.tools.video.comfyui_video import ComfyUIVideo


def test_unknown_comfyui_families_are_refused_not_substituted():
    tool = ComfyUIVideo()
    tool._client.is_available = lambda: True
    tool._client.generate = lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not run"))
    for family in ("hosted_video_api", "wan9", ""):
        result = tool.execute({"prompt": "a lighthouse", "model_family": family})
        assert not result.success and "Unknown model_family" in result.error
        assert result.data["supported"] == ["wan2.2", "minimax_h3_local", "ltx_2.5_local"]


def test_no_remote_generation_tools_are_registered():
    registry = ToolRegistry()
    registry.discover()
    generation = {
        "video_generation",
        "image_generation",
        "tts",
        "music_generation",
        "sound_effects",
        "avatar",
        "voice_conversion",
        "3d_asset_generation",
        "realtime_audio",
    }
    remote = [
        t.name
        for t in registry._tools.values()
        if t.capability in generation
        and t.runtime.value == "api"
        and t.provider not in ("selector",)
        and t.provider not in ("pexels", "pixabay", "freesound", "pixabay_music")
    ]
    assert remote == []
    assert {"video_compose", "native_app_status"} <= set(registry._tools)
