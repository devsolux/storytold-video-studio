"""Enforce the native composition-runtime contract.

- Every artifact writes ``render_runtime: "native"``: FilmCraft owns the editable
  timeline and the final export; other native apps hand files to it.
- The artifact schemas accept only ``native``, and a checkpoint write carrying
  anything else is refused (src/storytold_video/native/runtime_policy.py, enforced by
  src/storytold_video/state/checkpoint.write_checkpoint).

Two layers are checked. The code layer must hold. The instruction layer
(pipeline planning and compose skills, docs/AGENT_GUIDE.md, the reviewer) must tell
a fresh-session agent the same thing: every composing pipeline's planning and
compose skills teach render_runtime 'native' (FilmCraft).

See:
- docs/AGENT_GUIDE.md -> "Composition Runtime Is Native (HARD RULE)"
- docs/CAPABILITY_MATRIX.md
- skills/meta/reviewer.md -> render_runtime_selection finding
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import jsonschema
import pytest
import yaml

from storytold_video.native.runtime_policy import (
    NATIVE,
    UnsupportedRuntimeError,
    is_native,
    require_native,
    runtime_fields,
)
from storytold_video.paths import SCHEMAS_DIR
from storytold_video.schemas.artifacts import validate_artifact
from storytold_video.state.checkpoint import (
    CheckpointValidationError,
    read_checkpoint,
    write_checkpoint,
)

ROOT = Path(__file__).resolve().parent.parent.parent
PIPELINE_DIR = ROOT / "src/storytold_video/resources/pipelines"
SKILLS_DIR = ROOT / "skills"

OTHER_RUNTIMES = ("other", "external", "")


# ---------------------------------------------------------------------------
# Code layer
# ---------------------------------------------------------------------------


def test_native_is_the_only_runtime():
    assert NATIVE == "native"
    assert is_native("native") and is_native("NATIVE")
    for value in (*OTHER_RUNTIMES, None, 1):
        assert not is_native(value)


def _artifacts_with(runtime: str) -> dict[str, Any]:
    return {
        "proposal_packet": {"production_plan": {"render_runtime": runtime}},
        "edit_decisions": {"render_runtime": runtime},
        "final_review": {"promise_preservation": {"render_runtime_used": runtime}},
        "render_report": {"render_runtime": runtime},
    }


def test_every_runtime_field_is_guarded():
    """Each artifact that records a runtime is checked on write, not just the edit."""
    fields = [where for where, _ in runtime_fields(_artifacts_with("native"))]
    assert fields == [
        "proposal_packet.production_plan.render_runtime",
        "edit_decisions.render_runtime",
        "final_review.promise_preservation.render_runtime_used",
        "render_report.render_runtime",
    ]
    require_native(_artifacts_with("native"))
    for runtime in OTHER_RUNTIMES:
        for where, payload in [
            (
                "proposal_packet.production_plan.render_runtime",
                {"proposal_packet": {"production_plan": {"render_runtime": runtime}}},
            ),
            ("edit_decisions.render_runtime", {"edit_decisions": {"render_runtime": runtime}}),
            (
                "final_review.promise_preservation.render_runtime_used",
                {"final_review": {"promise_preservation": {"render_runtime_used": runtime}}},
            ),
            ("render_report.render_runtime", {"render_report": {"render_runtime": runtime}}),
        ]:
            with pytest.raises(UnsupportedRuntimeError) as exc:
                require_native(payload)
            assert exc.value.where == where and exc.value.value == runtime
            assert "render_runtime 'native'" in str(exc.value)


@pytest.mark.parametrize(
    "artifact", ["edit_decisions", "proposal_packet", "final_review", "render_report"]
)
def test_schemas_accept_only_native(artifact):
    schema = json.loads(
        (SCHEMAS_DIR / "artifacts" / f"{artifact}.schema.json").read_text(encoding="utf-8")
    )
    if artifact == "proposal_packet":
        prop = schema["properties"]["production_plan"]["properties"]["render_runtime"]
    elif artifact == "final_review":
        prop = schema["properties"]["checks"]["properties"]["promise_preservation"]["properties"][
            "render_runtime_used"
        ]
    else:
        prop = schema["properties"]["render_runtime"]
    assert prop["enum"] == ["native"]


def test_edit_decisions_validate_only_with_native():
    edit = {
        "version": "1.0",
        "cuts": [{"id": "c1", "source": "a.mp4", "in_seconds": 0, "out_seconds": 1}],
    }
    validate_artifact("edit_decisions", {**edit, "render_runtime": "native"})
    for runtime in OTHER_RUNTIMES:
        with pytest.raises(jsonschema.ValidationError):
            validate_artifact("edit_decisions", {**edit, "render_runtime": runtime})


def test_checkpoint_with_another_runtime_is_never_written(tmp_path):
    """A checkpoint on disk reads back as it is; writing a non-native runtime is
    refused and leaves the file untouched."""
    edit = {
        "version": "1.0",
        "render_runtime": "native",
        "cuts": [{"id": "c1", "source": "a.mp4", "in_seconds": 0, "out_seconds": 1}],
    }
    path = write_checkpoint(tmp_path, "proj", "edit", "in_progress", {"edit_decisions": edit})
    before = path.read_bytes()
    assert (
        read_checkpoint(tmp_path, "proj", "edit")["artifacts"]["edit_decisions"]["render_runtime"]
        == "native"
    )

    with pytest.raises(CheckpointValidationError):
        write_checkpoint(
            tmp_path,
            "proj",
            "edit",
            "in_progress",
            {"edit_decisions": {**edit, "render_runtime": "other"}},
        )
    assert path.read_bytes() == before


# ---------------------------------------------------------------------------
# Instruction layer
# ---------------------------------------------------------------------------


def _planning_stages(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Return every 'proposal' or 'idea' stage (a pipeline may have one or both)."""
    return [s for s in manifest.get("stages", []) if s.get("name") in {"proposal", "idea"}]


