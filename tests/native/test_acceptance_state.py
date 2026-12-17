"""Acceptance scenarios for durable production state, budget and capability changes (§15).

Deterministic: temporary projects, fake CLIs, no network, no native app, no download.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from storytold_video.config_model import BudgetMode
from storytold_video.native.eligibility import native_status
from storytold_video.state.production_state import ProductionState, StateError
from storytold_video.tools.cost_tracker import BudgetExceededError, CostTracker
from storytold_video.tools.video.video_compose import app_binding, binding_drift
from tests.native.conftest import write_claude_config

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


def _inventory(servers):
    return {
        "version": "1.0",
        "kind": "host_capability_inventory",
        "captured_at": NOW.isoformat(),
        "host": "test",
        "servers": servers,
    }


def _file(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path


# -- Revised character or voice --------------------------------------------------------------


def test_revised_voice_invalidates_only_dependent_approvals_and_tasks(tmp_path):
    st = ProductionState(tmp_path)
    voice = st.register_asset(_file(tmp_path / "voice_v1.wav", b"v1"), kind="voice_sample")
    hero = st.register_asset(_file(tmp_path / "hero.png", b"hero"), kind="character")
    preview_ok = st.request_approval(
        "proposal", "narration-preview", summary="narration preview", scope={"assets": [voice]}
    )
    look_ok = st.request_approval(
        "proposal", "hero-look", summary="hero look", scope={"assets": [hero]}
    )
    for a in (preview_ok, look_ok):
        st.decide_approval(a, True)
    st.add_task(
        "narrate", kind="tts", title="narration", inputs=[voice], requires_approvals=[preview_ok]
    )
    st.add_task("mix", kind="audio_mix", title="mix", depends_on=["narrate"])
    st.add_task(
        "shots", kind="image", title="hero shots", inputs=[hero], requires_approvals=[look_ok]
    )
    for t in ("narrate", "mix", "shots"):
        st.start_attempt(t, owner="host")
        st.finish_attempt(t, "succeeded", outputs=[f"{t}.out"])

    voice2 = st.register_asset(
        _file(tmp_path / "voice_v2.wav", b"v2"),
        kind="voice_sample",
        supersedes=voice,
        reason="user re-recorded the sample",
    )

    d = st.read()
    assert d["tasks"]["narrate"]["status"] == "stale" and d["tasks"]["mix"]["status"] == "stale"
    assert d["tasks"]["narrate"]["inputs"] == [voice2]
    assert d["tasks"]["shots"]["status"] == "succeeded"  # unrelated work preserved
    assert d["approvals"][preview_ok]["status"] == "invalidated"
    assert d["approvals"][look_ok]["status"] == "approved"
    assert d["revisions"][-1]["invalidated"] == {
        "approvals": [preview_ok],
        "tasks": ["mix", "narrate"],
    }
    assert d["assets"][voice2]["revision"] == 2

    assert "narrate" not in st.ready()  # needs a fresh approval
    again = st.reapprove(preview_ok)
    assert st.read()["tasks"]["narrate"]["requires_approvals"] == [again]
    st.decide_approval(again, True)
    assert st.ready() == ["narrate"]  # mix waits for narrate


def test_revision_refuses_while_a_dependent_attempt_is_in_flight(tmp_path):
    st = ProductionState(tmp_path)
    voice = st.register_asset(_file(tmp_path / "v1.wav", b"1"), kind="voice_sample")
    st.add_task("narrate", kind="tts", title="n", inputs=[voice])
    st.start_attempt("narrate", owner="host")
    with pytest.raises(StateError, match="running or unreconciled"):
        st.register_asset(_file(tmp_path / "v2.wav", b"2"), kind="voice_sample", supersedes=voice)
    assert st.read()["assets"][voice]["superseded_by"] is None


# -- Crash after submission / ambiguous billable timeout ---------------------------------------


def test_crash_after_submission_becomes_unknown_and_keeps_the_reservation(tmp_path):
    ledger = tmp_path / "cost_log.json"
    costs = CostTracker(
        budget_total_usd=10, mode=BudgetMode.CAP, cost_log_path=ledger, single_action_approval_usd=5
    )
    costs.approve_tool("gen-video")
    entry = costs.estimate("gen-video", "image_to_video", 2.0)
    costs.reserve(entry)

    st = ProductionState(tmp_path)
    st.add_task(
        "shot1", kind="video", title="shot 1", budget_entry_id=entry, expected_outputs=["shot1.mp4"]
    )
    st.start_attempt("shot1", owner="host", invocation={"server": "gen-video", "request_id": "r-1"})
    # -- process dies here: no receipt --
    st2 = ProductionState(tmp_path)
    assert st2.recover_interrupted() == ["shot1"]
    with pytest.raises(StateError, match="unknown outcome"):
        st2.start_attempt("shot1", owner="host")  # no automatic duplicate request
    reopened = CostTracker(budget_total_usd=10, mode=BudgetMode.CAP, cost_log_path=ledger)
    assert reopened.budget_reserved_usd == pytest.approx(2.0)  # reservation held

    # the service later reports the job still running: stays unknown
    assert st2.reconcile("shot1", evidence={"native_job": {"state": "running"}}) == "unknown"
    out = _file(tmp_path / "shot1.mp4", b"video")
    assert st2.reconcile("shot1", evidence={"outputs": {str(out): None}}) == "succeeded"
    reopened.reconcile(entry, 2.0)
    assert reopened.budget_spent_usd == pytest.approx(2.0) and reopened.budget_reserved_usd == 0


# -- Concurrent tasks with budget ---------------------------------------------------------------


def test_concurrent_trackers_enforce_the_aggregate_limit(tmp_path):
    ledger = tmp_path / "cost_log.json"
    a = CostTracker(
        budget_total_usd=10,
        reserve_pct=0.1,
        mode=BudgetMode.CAP,
        cost_log_path=ledger,
        single_action_approval_usd=10,
    )
    a.approve_tool("gen")
    b = CostTracker(
        budget_total_usd=10,
        reserve_pct=0.1,
        mode=BudgetMode.CAP,
        cost_log_path=ledger,
        single_action_approval_usd=10,
    )
    ea = a.estimate("gen", "t2v", 6.0)
    eb = b.estimate("gen", "t2v", 6.0)  # b reloads: sees a's entry and approval
    a.reserve(ea)
    with pytest.raises(BudgetExceededError):
        b.reserve(eb)  # 6 + 6 > 9 usable, although b's own copy was stale
    saved = json.loads(ledger.read_text())
    assert {e["id"]: e["status"] for e in saved["entries"]} == {ea: "reserved", eb: "estimated"}


# -- MCP connection changes ---------------------------------------------------------------------


def test_connection_changes_reconsider_only_unfinished_tasks(tmp_path):
    st = ProductionState(tmp_path)
    need = [{"server": "gen-video", "tools": ["generate"]}]
    st.add_task("done", kind="video", title="done", requires_capabilities=need)
    st.add_task("todo", kind="video", title="todo", requires_capabilities=need)
    st.reconsider(_inventory([{"name": "gen-video", "status": "connected", "tools": ["generate"]}]))
    st.start_attempt("done", owner="host")
    st.finish_attempt("done", "succeeded", outputs=["a.mp4"])

    changed = st.reconsider(_inventory([{"name": "gen-video", "status": "failed"}]))
    d = st.read()
    assert changed == {"blocked": ["todo"], "unblocked": []}
    assert (
        d["tasks"]["done"]["status"] == "succeeded"
        and d["tasks"]["done"]["capability_blockers"] == []
    )
    assert st.ready() == []
    changed = st.reconsider(
        _inventory([{"name": "gen-video", "status": "connected", "tools": ["generate", "x"]}])
    )
    assert changed == {"blocked": [], "unblocked": ["todo"]} and st.ready() == ["todo"]


# -- Native schema/version/session changes ------------------------------------------------------


def test_plan_binding_detects_app_and_command_changes(fake_install, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    cmds = ["timeline.place", "file.exportMedia"]

    def row(version, commands, payload=None):
        film = fake_install.install("filmcraft", version, payload)
        write_claude_config(home, {"filmcraft": {"command": str(film), "args": ["mcp"]}})
        inv = _inventory(
            [
                {
                    "name": "filmcraft",
                    "status": "connected",
                    "tools": ["command_run"],
                    "native_commands": commands,
                    "reported_version": version,
                }
            ]
        )
        app = native_status(
            ["filmcraft"],
            inventory=inv,
            env={},
            cwd=tmp_path,
            home=home,
            catalog=fake_install.catalog(),
            now=NOW,
        )["apps"][0]
        return app_binding(app, inv)

    bound = row("0.21.1", cmds)
    assert bound["binary_sha256"] and bound["version"] == "0.21.1"
    assert binding_drift(bound, row("0.21.1", list(reversed(cmds))))["status"] == "unchanged"
    drift = binding_drift(bound, row("0.21.1", cmds + ["clip.newCommand"]))
    assert drift == {"status": "changed", "changed": ["commands_sha256"]}
    upgraded = binding_drift(bound, row("0.20.1", cmds))
    assert upgraded["status"] == "changed" and {"binary_sha256", "version"} <= set(
        upgraded["changed"]
    )
    assert binding_drift(None, bound)["status"] == "unbound"


def test_preflight_refuses_a_plan_made_against_another_filmcraft(monkeypatch, tmp_path):
    import storytold_video.native.eligibility as elig
    from storytold_video.tools.video.video_compose import VideoCompose

    inv = _inventory(
        [
            {
                "name": "filmcraft",
                "status": "connected",
                "tools": ["command_run", "media_import"],
                "native_commands": ["timeline.place"],
                "reported_version": "0.21.1",
            }
        ]
    )
    app = {
        "app": "filmcraft",
        "server": "filmcraft",
        "eligible": True,
        "blockers": [],
        "observations": {"executable": {"sha256": "b" * 64}, "version": {"value": "0.21.1"}},
    }
    monkeypatch.setattr(
        elig, "native_status", lambda apps, **kw: {"apps": [app], "eligible": ["filmcraft"]}
    )
    plan = {
        "required": {"tools": ["command_run"], "commands": ["timeline.place"]},
        "bound_to": {**app_binding(app, inv), "binary_sha256": "a" * 64, "version": "0.20.1"},
    }

    result = VideoCompose().execute({"operation": "preflight", "plan": plan, "inventory": inv})
    assert result.success and result.data["ready"] is False
    assert result.data["blockers"][0]["code"] == "plan_binding_changed"
    assert set(result.data["plan_binding"]["changed"]) == {"binary_sha256", "version"}

    plan["bound_to"] = app_binding(app, inv)
    assert (
        VideoCompose()
        .execute({"operation": "preflight", "plan": plan, "inventory": inv})
        .data["ready"]
        is True
    )
