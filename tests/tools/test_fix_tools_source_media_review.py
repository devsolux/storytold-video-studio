"""source_media_review never calls a file reviewed when no probe could read it.

Every existing file was marked ``reviewed: True`` before any probe ran, so a corrupt
or mislabelled file (random bytes named .mp4) was listed as reviewed, "0.0s at
unknown, without audio", with no risk at all.
"""

from __future__ import annotations

import os
import shutil
import subprocess

import pytest

from storytold_video.review.source_media_review import review_source_media
from storytold_video.schemas.artifacts import validate_artifact

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffprobe is the probe under test",
)


class _NoTools:
    """A registry without analysis tools: only the ffprobe fallback runs."""

    def get(self, name):
        return None


def _garbage(path):
    path.write_bytes(os.urandom(4096))
    return path


def test_an_unreadable_video_and_audio_file_are_not_reported_as_reviewed(tmp_path):
    video = _garbage(tmp_path / "broken.mp4")
    audio = _garbage(tmp_path / "broken.wav")

    art = review_source_media([video, audio], {}, tool_registry=_NoTools())

    assert art["files"] == []
    unreadable = art["metadata"]["unreadable_files"]
    assert [u["path"] for u in unreadable] == [str(video), str(audio)]
    assert all(any("Unreadable" in r for r in u["quality_risks"]) for u in unreadable)
    assert any("broken.mp4" in i and "Unreadable" in i for i in art["planning_implications"])
    assert not any("fully generated" in i for i in art["planning_implications"])
    assert "broken.mp4" in art["summary"]
    validate_artifact("source_media_review", art)


def test_a_readable_file_is_still_reviewed_next_to_an_unreadable_one(tmp_path):
    good = tmp_path / "good.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=4:size=320x240:rate=15",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(good),
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )
    bad = _garbage(tmp_path / "bad.mov")

    art = review_source_media([good, bad], {}, tool_registry=_NoTools())

    assert [f["path"] for f in art["files"]] == [str(good)]
    assert art["files"][0]["reviewed"] is True
    assert art["files"][0]["technical_probe"]["resolution"] == "320x240"
    assert [u["path"] for u in art["metadata"]["unreadable_files"]] == [str(bad)]
    validate_artifact("source_media_review", art)
