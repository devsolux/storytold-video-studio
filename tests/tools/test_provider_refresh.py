"""Offline contracts for local inference and pricing.

Remote generation goes through host-connected MCP servers.
"""

from storytold_video.tools.base_tool import ToolStatus


def test_local_qwen_missing_weights_is_unavailable(monkeypatch):
    from storytold_video.tools.graphics.qwen_image_21 import QwenImage21

    monkeypatch.delenv("QWEN_IMAGE_21_PATH", raising=False)
    assert QwenImage21().get_status() == ToolStatus.UNAVAILABLE


def test_ltx_local_does_not_fall_back_to_wan():
    from storytold_video.tools.video.comfyui_video import ComfyUIVideo

    result = ComfyUIVideo().execute({"prompt": "Clouds", "model_family": "ltx_2.5_local"})
    assert not result.success and result.data["setup_required"]


def test_unknown_price_preflight_is_not_free(monkeypatch):
    """A tool whose price needs a quote reports an unknown cost, never $0."""
    from storytold_video.tools.analysis.mistral_stt import MistralSTT

    monkeypatch.setenv("MISTRAL_API_KEY", "test")
    result = MistralSTT().dry_run({"audio_path": "speech.wav"})
    assert result["estimated_cost_usd"] is None
    assert result["cost_status"] == "quote_required"
