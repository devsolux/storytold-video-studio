"""FilmCraft plan builder and export gates. Mocks only: no app is launched, nothing is rendered."""

from __future__ import annotations

import hashlib
import json

import pytest

from storytold_video.native.filmcraft import PlanError, build_plan, verify_export
from storytold_video.native.timeline import FILMCRAFT_TICKS_PER_SECOND as TPS

SEQ = {"width": 1280, "height": 720, "fps": 24}


@pytest.fixture
def media(tmp_path):
    files = {}
    for name in ("a.mp4", "b.mov", "card.png", "vo.wav", "music.mp3", "mix.wav", "subs.srt"):
        p = tmp_path / "assets" / name
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(b"fixture " + name.encode())
        files[name] = str(p)
    lengths = {
        files["a.mp4"]: 10.0,
        files["b.mov"]: 4.0,
        files["vo.wav"]: 6.0,
        files["music.mp3"]: 60.0,
        files["mix.wav"]: 30.0,
    }
    return files, lengths


def edit(files, **extra):
    base = {
        "version": "1.0",
        "render_runtime": "native",
        "renderer_family": "documentary",
        "cuts": [
            {"id": "c1", "source": "a1", "in_seconds": 1, "out_seconds": 3},
            {
                "id": "c2",
                "source": files["card.png"],
                "in_seconds": 0,
                "out_seconds": 1.5,
                "transition_in": "dissolve",
            },
            {"id": "c3", "source": files["b.mov"], "in_seconds": 0, "out_seconds": 4, "speed": 2},
        ],
        "audio": {
            "narration": {
                "segments": [{"asset_id": files["vo.wav"], "start_seconds": 0, "end_seconds": 5}]
            },
            "music": {
                "asset_id": files["music.mp3"],
                "volume": 0.5,
                "fade_out_seconds": 1,
                "ducking": True,
            },
        },
        "subtitles": {"enabled": True, "source": files["subs.srt"]},
    }
    base.update(extra)
    return base


def plan_for(tmp_path, media, **kw):
    files, lengths = media
    manifest = {"assets": [{"id": "a1", "path": files["a.mp4"]}]}
    return build_plan(
        kw.pop("edit", None) or edit(files),
        manifest,
        project_dir=tmp_path / "proj",
        sequence=SEQ,
        media_durations=lengths,
        **kw,
    )


