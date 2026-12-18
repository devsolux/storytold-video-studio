"""screen_recorder: trust only a recording ffmpeg finished, and pick the right macOS devices.

ffmpeg's exit code was never checked, so a failed run that left an older file at
output_path reported success with that file, and a recording killed by the timeout
also reported success. On macOS the avfoundation device list was parsed with
``line.split("[")[1]``, which reads the ``[AVFoundation indev @ 0x...]`` prefix, so
no audio device was ever found; screen_index went straight in as avfoundation video
device N (device 0 is the camera on a Mac that has one); and has_audio echoed the
request instead of what was captured. ffmpeg itself is mocked.
"""

from __future__ import annotations

import subprocess

import pytest

from storytold_video.tools.capture import screen_recorder as recorder_module
from storytold_video.tools.capture.screen_recorder import ScreenRecorder

AVF_LISTING = """\
ffmpeg version 7.1 Copyright (c) 2000-2024 the FFmpeg developers
[AVFoundation indev @ 0x7f8b8c004a00] AVFoundation video devices:
[AVFoundation indev @ 0x7f8b8c004a00] [0] FaceTime HD Camera
[AVFoundation indev @ 0x7f8b8c004a00] [1] Capture screen 0
[AVFoundation indev @ 0x7f8b8c004a00] [2] Capture screen 1
[AVFoundation indev @ 0x7f8b8c004a00] AVFoundation audio devices:
[AVFoundation indev @ 0x7f8b8c004a00] [0] MacBook Pro Microphone
[AVFoundation indev @ 0x7f8b8c004a00] [1] BlackHole 2ch
: Input/output error
"""

AVF_LISTING_NO_AUDIO = AVF_LISTING.split(
    "[AVFoundation indev @ 0x7f8b8c004a00] AVFoundation audio"
)[0]


class FakeFFmpeg:
    """Stands in for subprocess.run: device listing, the recording and ffprobe."""

    def __init__(self, listing=AVF_LISTING, returncode=0, write=True, timeout=False):
        self.listing = listing
        self.returncode = returncode
        self.write = write
        self.timeout = timeout
        self.recordings: list[list[str]] = []

    def __call__(self, cmd, *args, **kwargs):
        if "-list_devices" in cmd:
            return subprocess.CompletedProcess(cmd, 1, "", self.listing)
        if cmd[0] == "ffprobe":
            return subprocess.CompletedProcess(cmd, 0, "1920,1080\n", "")
        self.recordings.append(cmd)
        if self.write:
            with open(cmd[-1], "wb") as fh:
                fh.write(b"new recording")
        if self.timeout:
            raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout"))
        return subprocess.CompletedProcess(cmd, self.returncode, "", "ffmpeg: device busy")


@pytest.fixture
def mac(monkeypatch):
    monkeypatch.setattr(recorder_module.platform, "system", lambda: "Darwin")

    def install(fake):
        monkeypatch.setattr(recorder_module.subprocess, "run", fake)
        return fake

    return install


def _input_spec(cmd):
    return cmd[cmd.index("-i") + 1]


def test_mac_audio_device_is_found_behind_the_log_prefix(mac):
    mac(FakeFFmpeg())
    assert recorder_module._detect_audio_device_mac() == "0"


def test_mac_screen_index_selects_the_capture_screen_not_the_camera(mac):
    mac(FakeFFmpeg())
    cmd = ScreenRecorder()._build_mac_cmd("out.mp4", 5, 30, True, None, 0)
    assert _input_spec(cmd) == "1:0"

    cmd = ScreenRecorder()._build_mac_cmd("out.mp4", 5, 30, False, None, 1)
    assert _input_spec(cmd) == "2:none"


def test_has_audio_reports_what_was_captured(mac, tmp_path):
    fake = mac(FakeFFmpeg(listing=AVF_LISTING_NO_AUDIO))
    out = tmp_path / "rec.mp4"

    result = ScreenRecorder().execute(
        {"output_path": str(out), "duration_seconds": 1, "capture_audio": True}
    )

    assert result.success, result.error
    assert _input_spec(fake.recordings[0]).endswith(":none")
    assert result.data["has_audio"] is False


def test_has_audio_is_true_when_an_audio_device_was_captured(mac, tmp_path):
    mac(FakeFFmpeg())
    result = ScreenRecorder().execute(
        {"output_path": str(tmp_path / "rec.mp4"), "duration_seconds": 1}
    )
    assert result.success, result.error
    assert result.data["has_audio"] is True


def test_a_failed_ffmpeg_run_does_not_return_an_earlier_file(mac, tmp_path):
    out = tmp_path / "rec.mp4"
    out.write_bytes(b"recording from yesterday")
    mac(FakeFFmpeg(returncode=1, write=False))

    result = ScreenRecorder().execute({"output_path": str(out), "duration_seconds": 1})

    assert result.success is False
    assert "device busy" in result.error


def test_a_nonzero_exit_fails_even_when_a_file_was_written(mac, tmp_path):
    mac(FakeFFmpeg(returncode=1, write=True))
    result = ScreenRecorder().execute(
        {"output_path": str(tmp_path / "rec.mp4"), "duration_seconds": 1}
    )
    assert result.success is False


def test_a_recording_killed_by_the_timeout_fails(mac, tmp_path):
    mac(FakeFFmpeg(timeout=True))
    result = ScreenRecorder().execute(
        {"output_path": str(tmp_path / "rec.mp4"), "duration_seconds": 1}
    )
    assert result.success is False
    assert "timed out" in result.error.lower()
