"""video_analyzer structured observations: measured facts only, never a default rate."""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from types import SimpleNamespace

import pytest

from storytold_video.schemas.artifacts import validate_artifact
from storytold_video.tools.analysis import video_analyzer as analyzer_module
from storytold_video.tools.analysis.audio_energy import AudioEnergy
from storytold_video.tools.analysis.frame_sampler import FrameSampler
from storytold_video.tools.analysis.scene_detect import SceneDetect
from storytold_video.tools.analysis.video_analyzer import VideoAnalyzer
from storytold_video.tools.base_tool import ToolResult

SCENES = [
    {"index": 0, "start_seconds": 0.0, "end_seconds": 4.0},
    {"index": 1, "start_seconds": 4.0, "end_seconds": 9.0},
    {"index": 2, "start_seconds": 9.0, "end_seconds": 30.0},
]


def _probe_output(r_rate, avg_rate, nb_frames="900"):
    return json.dumps(
        {"streams": [{"r_frame_rate": r_rate, "avg_frame_rate": avg_rate, "nb_frames": nb_frames}]}
    )


@pytest.fixture
def video(tmp_path, monkeypatch):
    """A local 'video' and every nested tool mocked: nothing is decoded."""
    path = tmp_path / "reference.mp4"
    path.write_bytes(b"not really a video")
    sampled: list[list[float]] = []

    def sample(self, inputs):
        out = tmp_path / "frames"
        out.mkdir(exist_ok=True)
        stamps = inputs.get("timestamps") or []
        sampled.append(stamps)
        frames = []
        for i, ts in enumerate(stamps):
            f = out / f"frame_{len(sampled)}_{i}.jpg"
            f.write_bytes(b"jpg")
            frames.append({"path": str(f), "timestamp_seconds": ts, "index": i})
        return ToolResult(success=True, data={"frames": frames})

    monkeypatch.setattr(VideoAnalyzer, "_get_duration", lambda self, p: 30.0)
    monkeypatch.setattr(
        SceneDetect,
        "execute",
        lambda self, inputs: ToolResult(success=True, data={"scenes": SCENES}),
    )
    monkeypatch.setattr(
        VideoAnalyzer,
        "_classify_scene_motion",
        lambda self, p, scenes: [{"motion_type": "unknown", "flow_variance": -1}] * len(scenes),
    )
    monkeypatch.setattr(FrameSampler, "execute", sample)
    monkeypatch.setattr(
        AudioEnergy, "execute", lambda self, inputs: ToolResult(success=False, error="no audio")
    )
    rates = {"r": "30/1", "avg": "30/1"}
    monkeypatch.setattr(
        VideoAnalyzer,
        "run_command",
        lambda self, cmd, **kw: SimpleNamespace(stdout=_probe_output(rates["r"], rates["avg"])),
    )
    return SimpleNamespace(path=path, sampled=sampled, rates=rates, tmp=tmp_path)


def _analyse(video, **inputs):
    return VideoAnalyzer().execute(
        {"source": str(video.path), "output_dir": str(video.tmp / "out"), **inputs}
    )


def test_default_analysis_is_unchanged(video):
    result = _analyse(video)
    assert result.success, result.error
    assert "observations" not in result.data
    validate_artifact("video_analysis_brief", {k: v for k, v in result.data.items()})


def test_observations_record_hash_verified_timebase_shots_and_focus_frames(video):
    result = _analyse(
        video, structured_observations=True, selected_range={"start_seconds": 0, "end_seconds": 20}
    )
    assert result.success, result.error
    brief = result.data
    validate_artifact("video_analysis_brief", brief)
    obs = brief["observations"]
    assert obs["revision"] == 1
    assert obs["source"]["sha256"] == hashlib.sha256(b"not really a video").hexdigest()
    assert obs["source"]["bytes"] == len(b"not really a video")
    assert obs["timebase"] == {
        "status": "verified",
        "fps": "30",
        "method": "ffprobe r_frame_rate and avg_frame_rate",
        "frame_count": 900,
    }
    assert obs["selected_range"] == {"start": 0.0, "end": 20.0, "unit": "second"}
    # Shots overlapping the range, in frames because the rate is verified.
    assert [s["interval"] for s in obs["shots"]] == [
        {"start": 0, "end": 120, "unit": "frame"},
        {"start": 120, "end": 270, "unit": "frame"},
        {"start": 270, "end": 900, "unit": "frame"},
    ]
    assert {s["basis"] for s in obs["shots"]} == {"tool_measurement"}
    assert obs["events"] == []
    # Opening every half second, then both sides of each cut, mid-frame so seeking is exact.
    opening = [f for f in obs["focus_frames"] if f["purpose"] == "opening"]
    assert [f["frame"] for f in opening] == [0, 15, 30, 45, 60, 75]
    boundary = [f["frame"] for f in obs["focus_frames"] if f["purpose"] == "boundary"]
    assert boundary == [119, 120, 269, 270]
    assert all(
        Fraction(f["seconds"]).limit_denominator(1000) == (f["frame"] + Fraction(1, 2)) / 30
        for f in obs["focus_frames"]
    )
    assert all("path" in f for f in obs["focus_frames"])
    assert "focus_frames" in brief["_analysis_meta"]["steps_completed"]
    subjects = {u["subject"] for u in obs["unknowns"]}
    speech = next(u for u in obs["unknowns"] if u["subject"] == "speech")
    assert "not silence" in speech["impact"]
    assert {"music, effects and ambience", "events"} <= subjects
    assert "frame rate" not in subjects