def test_plan_uses_exact_integer_ticks_and_placeholders(tmp_path, media):
    plan = plan_for(tmp_path, media)
    assert plan["sequence"]["duration_frames"] == 48 + 36 + 48
    places = [
        s
        for s in plan["steps"]
        if s["command"] == "timeline.place" and s["params"]["track"] == "V1"
    ]
    assert [p["params"]["time"] for p in places] == [0, 2 * TPS, 2 * TPS + 36 * TPS // 24]
    assert all(isinstance(p["params"]["time"], int) for p in places)
    assert (
        places[0]["params"]["sourceIn"] == {"seconds": 1.0}
        and places[0]["params"]["audio"] is False
    )
    assert places[0]["params"]["item"] == {"$media": "m1"}  # never a native id
    speed = next(s for s in plan["steps"] if s["command"] == "clip.speedDuration")
    assert speed["params"]["speed"] == 200.0 and speed["params"]["clips"] == [{"$clip": "c3"}]
    dissolve = next(s for s in plan["steps"] if s["command"] == "sequence.applyVideoTransition")
    assert dissolve["params"]["effect"] == "cross_dissolve" and dissolve["params"]["clip"] == {
        "$clip": "c2"
    }
    gain = next(s for s in plan["steps"] if s["command"] == "clip.audioGain")
    assert gain["params"]["db"] == pytest.approx(-6.02, abs=0.01)
    cmds = [s["command"] for s in plan["steps"]]
    assert (
        cmds.index("file.saveAs")
        < cmds.index("media.findMissing")
        < cmds.index("file.exportMedia")
        < cmds.index("file.open")
    )
    assert plan["export"]["wait"] is True and plan["export"]["burnCaptions"] is True
    assert set(plan["required"]["commands"]) >= {
        "timeline.place",
        "file.exportMedia",
        "captions.import",
        "essentialSound.generateDucking",
    }
    assert (tmp_path / "proj" / "native").is_dir() and (tmp_path / "proj" / "renders").is_dir()


def test_plan_is_deterministic(tmp_path, media):
    assert plan_for(tmp_path, media)["plan_id"] == plan_for(tmp_path, media)["plan_id"]


def test_source_range_beyond_media_is_blocked(tmp_path, media):
    files, _ = media
    long_vo = edit(files)
    long_vo["audio"]["narration"]["segments"][0]["end_seconds"] = 7.5
    with pytest.raises(PlanError) as err:
        plan_for(tmp_path, media, edit=long_vo)
    assert [b["code"] for b in err.value.blockers] == ["source_range"]


@pytest.mark.parametrize(
    "runtime,code",
    [("other", "unsupported_runtime"), ("", "runtime_missing"), (None, "runtime_missing")],
)
def test_non_native_or_missing_runtime_never_plans(tmp_path, media, runtime, code):
    files, _ = media
    with pytest.raises(PlanError) as err:
        plan_for(tmp_path, media, edit=edit(files, render_runtime=runtime))
    assert code in [b["code"] for b in err.value.blockers]


def test_missing_media_and_wrong_kinds_block(tmp_path, media):
    files, _ = media
    bad = edit(files)
    bad["cuts"][0]["source"] = str(tmp_path / "nope.mp4")
    bad["audio"]["music"]["asset_id"] = files["card.png"]
    with pytest.raises(PlanError) as err:
        plan_for(tmp_path, media, edit=bad)
    assert {"media_missing", "media_kind"} <= {b["code"] for b in err.value.blockers}


def test_soundcraft_mix_replaces_filmcraft_mix(tmp_path, media):
    files, _ = media
    plan = plan_for(tmp_path, media, audio_mix_owner="soundcraft", audio_mix_path=files["mix.wav"])
    audio = [
        s
        for s in plan["steps"]
        if s["command"] == "timeline.place" and s["params"]["track"].startswith("A")
    ]
    assert len(audio) == 1 and audio[0]["produces"] == "clip:mix"
    assert "essentialSound.generateDucking" not in plan["required"]["commands"]
    with pytest.raises(PlanError):
        plan_for(tmp_path, media, audio_mix_owner="soundcraft")


# ---------------------------------------------------------------- verification


def good_receipts(plan):
    proj = plan["project_path"]
    with open(proj, "wb") as fh:
        fh.write(b"saved project")
    return {
        "pre_export_missing": {"missing": []},
        "export_result": {"job": 1, "offlineMedia": [], "result": {"frames": 132}, "warnings": []},
        "reopen_sequence": {"durationFrames": 132, "clips": dict(plan["expected"]["clips"])},
        "reopen_missing": {"missing": []},
        # Every planned spot frame (24 fps), not just the first.
        "spot_frames": [{"seconds": f / 24, "ok": True} for f in plan["expected"]["spot_frames"]],
        "project_sha256": hashlib.sha256(b"saved project").hexdigest(),
    }


def probe(frames=132, width=1280, height=720, rate="24/1", audio=True):
    streams = [
        {
            "codec_type": "video",
            "width": width,
            "height": height,
            "avg_frame_rate": rate,
            "nb_frames": str(frames),
            "codec_name": "h264",
        }
    ]
    if audio:
        streams.append({"codec_type": "audio", "sample_rate": "48000", "channels": 2})
    return {"streams": streams, "format": {"duration": str(frames / 24)}}


@pytest.fixture
def exported(tmp_path, media):
    plan = plan_for(tmp_path, media)
    out = tmp_path / "proj" / "renders" / "final.mp4"
    out.write_bytes(b"\x00" * 128)
    return plan


def test_all_gates_pass_only_with_complete_evidence(exported):
    result = verify_export(exported, good_receipts(exported), probe=probe())
    assert result["status"] == "verified", result["gates"]
    assert "not a quality approval" in result["notice"]


def test_offline_media_placeholder_export_is_a_failure(exported):
    r = good_receipts(exported)
    r["export_result"]["offlineMedia"] = [{"item": 4, "name": "vo.wav"}]
    result = verify_export(exported, r, probe=probe())
    assert result["status"] == "failed" and "export_result" in result["failed_gates"]


def test_missing_offline_field_cannot_prove_media_was_present(exported):
    r = good_receipts(exported)
    del r["export_result"]["offlineMedia"]
    assert "export_result" in verify_export(exported, r, probe=probe())["failed_gates"]


@pytest.mark.parametrize(
    "bad,gate",
    [
        (dict(frames=100), "probe"),
        (dict(width=640), "probe"),
        (dict(rate="30/1"), "probe"),
        (dict(audio=False), "probe"),
    ],
)
def test_probe_mismatches_fail(exported, bad, gate):
    assert (
        gate in verify_export(exported, good_receipts(exported), probe=probe(**bad))["failed_gates"]
    )


def test_unreopened_project_is_incomplete_and_changed_project_is_stale(exported):
    r = good_receipts(exported)
    del r["reopen_sequence"]
    assert verify_export(exported, r, probe=probe())["status"] == "incomplete"
    r = good_receipts(exported)
    with open(exported["project_path"], "ab") as fh:
        fh.write(b" edited after export")
    result = verify_export(exported, r, probe=probe())
    assert "freshness" in result["failed_gates"]


def test_missing_export_file_fails(tmp_path, media):
    plan = plan_for(tmp_path, media)
    result = verify_export(plan, good_receipts(plan), probe=probe())
    assert {"file", "probe"} <= set(result["failed_gates"])
    json.dumps(result)  # serialisable for the render report


def test_plans_never_download_models_inside_filmcraft(tmp_path, media, monkeypatch):
    """tts.downloadVoices / transcript.downloadModel need a separate native_download approval."""
    from storytold_video.native import filmcraft
    from storytold_video.state.production_state import ProductionState

    plan = plan_for(tmp_path, media)
    used = {s["command"] for s in plan["steps"]}
    assert not filmcraft.AUTHORIZATION_REQUIRED_COMMANDS & used
    assert not filmcraft.AUTHORIZATION_REQUIRED_COMMANDS & set(plan["required"]["commands"])

    # the guard is a real error, not an assert that python -O would strip
    monkeypatch.setattr(filmcraft, "AUTHORIZATION_REQUIRED_COMMANDS", frozenset({"timeline.place"}))
    with pytest.raises(filmcraft.PlanError, match="never download"):
        plan_for(tmp_path, media)

    st = ProductionState(tmp_path)
    aid = st.request_approval(
        "native_download", "filmcraft:tts.downloadVoices", summary="Piper voices, ~60 MB"
    )
    assert st.approval_covers(aid, "native_download", "filmcraft:tts.downloadVoices") == (
        False,
        "approval is requested",
    )
    st.decide_approval(aid, True)
    assert st.approval_covers(aid, "native_download", "filmcraft:tts.downloadVoices")[0]
    assert not st.approval_covers(aid, "native_download", "filmcraft:transcript.downloadModel")[0]


# -- nothing in the edit is dropped silently ------------------------------------------------------


def _places(plan, track_prefix):
    return [
        s
        for s in plan["steps"]
        if s["command"] == "timeline.place"
        and str(s["params"].get("track", "")).startswith(track_prefix)
    ]


def test_speaker_audio_is_kept_under_music_and_muted_under_narration(tmp_path, media):
    files, _ = media
    music_only = edit(files, audio={"music": {"asset_id": files["music.mp3"]}})
    plan = plan_for(tmp_path, media, edit=music_only)
    v1 = [p for p in _places(plan, "V1")]
    assert all("audio" not in p["params"] for p in v1)  # talking-head speaker stays audible
    assert plan["export"]["audio"] is True

    narrated = plan_for(tmp_path, media)
    assert all(
        p["params"].get("audio") is False
        for p in _places(narrated, "V1")
        if "sourceIn" in p["params"]
    )

    forced = edit(files, audio={"music": {"asset_id": files["music.mp3"]}, "source_audio": "mute"})
    assert all(
        p["params"].get("audio") is False
        for p in _places(plan_for(tmp_path, media, edit=forced), "V1")
        if "sourceIn" in p["params"]
    )


def test_kept_speaker_audio_keeps_a1_and_music_goes_below_it(tmp_path, media):
    files, _ = media
    plan = plan_for(
        tmp_path, media, edit=edit(files, audio={"music": {"asset_id": files["music.mp3"]}})
    )
    videos = [p for p in _places(plan, "V1") if "sourceIn" in p["params"]]
    assert videos and all(p["params"]["audioTrack"] == "A1" for p in videos)
    assert [p["params"]["track"] for p in _places(plan, "A")] == ["A2"]
    new_seq = next(s for s in plan["steps"] if s["command"] == "file.newSequence")
    assert new_seq["params"]["audio"] == 2

    narrated = plan_for(tmp_path, media)
    assert _places(narrated, "A")[0]["params"]["track"] == "A1"


def test_static_framing_and_crop_become_steps(tmp_path, media):
    files, _ = media
    e = edit(files)
    e["cuts"][0]["transform"] = {
        "scale": 1.2,
        "position": "left",
        "crop": {"x": 0, "y": 0, "width": 0.5, "height": 1},
    }
    plan = plan_for(tmp_path, media, edit=e)
    framing = [
        s
        for s in plan["steps"]
        if s["command"] == "effects.setParam" and "static framing" in s["purpose"]
    ]
    assert framing and framing[0]["params"]["values"] == {"scale": 1.2, "position": "left"}
    assert framing[0]["resolve"]["via"] == "sequence_inspect"
    crop = next(s for s in plan["steps"] if s["command"] == "effects.apply")
    assert crop["params"]["effect"] is None and crop["resolve"]["via"] == "command_run effects.list"


def test_non_primary_cuts_and_music_loops_block(tmp_path, media):
    files, _ = media
    e = edit(files)
    e["cuts"][1]["layer"] = "overlay"
    with pytest.raises(PlanError) as exc:
        plan_for(tmp_path, media, edit=e)
    assert [b["code"] for b in exc.value.blockers] == ["cut_layer"]
    looped = edit(files, audio={"music": {"asset_id": files["music.mp3"], "loop": True}})
    with pytest.raises(PlanError, match="music.loop"):
        plan_for(tmp_path, media, edit=looped)


def test_music_offsets_and_short_beds_are_explicit(tmp_path, media):
    files, lengths = media
    e = edit(
        files,
        audio={
            "music": {"asset_id": files["music.mp3"], "start_seconds": 1, "source_in_seconds": 10}
        },
    )
    music = _places(plan_for(tmp_path, media, edit=e), "A2")[0]["params"]  # A1: kept footage audio
    assert music["time"] == TPS and music["sourceIn"] == {"seconds": 10.0}
    assert music["duration"] == (132 - 24) * TPS // 24  # programme 132 frames, starts at 24

    short = {**lengths, files["music.mp3"]: 2.0}
    plan = build_plan(
        edit(files, audio={"music": {"asset_id": files["music.mp3"]}}),
        {"assets": [{"id": "a1", "path": files["a.mp4"]}]},
        project_dir=tmp_path / "p2",
        sequence=SEQ,
        media_durations=short,
    )
    assert _places(plan, "A2")[0]["params"]["duration"] == 2 * TPS  # not padded to the programme
    assert any("not looped" in u for u in plan["unapplied"])
    with pytest.raises(PlanError, match="source_range|music"):
        build_plan(
            edit(files, audio={"music": {"asset_id": files["music.mp3"], "end_seconds": 4}}),
            {"assets": [{"id": "a1", "path": files["a.mp4"]}]},
            project_dir=tmp_path / "p3",
            sequence=SEQ,
            media_durations=short,
        )


def test_styling_the_app_cannot_apply_is_reported(tmp_path, media):
    files, _ = media
    e = edit(
        files,
        subtitles={
            "enabled": True,
            "source": files["subs.srt"],
            "font": "Inter",
            "style": "karaoke",
        },
    )
    e["cuts"][0]["backgroundColor"] = "#101010"
    e["audio"]["music"]["ducking"] = {"enabled": True, "reduction_db": -12}
    unapplied = plan_for(tmp_path, media, edit=e)["unapplied"]
    assert any("font" in u and "karaoke" in u for u in unapplied)
    assert any("backgroundColor" in u for u in unapplied)
    assert any("ducking" in u for u in unapplied)
