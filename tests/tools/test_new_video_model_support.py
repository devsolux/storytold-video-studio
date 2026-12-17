"""Contracts for the ComfyUI video model families: local weights only."""

from __future__ import annotations


def test_comfyui_video_families_are_local_and_h3_reports_its_stack():
    from storytold_video.tools.video.comfyui_video import ComfyUIVideo

    tool = ComfyUIVideo()
    assert tool.input_schema["properties"]["model_family"]["enum"] == [
        "wan2.2",
        "minimax_h3_local",
        "ltx_2.5_local",
    ]
    assert all(
        not mode["hosted"] and not mode["network_required"]
        for mode in tool.get_info()["execution_modes"].values()
    )
    assert tool.estimate_cost({"prompt": "x", "model_family": "wan2.2"}) == 0.0

    local = tool.execute({"prompt": "x", "model_family": "minimax_h3_local"})
    assert not local.success
    assert local.data["model"] == "MiniMax-H3"
    assert len(local.data["model_stack"]) == 4
