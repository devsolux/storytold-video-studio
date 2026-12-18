"""Retrying failed tasks, reconciling against declared outputs, and asset identity."""

import pytest

from storytold_video.state.production_state import ProductionState, StateError


def test_a_failed_task_can_be_retried(tmp_path):
    st = ProductionState(tmp_path)
    st.add_task("gen", kind="image", title="gen")
    st.start_attempt("gen", owner="host")
    st.finish_attempt("gen", "failed", error="provider 500")
    assert st.ready() == ["gen"]
    assert st.start_attempt("gen", owner="host") == 2


@pytest.mark.parametrize("status", ["succeeded", "cancelled"])
def test_succeeded_and_cancelled_tasks_stay_closed(tmp_path, status):
    st = ProductionState(tmp_path)
    st.add_task("gen", kind="image", title="gen")
    if status == "succeeded":
        st.start_attempt("gen", owner="host")
        st.finish_attempt("gen", "succeeded")
    else:
        st.cancel("gen", "not needed")
    with pytest.raises(StateError, match=status):
        st.start_attempt("gen", owner="host")


def _unknown_task(st, expected):
    st.add_task("mix", kind="audio", title="mix", expected_outputs=expected)
    st.start_attempt("mix", owner="host")
    st.finish_attempt("mix", "unknown")


def test_reconcile_needs_evidence_for_every_declared_output(tmp_path):
    st = ProductionState(tmp_path)
    _unknown_task(st, ["a.mp4", "b.wav"])
    (tmp_path / "a.mp4").write_bytes(b"a")
    (tmp_path / "b.wav").write_bytes(b"b")
    partial = {"outputs": {str(tmp_path / "a.mp4"): None}}
    assert st.reconcile("mix", evidence=partial) == "unknown"
    full = {"outputs": {str(tmp_path / "a.mp4"): None, "b.wav": None}}
    assert st.reconcile("mix", evidence=full) == "succeeded"


def test_identical_bytes_at_two_paths_are_two_assets(tmp_path):
    st = ProductionState(tmp_path)
    (tmp_path / "x.png").write_bytes(b"same")
    (tmp_path / "y.png").write_bytes(b"same")
    x = st.register_asset(tmp_path / "x.png", kind="image")
    y = st.register_asset(tmp_path / "y.png", kind="image")
    assets = st.read()["assets"]
    assert x != y
    assert assets[x]["path"].endswith("x.png")
    assert assets[y]["path"].endswith("y.png")
    assert st.register_asset(tmp_path / "x.png", kind="image") == x


def test_reverting_to_earlier_bytes_is_a_new_revision(tmp_path):
    st = ProductionState(tmp_path)
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"v1")
    v1 = st.register_asset(shot, kind="image")
    shot.write_bytes(b"v2")
    v2 = st.register_asset(shot, kind="image", supersedes=v1)
    st.add_task("edit", kind="edit", title="edit", inputs=[v2])
    st.start_attempt("edit", owner="host")
    st.finish_attempt("edit", "succeeded")

    shot.write_bytes(b"v1")
    v3 = st.register_asset(shot, kind="image", supersedes=v2, reason="revert")
    data = st.read()
    assert v3 not in (v1, v2)
    assert data["assets"][v2]["superseded_by"] == v3
    assert data["assets"][v3]["revision"] == 3
    assert data["assets"][v1]["revision"] == 1  # history row kept
    assert data["tasks"]["edit"]["status"] == "stale"