def test_a_variable_rate_is_never_replaced_by_a_default(video):
    video.rates.update(r="30/1", avg="2997/100")
    obs = _analyse(video, structured_observations=True).data["observations"]
    assert obs["timebase"]["status"] == "variable"
    assert "fps" not in obs["timebase"]
    assert {s["interval"]["unit"] for s in obs["shots"]} == {"second"}
    assert all("frame" not in f for f in obs["focus_frames"])
    assert "frame rate" in {u["subject"] for u in obs["unknowns"]}


def test_a_range_past_the_end_is_cut_and_reported(video):
    obs = _analyse(
        video, structured_observations=True, selected_range={"start_seconds": 10, "end_seconds": 45}
    ).data["observations"]
    assert obs["selected_range"] == {"start": 10.0, "end": 30.0, "unit": "second"}
    assert any("cut to the video's end" in u["impact"] for u in obs["unknowns"])
    assert [s["id"] for s in obs["shots"]] == ["S1"]


@pytest.mark.parametrize(
    "bad",
    [
        {"start_seconds": 5, "end_seconds": 5},
        {"start_seconds": -1, "end_seconds": 5},
        {"start_seconds": 2},
    ],
)
def test_an_unusable_range_is_refused(video, bad):
    result = _analyse(video, structured_observations=True, selected_range=bad)
    assert not result.success and "selected_range" in result.error


@pytest.mark.parametrize(
    "r_rate,avg_rate,status,fps",
    [
        ("30/1", "30/1", "verified", "30"),
        ("30000/1001", "30000/1001", "verified", "30000/1001"),
        ("24/1", "2997/125", "variable", None),
        ("0/0", "0/0", "unknown", None),
        (None, "25/1", "unknown", None),
    ],
)
def test_the_timebase_comes_from_the_stream(monkeypatch, tmp_path, r_rate, avg_rate, status, fps):
    stream = {k: v for k, v in (("r_frame_rate", r_rate), ("avg_frame_rate", avg_rate)) if v}
    monkeypatch.setattr(
        VideoAnalyzer,
        "run_command",
        lambda self, cmd, **kw: SimpleNamespace(stdout=json.dumps({"streams": [stream]})),
    )
    timebase = VideoAnalyzer()._probe_timebase(tmp_path / "x.mp4")
    assert timebase["status"] == status
    assert timebase.get("fps") == fps


def test_a_failed_probe_leaves_the_timebase_unknown(monkeypatch, tmp_path):
    def boom(self, cmd, **kw):
        raise RuntimeError("ffprobe missing")

    monkeypatch.setattr(VideoAnalyzer, "run_command", boom)
    timebase = VideoAnalyzer()._probe_timebase(tmp_path / "x.mp4")
    assert timebase["status"] == "unknown" and "ffprobe missing" in timebase["note"]


def test_transcribed_words_are_speech_of_unknown_role(monkeypatch, tmp_path):
    monkeypatch.setattr(analyzer_module.VideoAnalyzer, "_focus_frames", lambda self, *a, **k: [])
    brief = {
        "source": {"duration_seconds": 20},
        "narration_transcript": {
            "segments": [
                {"start": 1.0, "duration": 2.0, "text": "  la la light  "},
                {"start": 25.0, "duration": 1.0, "text": "outside"},
            ]
        },
    }
    obs = VideoAnalyzer()._build_observations(
        brief,
        source="https://example.com/v",
        is_url=True,
        video_path=None,
        scenes=[],
        selected_range=None,
        output_dir=tmp_path,
        steps_completed=["transcript_youtube"],
        steps_failed=[],
    )
    assert obs["audio"] == [
        {
            "id": "A1",
            "layer": "speech",
            "interval": {"start": 1.0, "end": 3.0, "unit": "second"},
            "text": "la la light",
            "basis": "tool_measurement",
            "evidence": [{"kind": "transcript", "tool": "transcript_fetcher"}],
            "uncertainty": {
                "level": "medium",
                "note": "transcript timing; who speaks, and whether it is sung, is not established",
            },
        }
    ]
    assert obs["source"] == {"sha256": None, "url": "https://example.com/v"}
    assert obs["timebase"]["status"] == "unknown"
    subjects = {u["subject"] for u in obs["unknowns"]}
    assert {"reference content", "speech role", "frame rate"} <= subjects