def _load_manifest(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _load_skill(skill_ref: str) -> str:
    candidate = SKILLS_DIR / f"{skill_ref}.md"
    assert candidate.is_file(), (
        f"Manifest references skill {skill_ref!r} but {candidate} does not exist."
    )
    return candidate.read_text(encoding="utf-8")


def _teaches_native_contract(body: str) -> bool:
    """A skill teaches the contract when it names the field and the native timeline owner."""
    return "render_runtime" in body and "FilmCraft" in body


ALL_MANIFESTS = sorted(PIPELINE_DIR.glob("*.yaml"))
assert ALL_MANIFESTS, "No pipeline manifests found"

# Test-only pipelines that don't compose final video go on this list with
# an explicit reason. Everything else is required to follow the contract.
_EXCLUDED_PIPELINES = {
    "framework-smoke": "minimal 2-stage smoke test, no compose stage",
}


def _pipelines() -> list[Any]:
    out = []
    for path in ALL_MANIFESTS:
        if path.stem in _EXCLUDED_PIPELINES:
            continue
        out.append(pytest.param(path, id=path.stem))
    return out


@pytest.mark.parametrize("manifest_path", _pipelines())
def test_planning_skill_teaches_native_runtime(manifest_path: Path):
    """Every pipeline that reaches compose must tell the planning agent that
    render_runtime is native (FilmCraft)."""
    manifest = _load_manifest(manifest_path)
    planning = _planning_stages(manifest)
    assert planning, (
        f"Pipeline {manifest_path.stem} has no 'proposal' or 'idea' stage. "
        f"Add one, or add this pipeline to _EXCLUDED_PIPELINES with a reason."
    )
    covered = [
        s["skill"]
        for s in planning
        if s.get("skill") and _teaches_native_contract(_load_skill(s["skill"]))
    ]
    assert covered, (
        f"Pipeline {manifest_path.stem}: no planning-stage skill names render_runtime and FilmCraft. "
        f"A fresh-session agent would not know composition is native-only."
    )


@pytest.mark.parametrize("manifest_path", _pipelines())
def test_compose_skill_routes_to_filmcraft(manifest_path: Path):
    """The compose-director must route by render_runtime to the native FilmCraft loop."""
    manifest = _load_manifest(manifest_path)
    compose_stage = next(
        (s for s in manifest.get("stages", []) if s.get("name") == "compose"), None
    )
    if compose_stage is None:
        pytest.skip(f"{manifest_path.stem} has no 'compose' stage")
    skill_ref = compose_stage.get("skill")
    assert skill_ref, f"{manifest_path.stem} compose stage has no skill reference"
    assert _teaches_native_contract(_load_skill(skill_ref)), (
        f"{skill_ref} must mention render_runtime and FilmCraft."
    )


def test_agent_guide_carries_native_hard_rule():
    """The top-level agent contract must carry the native-runtime HARD RULE and
    forbid silent routing, so every fresh-session agent reads it first."""
    guide = (ROOT / "docs/AGENT_GUIDE.md").read_text(encoding="utf-8")
    assert "Composition Runtime Is Native" in guide
    assert "HARD RULE" in guide
    assert 'render_runtime: "native"' in guide or "`render_runtime` is **`native`**" in guide
    assert "silently" in guide.lower()


def test_reviewer_has_critical_finding_for_single_option_runtime():
    """A render_runtime_selection decision must list every option weighed; the
    reviewer meta-skill treats a single option as CRITICAL, otherwise the
    governance rule has no teeth at review time."""
    body = (SKILLS_DIR / "meta" / "reviewer.md").read_text(encoding="utf-8")
    assert "render_runtime_selection" in body
    assert re.search(r"render_runtime_selection.{0,800}(CRITICAL|critical)", body, re.DOTALL), (
        "Reviewer skill doesn't flag single-option render_runtime_selection as CRITICAL."
    )
