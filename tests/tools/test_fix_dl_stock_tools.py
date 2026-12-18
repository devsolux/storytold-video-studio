"""Pixabay / Pexels stock tools: key hygiene, cache keys and rendition picking.

``requests.get`` is replaced in every test; nothing reaches the network.
"""

from __future__ import annotations

import pytest
import requests

from storytold_video.tools.graphics.pexels_image import PexelsImage
from storytold_video.tools.graphics.pixabay_image import PixabayImage
from storytold_video.tools.video.pexels_video import PexelsVideo
from storytold_video.tools.video.pixabay_video import PixabayVideo


class _Response:
    def __init__(self, payload=None, content=b""):
        self._payload = payload or {}
        self.content = content

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


# ---------------------------------------------------------------------
# The Pixabay key is a query parameter; error text must not carry it
# ---------------------------------------------------------------------

_PLANTED = "planted-pixabay-4242"


def _leaky_get(url, params=None, **kwargs):
    raise requests.ConnectionError(
        f"Max retries exceeded with url: {url}?key={(params or {}).get('key')}&q=sky"
    )


@pytest.mark.parametrize("tool_cls", [PixabayVideo, PixabayImage])
def test_pixabay_tool_errors_do_not_leak_the_key(monkeypatch, tool_cls):
    monkeypatch.setenv("PIXABAY_API_KEY", _PLANTED)
    monkeypatch.setattr(requests, "get", _leaky_get)

    result = tool_cls().execute({"query": "sky"})

    assert result.success is False
    assert _PLANTED not in result.error
    assert "[redacted]" in result.error


# ---------------------------------------------------------------------
# Every input that changes the downloaded bytes is part of the cache key
# ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("tool_cls", "field", "a", "b"),
    [
        (PixabayVideo, "safesearch", True, False),
        (PixabayVideo, "editors_choice", False, True),
        (PixabayVideo, "min_duration", 5, 30),
        (PixabayVideo, "max_duration", 10, 60),
        (PixabayVideo, "preferred_quality", "large", "tiny"),
        (PixabayVideo, "per_page", 5, 50),
        (PexelsVideo, "min_duration", 5, 30),
        (PexelsVideo, "max_duration", 10, 60),
        (PexelsVideo, "preferred_quality", "hd", "sd"),
        (PexelsVideo, "per_page", 5, 50),
        (PixabayImage, "safesearch", True, False),
        (PixabayImage, "colors", "red", "blue"),
        (PixabayImage, "editors_choice", False, True),
        (PexelsImage, "download_size", "large2x", "original"),
    ],
)
def test_result_changing_inputs_move_the_cache_key(tool_cls, field, a, b):
    tool = tool_cls()
    base = {"query": "sky", "output_path": "out/clip.mp4"}

    assert tool.cache_key({**base, field: a}) != tool.cache_key({**base, field: b})


# ---------------------------------------------------------------------
# Pixabay: an empty `large` url falls back to the next rendition
# ---------------------------------------------------------------------


def test_pixabay_video_skips_a_rendition_with_an_empty_url(monkeypatch, tmp_path):
    monkeypatch.setenv("PIXABAY_API_KEY", "k")
    fetched: list[str] = []

    def fake_get(url, params=None, timeout=None, **kwargs):
        if params is not None:  # the search call
            return _Response(
                {
                    "total": 1,
                    "hits": [
                        {
                            "id": 7,
                            "duration": 12,
                            "videos": {
                                "large": {"url": "", "width": 0, "height": 0},
                                "medium": {
                                    "url": "https://cdn.pixabay.test/7-medium.mp4",
                                    "width": 1280,
                                    "height": 720,
                                },
                            },
                        }
                    ],
                }
            )
        fetched.append(url)
        if not url:
            raise requests.exceptions.MissingSchema("Invalid URL '': No scheme supplied.")
        return _Response(content=b"video-bytes")

    monkeypatch.setattr(requests, "get", fake_get)
    out = tmp_path / "clip.mp4"

    result = PixabayVideo().execute({"query": "sky", "output_path": str(out)})

    assert result.success is True, result.error
    assert fetched == ["https://cdn.pixabay.test/7-medium.mp4"]
    assert result.data["width"] == 1280
    assert out.read_bytes() == b"video-bytes"


def test_pixabay_video_reports_no_file_when_every_url_is_empty(monkeypatch):
    monkeypatch.setenv("PIXABAY_API_KEY", "k")

    def fake_get(url, params=None, timeout=None, **kwargs):
        if params is None:
            pytest.fail("no download should be attempted without a URL")
        return _Response({"hits": [{"id": 7, "videos": {"large": {"url": ""}}}]})

    monkeypatch.setattr(requests, "get", fake_get)

    result = PixabayVideo().execute({"query": "sky"})

    assert result.success is False
    assert "No downloadable video file found" in result.error


# ---------------------------------------------------------------------
# Pexels: a rendition with width null (HLS) must not break the sort
# ---------------------------------------------------------------------


def test_pexels_video_tolerates_null_widths(monkeypatch, tmp_path):
    monkeypatch.setenv("PEXELS_API_KEY", "k")
    fetched: list[str] = []

    def fake_get(url, headers=None, params=None, timeout=None, **kwargs):
        if params is not None:
            return _Response(
                {
                    "total_results": 1,
                    "videos": [
                        {
                            "id": 9,
                            "duration": 10,
                            "video_files": [
                                {"quality": None, "width": None, "link": "https://x.test/hls"},
                                {"quality": "sd", "width": 640, "link": "https://x.test/sd.mp4"},
                                {"quality": "hd", "width": 1920, "link": "https://x.test/hd.mp4"},
                            ],
                        }
                    ],
                }
            )
        fetched.append(url)
        return _Response(content=b"mp4")

    monkeypatch.setattr(requests, "get", fake_get)
    out = tmp_path / "clip.mp4"

    result = PexelsVideo().execute({"query": "sky", "output_path": str(out)})

    assert result.success is True, result.error
    assert fetched == ["https://x.test/hd.mp4"]
