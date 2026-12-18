"""Local routing and capability coverage count only what really generates on this machine.

ComfyUI tools are local_gpu, but their client sends workflows and reference images to
whatever COMFYUI_SERVER_URL / COMFYUI_{CAP}_SERVER_URL names, so with a remote host
they are not local (fully_offline, local_only, no_external_asset_transfer).
Capability coverage counted stock search tools (Pexels, Pixabay) as video/image
generation providers, so uncovered_capabilities() said nothing was missing while the
selector, which never ranks stock as a generator, routed the call to host_mcp.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from storytold_video.tools.audio.comfyui_music import ComfyUIMusic
from storytold_video.tools.base_tool import ToolStatus
from storytold_video.tools.graphics.comfyui_image import ComfyUIImage
from storytold_video.tools.provider_routing import is_local_generator, is_loopback_url
from storytold_video.tools.tool_registry import ToolRegistry
from storytold_video.tools.video.comfyui_video import ComfyUIVideo


@pytest.fixture(autouse=True)
def _no_comfyui_env(monkeypatch):
    for var in (
        "COMFYUI_SERVER_URL",
        "COMFYUI_IMAGE_SERVER_URL",
        "COMFYUI_VIDEO_SERVER_URL",
        "COMFYUI_MUSIC_SERVER_URL",
    ):
        monkeypatch.delenv(var, raising=False)


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8188",
        "http://127.0.0.1:8188",
        "http://127.8.9.10:8188/",
        "http://[::1]:8188",
        "localhost:8188",
    ],
)
def test_loopback_urls_are_local(url):
    assert is_loopback_url(url) is True


@pytest.mark.parametrize(
    "url",
    [
        "http://192.168.1.50:8188",
        "https://comfy.example.com",
        "http://localhost.example.com:8188",
        "http://10.0.0.5",
        "",
    ],
)
def test_other_hosts_are_not_local(url):
    assert is_loopback_url(url) is False


def test_comfyui_on_this_machine_is_a_local_generator():
    assert is_local_generator(ComfyUIImage()) is True


@pytest.mark.parametrize(
    ("cls", "capability_var"),
    [
        (ComfyUIImage, "COMFYUI_IMAGE_SERVER_URL"),
        (ComfyUIVideo, "COMFYUI_VIDEO_SERVER_URL"),
        (ComfyUIMusic, "COMFYUI_MUSIC_SERVER_URL"),
    ],
)
def test_comfyui_on_a_remote_host_is_not_local(monkeypatch, cls, capability_var):
    monkeypatch.setenv("COMFYUI_SERVER_URL", "http://192.168.1.50:8188")
    assert is_local_generator(cls()) is False

    monkeypatch.setenv("COMFYUI_SERVER_URL", "http://localhost:8188")
    monkeypatch.setenv(capability_var, "https://gpu.example.com")
    assert is_local_generator(cls()) is False


@dataclass
class FakeTool:
    name: str
    capability: str
    status: ToolStatus
    provider: str = "fake"
    capabilities: list[str] = field(default_factory=list)

    def get_status(self) -> ToolStatus:
        return self.status


def _registry(*tools: FakeTool) -> ToolRegistry:
    registry = ToolRegistry()
    registry._discovered_packages.add("storytold_video.tools")
    for tool in tools:
        registry.register(tool)  # type: ignore[arg-type]
    return registry


def test_stock_search_does_not_cover_video_generation():
    registry = _registry(
        FakeTool("video_selector", "video_generation", ToolStatus.AVAILABLE, "selector"),
        FakeTool(
            "pexels_video", "video_generation", ToolStatus.AVAILABLE, "pexels", ["stock_video"]
        ),
        FakeTool(
            "pixabay_image", "image_generation", ToolStatus.AVAILABLE, "pixabay", ["stock_image"]
        ),
        FakeTool("image_selector", "image_generation", ToolStatus.AVAILABLE, "selector"),
        FakeTool("image_a", "image_generation", ToolStatus.AVAILABLE),
    )

    assert registry.capability_coverage(["video_selector", "image_selector"]) == {
        "image_generation": {"available": 1, "total": 1},
        "video_generation": {"available": 0, "total": 0},
    }
    assert registry.uncovered_capabilities(["video_selector", "image_selector"]) == [
        "video_generation"
    ]
