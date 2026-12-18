"""final_review decides its status from what the checks found, not from issue wording.

The status used to turn "revise" only when an issue's text contained one of a few
keywords, so a broken delivery promise ("Motion ratio ...", "... does not allow
still-led fallback", "No cuts provided"), a missing audio track the edit asked for, a
large duration drift or too few sampled frames all still reported "pass". Frames were
also written to fixed names and counted when they existed, so a failed extraction
counted the frames of an earlier review.
"""

from __future__ import annotations

import shutil
import subprocess

import pytest

from storytold_video.tools.video.video_compose import VideoCompose

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe build and probe the fixture video",
)


def _clip(path, *, audio=True, seconds=2):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    cmd.append(f"testsrc=duration={seconds}:size=320x240:rate=15")
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest", str(path)]
    subprocess.run(cmd, check=True, capture_output=True, timeout=60)
    return path


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    return _clip(tmp_path_factory.mktemp("final_review") / "final.mp4")


@pytest.fixture(scope="module")
def silent_clip(tmp_path_factory):
    return _clip(tmp_path_factory.mktemp("final_review_silent") / "final.mp4", audio=False)


def _edit(cuts, **extra):
    edit = {
        "version": "1.0",
        "renderer_family": "explainer-teacher",
        "render_runtime": "native",
        "cuts": cuts,
    }
    edit.update(extra)
    return edit


def _review(path, edit, **kwargs):
    return VideoCompose()._run_final_review(path, edit, **kwargs)


def test_a_clean_render_still_passes(clip):
    review = _review(clip, _edit([{"id": "c1", "source": "a.mp4"}]))
    assert review["status"] == "pass"
    assert review["recommended_action"] == "present_to_user"


def test_a_broken_still_fallback_promise_is_not_presented(clip):
    # avatar_presenter: motion ratio 1/3 meets its 30% floor, but two of three cuts
    # are stills and the promise allows no still-led fallback.
    edit = _edit(
        [{"source": "a.png"}, {"source": "b.png"}, {"source": "c.mp4"}],
        metadata={
            "delivery_promise": {"promise_type": "avatar_presenter", "motion_required": True}
        },
    )
    review = _review(clip, edit)
    pp = review["checks"]["promise_preservation"]
    assert pp["delivery_promise_honored"] is False
    assert pp["silent_downgrade_detected"] is False
    assert review["status"] == "revise"
    assert review["recommended_action"] != "present_to_user"


def test_a_promise_with_no_cuts_is_not_presented(clip):
    edit = _edit([], metadata={"delivery_promise": {"promise_type": "data_explainer"}})
    review = _review(clip, edit)
    assert review["checks"]["promise_preservation"]["delivery_promise_honored"] is False
    assert review["status"] == "revise"


def test_a_promise_that_cannot_be_validated_is_not_presented(clip):
    edit = _edit(
        [{"source": "a.mp4"}], metadata={"delivery_promise": {"promise_type": "no_such_type"}}
    )
    review = _review(clip, edit)
    pp = review["checks"]["promise_preservation"]
    assert any("Could not validate delivery promise" in i for i in pp["issues"])
    assert pp["delivery_promise_honored"] is False
    assert review["status"] == "revise"


def test_missing_audio_fails_review_when_the_edit_has_narration(silent_clip):
    edit = _edit(
        [{"source": "a.mp4"}],
        audio={"narration": {"segments": [{"asset_id": "vo1", "start_seconds": 0}]}},
    )
    review = _review(silent_clip, edit)
    assert review["checks"]["technical_probe"]["has_audio"] is False
    assert review["status"] == "revise"


def test_missing_audio_is_fine_when_no_audio_was_planned(silent_clip):
    review = _review(silent_clip, _edit([{"source": "a.mp4"}]))
    assert review["status"] == "pass"


def test_a_large_duration_drift_fails_review(clip):
    # 2s rendered against a 12s target is an 83% drift.
    review = _review(clip, _edit([{"source": "a.mp4"}], total_duration_seconds=12))
    assert review["checks"]["technical_probe"]["duration_drift_pct"] > 25
    assert review["status"] == "revise"


def test_a_small_duration_drift_still_passes(clip):
    review = _review(clip, _edit([{"source": "a.mp4"}], total_duration_seconds=2.2))
    assert review["status"] == "pass"


def test_failed_frame_extraction_does_not_count_frames_of_an_earlier_review(tmp_path, monkeypatch):
    video = _clip(tmp_path / "final.mp4")
    edit = _edit([{"source": "a.mp4"}])
    first = _review(video, edit)
    assert first["checks"]["visual_spotcheck"]["frames_sampled"] == 4

    real_run = subprocess.run

    def ffmpeg_frame_grab_fails(cmd, *args, **kwargs):
        if cmd[0] == "ffmpeg" and "-frames:v" in cmd:
            return subprocess.CompletedProcess(cmd, 1, b"", b"decode error")
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", ffmpeg_frame_grab_fails)
    second = _review(video, edit)

    spot = second["checks"]["visual_spotcheck"]
    assert spot["frames_sampled"] == 0
    assert spot["frame_paths"] == []
    assert second["status"] == "revise"
