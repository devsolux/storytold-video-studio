"""FilmCraft plan and export gates: unrecognised evidence never passes, ranges are checked."""

from __future__ import annotations

import hashlib

import pytest

from storytold_video.native.filmcraft import PlanError, build_plan, verify_export
from storytold_video.native.timeline import frames_to_seconds, parse_fps

SEQ = {"width": 1280, "height": 720, "fps": 24}


@pytest.fixture
def media(tmp_path):
    files = {}
    for name in ("a.mp4", "b.mov", "card.png", "vo.wav"):
        p = tmp_path / "assets" / name
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(b"fixture " + name.encode())
        files[name] = str(p)
    lengths = {files["a.mp4"]: 10.0, files["b.mov"]: 2.0, files["vo.wav"]: 6.0}
    return files, lengths


def edit(files, **extra):
    base = {
        "version": "1.0",
        "render_runtime": "native",
        "renderer_family": "documentary",
        "cuts": [
            {"id": "c1", "source": files["a.mp4"], "in_seconds": 1, "out_seconds": 3},
            {"id": "c2", "source": files["card.png"], "in_seconds": 0, "out_seconds": 4},
        ],
    }
    base.update(extra)
    return base


def plan_for(tmp_path, media, the_edit=None, sequence=SEQ):
    files, lengths = media
    return build_plan(
        the_edit or edit(files),
        None,
        project_dir=tmp_path / "proj",
        sequence=sequence,
        media_durations=lengths,
    )


def blocker_codes(err):
    return [b["code"] for b in err.value.blockers]


# -- 5. overlays and narration ranges -----------------------------------------------------------


def test_a_video_overlay_longer_than_its_media_is_blocked(tmp_path, media):
    files, _ = media
    e = edit(files, overlays=[{"asset_id": files["b.mov"], "start_seconds": 0, "end_seconds": 6}])
    with pytest.raises(PlanError) as err:
        plan_for(tmp_path, media, e)
    assert blocker_codes(err) == ["source_range"]


def test_an_image_overlay_of_any_length_is_fine(tmp_path, media):
    files, _ = media
    e = edit(
        files, overlays=[{"asset_id": files["card.png"], "start_seconds": 0, "end_seconds": 6}]
    )
    assert plan_for(tmp_path, media, e)["expected"]["clips"]["V2"] == 1


@pytest.mark.parametrize("end", [2.0, 1.0])
def test_narration_that_ends_at_or_before_its_start_is_blocked(tmp_path, media, end):
    files, _ = media
    e = edit(
        files,
        audio={
            "narration": {
                "segments": [{"asset_id": files["vo.wav"], "start_seconds": 2, "end_seconds": end}]
            }
        },
    )
    with pytest.raises(PlanError) as err:
        plan_for(tmp_path, media, e)
    assert blocker_codes(err) == ["narration_range"]


# -- 11. bad rates and negative source points are plan blockers ---------------------------------


@pytest.mark.parametrize("fps", ["29.97fps", "1/0", "abc", "1/x"])
def test_an_unreadable_rate_is_a_plan_error(tmp_path, media, fps):
    with pytest.raises(PlanError) as err:
        plan_for(tmp_path, media, sequence={**SEQ, "fps": fps})
    assert blocker_codes(err) == ["fps"]


@pytest.mark.parametrize("fps", ["29.97fps", "1/0", "abc"])
def test_parse_fps_raises_value_error_for_unreadable_rates(fps):
    with pytest.raises(ValueError):
        parse_fps(fps)


def test_a_negative_source_in_is_blocked(tmp_path, media):
    files, _ = media
    e = edit(files)
    e["cuts"][0]["in_seconds"] = -3.0
    with pytest.raises(PlanError) as err:
        plan_for(tmp_path, media, e)
    assert blocker_codes(err) == ["cut_range"]


# ---------------------------------------------------------------- verification


def receipts(plan):
    with open(plan["project_path"], "wb") as fh:
        fh.write(b"saved project")
    fps = parse_fps(plan["sequence"]["fps"])
    return {
        "pre_export_missing": {"missing": []},
        "export_result": {"job": 1, "offlineMedia": [], "result": {"frames": 0}, "warnings": []},
        "reopen_sequence": {
            "durationFrames": plan["expected"]["duration_frames"],
            "clips": dict(plan["expected"]["clips"]),
        },
        "reopen_missing": {"missing": []},
        "spot_frames": [
            {"seconds": float(frames_to_seconds(f, fps)), "ok": True}
            for f in plan["expected"]["spot_frames"]
        ],
        "project_sha256": hashlib.sha256(b"saved project").hexdigest(),
    }


def probe(plan):
    frames = plan["expected"]["duration_frames"]
    return {
        "streams": [
            {
                "codec_type": "video",
                "width": 1280,
                "height": 720,
                "avg_frame_rate": "24/1",
                "nb_frames": str(frames),
                "codec_name": "h264",
            },
            {"codec_type": "audio", "sample_rate": "48000", "channels": 2},
        ],
        "format": {"duration": str(frames / 24)},
    }


@pytest.fixture
def exported(tmp_path, media):
    plan = plan_for(tmp_path, media)
    (tmp_path / "proj" / "renders" / "final.mp4").write_bytes(b"\x00" * 128)
    return plan


def gate(result, name):
    return next(g for g in result["gates"] if g["gate"] == name)


def test_complete_evidence_verifies(exported):
    result = verify_export(exported, receipts(exported), probe=probe(exported))
    assert result["status"] == "verified", result["gates"]


# -- 3. media.findMissing receipts in an unrecognised shape -------------------------------------


