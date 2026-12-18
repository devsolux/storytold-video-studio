"""Gate enforcement cannot be bypassed through pipeline_type, the marker or project_id."""

import json
import threading

import pytest

from storytold_video.pipeline_loader import load_pipeline
from storytold_video.state.checkpoint import (
    CANONICAL_STAGE_ARTIFACTS,
    PROJECT_MARKER_FILENAME,
    CheckpointValidationError,
    _merge_decision_log,
    init_project,
    read_checkpoint,
    write_checkpoint,
)
from tests.contracts.test_phase0_contracts import sample_artifact


def _research(tmp_path, project_id="smoke", **kwargs):
    name = CANONICAL_STAGE_ARTIFACTS["research"]
    return write_checkpoint(
        tmp_path, project_id, "research", "completed", {name: sample_artifact(name)}, **kwargs
    )


@pytest.fixture
def smoke(tmp_path):
    init_project("smoke", title="Smoke", pipeline_type="framework-smoke", pipeline_dir=tmp_path)
    return tmp_path


def test_omitted_pipeline_type_uses_the_marker_gate(smoke):
    with pytest.raises(CheckpointValidationError, match="GATE VIOLATION"):
        _research(smoke)


@pytest.mark.parametrize("pipeline_type", ["unknown", "cinematic"])
def test_a_pipeline_type_contradicting_the_marker_is_refused(smoke, pipeline_type):
    with pytest.raises(CheckpointValidationError, match="does not match"):
        _research(smoke, pipeline_type=pipeline_type)
    assert read_checkpoint(smoke, "smoke", "research") is None


def test_a_path_is_not_a_pipeline_name(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_pipeline("../config")
    with pytest.raises(CheckpointValidationError, match="Unknown pipeline_type"):
        _research(tmp_path, project_id="loose", pipeline_type="../config")


def test_an_unreadable_marker_fails_closed(smoke):
    (smoke / "smoke" / PROJECT_MARKER_FILENAME).write_text('{"pipeline_ty', encoding="utf-8")
    with pytest.raises(CheckpointValidationError, match="unreadable"):
        _research(smoke, human_approved=True)


def test_manual_all_gates_every_stage(tmp_path):
    with pytest.raises(CheckpointValidationError, match="manual_all"):
        _research(tmp_path, project_id="loose", checkpoint_policy="manual_all")


@pytest.mark.parametrize("project_id", ["../escaped", "/tmp/abs", "a/b", "..", "", ".hidden"])
def test_project_ids_stay_inside_the_projects_root(tmp_path, project_id):
    root = tmp_path / "projects"
    root.mkdir()
    with pytest.raises(CheckpointValidationError, match="Invalid project_id"):
        init_project(project_id, title="X", pipeline_type="framework-smoke", pipeline_dir=root)
    with pytest.raises(CheckpointValidationError, match="Invalid project_id"):
        _research(root, project_id=project_id, human_approved=True)
    assert list(tmp_path.iterdir()) == [root]
    assert list(root.iterdir()) == []


def test_concurrent_decision_merges_keep_every_decision(tmp_path):
    (tmp_path / "p").mkdir()

    def merge(i):
        _merge_decision_log(tmp_path, "p", {"decisions": [{"decision_id": f"d{i}"}]})

    threads = [threading.Thread(target=merge, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    data = json.loads((tmp_path / "p" / "decision_log.json").read_text(encoding="utf-8"))
    assert sorted(d["decision_id"] for d in data["decisions"]) == sorted(f"d{i}" for i in range(20))
