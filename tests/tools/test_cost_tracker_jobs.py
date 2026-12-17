"""Asynchronous hosted jobs: a submitted job is recorded, found again and never refunded."""

from __future__ import annotations

import json

import pytest

from storytold_video.config_model import BudgetMode
from storytold_video.schemas.artifacts import validate_artifact
from storytold_video.tools.cost_tracker import CostTracker

TOOL = "mcp__muapi__muapi_video_generate"


def _tracker(path=None) -> CostTracker:
    return CostTracker(
        budget_total_usd=10.0,
        mode=BudgetMode.OBSERVE,
        require_approval_for_new_paid_tool=False,
        cost_log_path=path,
    )


def _submitted(tracker: CostTracker, job_id: str = "req-123", tool: str = TOOL) -> str:
    entry_id = tracker.estimate(tool, "image_to_video", 0.4)
    tracker.reserve(entry_id)
    tracker.record_job(entry_id, job_id)
    return entry_id


def test_submitted_job_survives_a_restart_until_reconciled(tmp_path):
    path = tmp_path / "cost_log.json"
    entry_id = _submitted(_tracker(path))

    restarted = _tracker(path)
    pending = restarted.pending_jobs()
    assert [(e["id"], e["provider_job_id"]) for e in pending] == [(entry_id, "req-123")]

    restarted.reconcile(entry_id, 0.35)
    assert restarted.pending_jobs() == []
    assert restarted.entries[0]["provider_job_id"] == "req-123"


def test_pending_jobs_filters_by_tool_and_skips_entries_without_a_job():
    tracker = _tracker()
    video = _submitted(tracker, "req-video")
    _submitted(tracker, "req-music", tool="mcp__muapi__muapi_audio_create")
    not_submitted = tracker.estimate(TOOL, "text_to_video", 0.3)
    tracker.reserve(not_submitted)

    assert [e["id"] for e in tracker.pending_jobs(TOOL)] == [video]
    assert len(tracker.pending_jobs()) == 2


def test_pending_jobs_returns_copies():
    tracker = _tracker()
    _submitted(tracker)
    tracker.pending_jobs()[0]["provider_job_id"] = "changed"
    assert tracker.entries[0]["provider_job_id"] == "req-123"


def test_job_is_recorded_only_on_a_reserved_entry():
    tracker = _tracker()
    entry_id = tracker.estimate(TOOL, "image_to_video", 0.4)
    with pytest.raises(ValueError, match="expected 'reserved'"):
        tracker.record_job(entry_id, "req-1")

    tracker.reserve(entry_id)
    tracker.reconcile(entry_id, 0.4)
    with pytest.raises(ValueError, match="expected 'reserved'"):
        tracker.record_job(entry_id, "req-1")


@pytest.mark.parametrize("job_id", ["", "   ", None])
def test_empty_job_id_is_rejected(job_id):
    tracker = _tracker()
    entry_id = tracker.estimate(TOOL, "image_to_video", 0.4)
    tracker.reserve(entry_id)
    with pytest.raises(ValueError, match="non-empty"):
        tracker.record_job(entry_id, job_id)


def test_recording_the_same_job_again_is_harmless_but_a_second_job_is_refused():
    tracker = _tracker()
    entry_id = _submitted(tracker)
    tracker.record_job(entry_id, "req-123")
    with pytest.raises(ValueError, match="already records job 'req-123'"):
        tracker.record_job(entry_id, "req-999")


def test_submitted_job_cannot_be_refunded_but_can_be_reconciled_as_failed():
    tracker = _tracker()
    entry_id = _submitted(tracker)
    with pytest.raises(ValueError, match="reconcile it with the actual charge"):
        tracker.refund(entry_id)

    tracker.reconcile(entry_id, 0.0, success=False)
    assert tracker.entries[0]["status"] == "failed"
    assert tracker.pending_jobs() == []


def test_reservation_without_a_job_can_still_be_refunded():
    tracker = _tracker()
    entry_id = tracker.estimate(TOOL, "image_to_video", 0.4)
    tracker.reserve(entry_id)
    tracker.refund(entry_id)
    assert tracker.entries[0]["status"] == "refunded"


def test_cost_log_written_by_the_tracker_matches_its_schema(tmp_path):
    path = tmp_path / "cost_log.json"
    tracker = CostTracker(
        budget_total_usd=1.0,
        reserve_pct=0.0,
        single_action_approval_usd=99.0,
        mode=BudgetMode.WARN,
        cost_log_path=path,
    )
    tracker.approve_tool(TOOL)
    over_budget = tracker.estimate(TOOL, "image_to_video", 2.0)
    tracker.reserve(over_budget)
    tracker.record_job(over_budget, "req-1")
    done = tracker.estimate(TOOL, "text_to_video", 0.0)
    tracker.reserve(done)
    tracker.reconcile(done, 0.0)

    log = json.loads(path.read_text())
    assert log["approved_tools"] == [TOOL]
    assert log["entries"][0]["budget_warning"] is True
    validate_artifact("cost_log", log)


def test_asset_manifest_records_the_hosted_job_and_output_url():
    validate_artifact(
        "asset_manifest",
        {
            "version": "1.0",
            "assets": [
                {
                    "id": "scene-2-clip",
                    "type": "video",
                    "path": "assets/video/scene-2-clip.mp4",
                    "source_tool": TOOL,
                    "scene_id": "scene-2",
                    "provider": "muapi",
                    "model": "veo3.1",
                    "provider_job_id": "req-123",
                    "original_url": "https://cdn.muapi.ai/outputs/clip.mp4",
                    "cost_usd": 0.35,
                }
            ],
        },
    )