@pytest.mark.parametrize(
    "shape",
    [
        {"items": [{"name": "vo.wav"}]},
        {"missingMedia": [{"name": "vo.wav"}]},
        "1 missing",
        {"missing": "vo.wav"},
        {"missing": None},
        7,
    ],
)
def test_an_unrecognised_missing_media_receipt_fails_before_export(exported, shape):
    r = receipts(exported)
    r["pre_export_missing"] = shape
    result = verify_export(exported, r, probe=probe(exported))
    assert gate(result, "pre_export_media")["status"] == "failed"


@pytest.mark.parametrize(
    "shape", [{"items": [{"name": "vo.wav"}]}, {"missingMedia": [1]}, "1 missing", {}]
)
def test_an_unrecognised_missing_media_receipt_fails_after_reopen(exported, shape):
    r = receipts(exported)
    r["reopen_missing"] = shape
    result = verify_export(exported, r, probe=probe(exported))
    assert gate(result, "reopen")["status"] == "failed"


def test_an_empty_list_receipt_still_passes(exported):
    r = receipts(exported)
    r["pre_export_missing"] = []
    r["reopen_missing"] = []
    assert verify_export(exported, r, probe=probe(exported))["status"] == "verified"


# -- 4. nested errors and unfinished jobs -------------------------------------------------------


@pytest.mark.parametrize(
    "result",
    [
        {"job": {"status": "failed", "offlineMedia": []}},
        {"job": {"status": "running", "offlineMedia": []}},
        {"job": {"status": "cancelled", "offlineMedia": []}},
        {"job": {"finished": False, "offlineMedia": []}},
        {"offlineMedia": [], "result": {"isError": True}},
        {"offlineMedia": [], "result": {"error": "encoder crashed"}},
        {"offlineMedia": [], "status": "error"},
    ],
)
def test_a_failed_or_unfinished_export_job_fails_even_with_a_file(exported, result):
    r = receipts(exported)
    r["export_result"] = result
    verdict = verify_export(exported, r, probe=probe(exported))
    assert gate(verdict, "export_result")["status"] == "failed"


@pytest.mark.parametrize(
    "result",
    [
        {"job": {"status": "completed", "finished": True, "offlineMedia": []}},
        {"job": {"status": "done", "offlineMedia": []}},
        {"job": 3, "offlineMedia": [], "result": {"frames": 96}},
    ],
)
def test_a_completed_export_job_passes(exported, result):
    r = receipts(exported)
    r["export_result"] = result
    verdict = verify_export(exported, r, probe=probe(exported))
    assert gate(verdict, "export_result")["status"] == "passed"


# -- 10. reopen clip counts and every spot frame ------------------------------------------------


def test_reopen_with_the_wrong_clip_count_fails(exported):
    r = receipts(exported)
    r["reopen_sequence"]["clips"] = {"V1": 1, "V2": 0}
    result = verify_export(exported, r, probe=probe(exported))
    assert gate(result, "reopen")["status"] == "failed"


@pytest.mark.parametrize(
    "shape,ok",
    [
        ({"tracks": [{"name": "V1", "clips": [{}, {}]}, {"name": "V2", "clips": []}]}, True),
        ({"tracks": [{"name": "V1", "clips": [{}]}]}, False),
        ({"videoTracks": [{"clips": [{}, {}]}]}, True),
        ({"videoTracks": [{"clips": [{}, {}]}, {"clips": [{}]}]}, False),
    ],
)
def test_reopen_reads_clip_counts_from_track_lists(exported, shape, ok):
    r = receipts(exported)
    r["reopen_sequence"] = {"durationFrames": exported["expected"]["duration_frames"], **shape}
    result = verify_export(exported, r, probe=probe(exported))
    assert gate(result, "reopen")["status"] == ("passed" if ok else "failed")


def test_reopen_without_clip_counts_passes_on_duration(exported):
    # The recorded FilmCraft sequence_inspect receipt (docs/evidence) has
    # durationFrames only; that must still verify.
    r = receipts(exported)
    del r["reopen_sequence"]["clips"]
    result = verify_export(exported, r, probe=probe(exported))
    assert gate(result, "reopen")["status"] == "passed"
    assert result["status"] == "verified"


def test_one_ok_spot_frame_is_not_every_planned_spot_frame(exported):
    r = receipts(exported)
    assert len(exported["expected"]["spot_frames"]) == 3
    r["spot_frames"] = r["spot_frames"][:1]
    result = verify_export(exported, r, probe=probe(exported))
    assert gate(result, "spot_frames")["status"] == "pending"
    assert result["status"] == "incomplete"


def test_a_spot_frame_that_failed_fails_the_gate(exported):
    r = receipts(exported)
    r["spot_frames"][1]["ok"] = False
    result = verify_export(exported, r, probe=probe(exported))
    assert gate(result, "spot_frames")["status"] == "failed"


# -- 11. digests are compared case-insensitively ------------------------------------------------


def test_an_uppercase_project_digest_is_the_same_digest(exported):
    r = receipts(exported)
    r["project_sha256"] = " " + r["project_sha256"].upper() + "\n"
    result = verify_export(exported, r, probe=probe(exported))
    assert gate(result, "freshness")["status"] == "passed"


def test_an_uppercase_artifact_digest_is_the_same_digest(tmp_path):
    from storytold_video.native import workspace as ws

    root = tmp_path / "ws"
    ws.init_workspace(root)
    out = root / "outputs" / "notes.bin"
    out.write_bytes(b"abc")
    digest = hashlib.sha256(b"abc").hexdigest()
    assert (
        ws.verify_artifact(root, "outputs/notes.bin", "bytes", digest.upper())["sha256"] == digest
    )
    with pytest.raises(ws.WorkspaceError, match="digest mismatch"):
        ws.verify_artifact(root, "outputs/notes.bin", "bytes", "")
