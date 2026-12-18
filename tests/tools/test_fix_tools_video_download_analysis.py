"""video_downloader and video_analyzer: reruns, unknown durations and silent failures.

yt-dlp does not overwrite an existing video by default, and every download was
written to the same name (reference_video.%(ext)s) and found again by a glob, so a
second URL into the same folder returned the first URL's video (and subtitles). A
live stream (no duration) skipped the max_duration limit. video_analyzer's default
folder was named by the second, reported success when no step had run, and dropped
a nested model-download authorization request without a trace.

yt_dlp is not installed in the test environment: a fake module stands in for it.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

from storytold_video.tools.analysis import video_analyzer as analyzer_module
from storytold_video.tools.analysis.video_analyzer import VideoAnalyzer
from storytold_video.tools.analysis.video_downloader import VideoDownloader
from storytold_video.tools.base_tool import ToolResult

VIDEOS = {
    "https://example.com/a": {"id": "a", "title": "A", "duration": 30, "subs": True},
    "https://example.com/b": {"id": "b", "title": "B", "duration": 40, "subs": False},
    "https://example.com/live": {"id": "live", "title": "Live", "duration": None, "live": True},
}


class _FakeYoutubeDL:
    """Mimics yt-dlp: outtmpl naming, no video overwrite, subtitles beside the video."""

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def _info(self, url):
        video = VIDEOS[url]
        return {
            "id": video["id"],
            "title": video["title"],
            "duration": video["duration"],
            "is_live": video.get("live", False),
            "ext": "mp4",
        }

    def prepare_filename(self, info):
        return self.opts["outtmpl"].replace("%(ext)s", info["ext"]).replace("%(id)s", info["id"])

    def extract_info(self, url, download=True):
        info = self._info(url)
        if download:
            self._write(url, info)
        return info

    def download(self, urls):
        for url in urls:
            self._write(url, self._info(url))
        return 0

    def _write(self, url, info):
        target = Path(self.prepare_filename(info))
        if self.opts.get("skip_download"):
            if VIDEOS[url].get("subs"):
                subs = target.with_suffix(".en.srt")
                subs.write_text(f"1\n00:00:00,000 --> 00:00:01,000\n{url}\n")
            return
        if self.opts.get("postprocessors"):
            target = target.with_suffix(".wav")
        if target.exists() and not self.opts.get("overwrites"):
            return  # "has already been downloaded"
        target.write_text(url)
        info["requested_downloads"] = [{"filepath": str(target)}]


@pytest.fixture
def fake_yt_dlp(monkeypatch):
    module = types.ModuleType("yt_dlp")
    module.YoutubeDL = _FakeYoutubeDL
    monkeypatch.setitem(sys.modules, "yt_dlp", module)
    # Audio extraction from the downloaded video runs ffmpeg; not under test here.
    monkeypatch.setattr(VideoDownloader, "run_command", lambda self, cmd, **kw: None)
    return module


def _download(url, output_dir, **extra):
    return VideoDownloader().execute({"url": url, "output_dir": str(output_dir), **extra})


def test_a_second_url_into_the_same_folder_gets_its_own_video(fake_yt_dlp, tmp_path):
    first = _download("https://example.com/a", tmp_path)
    second = _download("https://example.com/b", tmp_path)

    assert first.success and second.success, (first.error, second.error)
    assert Path(first.data["video_path"]).read_text() == "https://example.com/a"
    assert Path(second.data["video_path"]).read_text() == "https://example.com/b"


def test_audio_only_downloads_do_not_return_an_earlier_file(fake_yt_dlp, tmp_path):
    first = _download("https://example.com/a", tmp_path, format="audio_only")
    second = _download("https://example.com/b", tmp_path, format="audio_only")

    assert Path(first.data["audio_path"]).read_text() == "https://example.com/a"
    assert Path(second.data["audio_path"]).read_text() == "https://example.com/b"


def test_subtitles_of_an_earlier_url_are_not_returned(fake_yt_dlp, tmp_path):
    first = _download("https://example.com/a", tmp_path, format="subtitles_only")
    second = _download("https://example.com/b", tmp_path, format="subtitles_only")

    assert "https://example.com/a" in Path(first.data["subtitle_path"]).read_text()
    assert second.data["subtitle_path"] is None


def test_unknown_duration_fails_the_max_duration_check(fake_yt_dlp, tmp_path):
    result = _download("https://example.com/live", tmp_path)

    assert result.success is False
    assert "duration" in result.error and "unknown" in result.error
    assert not any(tmp_path.iterdir())


def test_max_duration_zero_allows_an_unknown_duration(fake_yt_dlp, tmp_path):
    result = _download("https://example.com/live", tmp_path, max_duration_seconds=0)

    assert result.success, result.error
    assert Path(result.data["video_path"]).read_text() == "https://example.com/live"


def test_metadata_only_does_not_need_a_known_duration(fake_yt_dlp, tmp_path):
    result = _download("https://example.com/live", tmp_path, format="metadata_only")

    assert result.success, result.error


def test_default_analysis_folders_are_unique_within_one_second(tmp_path, monkeypatch):
    monkeypatch.setattr(analyzer_module, "PROJECTS_DIR", tmp_path)
    monkeypatch.setattr(analyzer_module.time, "time", lambda: 1_700_000_000.0)

    for _ in range(2):
        result = VideoAnalyzer().execute({"source": str(tmp_path / "missing.mp4")})
        assert result.success is False

    assert len(list((tmp_path / "_analysis").iterdir())) == 2


def test_analysis_with_no_successful_step_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(
        VideoDownloader,
        "execute",
        lambda self, inputs: ToolResult(success=False, error="network unreachable"),
    )

    result = VideoAnalyzer().execute(
        {"source": "https://example.com/clip", "output_dir": str(tmp_path / "out")}
    )

    assert result.success is False
    assert "network unreachable" in result.error
    assert result.data["_analysis_meta"]["steps_completed"] == []


def test_a_nested_authorization_request_is_surfaced(tmp_path, monkeypatch):
    from storytold_video.tools.analysis.transcriber import Transcriber

    request = {"code": "model_download_authorization_required", "tool": "transcriber"}
    monkeypatch.setattr(
        VideoDownloader,
        "execute",
        lambda self, inputs: ToolResult(
            success=True,
            data={
                "metadata": {"title": "Clip", "duration": 12},
                "video_path": str(tmp_path / "v.mp4"),
                "audio_path": str(tmp_path / "a.wav"),
            },
        ),
    )
    monkeypatch.setattr(
        Transcriber,
        "execute",
        lambda self, inputs: ToolResult(
            success=False,
            error="transcriber would download Systran/faster-whisper-base",
            data={"authorization_required": request},
        ),
    )

    result = VideoAnalyzer().execute(
        {
            "source": "https://example.com/clip",
            "analysis_depth": "transcript_only",
            "output_dir": str(tmp_path / "out"),
        }
    )

    meta = result.data["_analysis_meta"]
    assert any(step.startswith("transcript_whisper:") for step in meta["steps_failed"])
    assert result.data["authorization_required"] == [request]
