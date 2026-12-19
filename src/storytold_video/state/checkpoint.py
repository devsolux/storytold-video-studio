"""Checkpoint writer/reader for pipeline state persistence.

Each stage writes a checkpoint after completion. The orchestrator uses
checkpoints to resume pipelines and to present state at human checkpoints.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import jsonschema

from storytold_video.schemas.artifacts import ARTIFACT_NAMES, validate_artifact

# All known stages across all pipelines (used only for artifact name lookup).
ALL_KNOWN_STAGES = frozenset(
    [
        "research",
        "proposal",
        "idea",
        "script",
        "scene_plan",
        "assets",
        "edit",
        "compose",
        "publish",
    ]
)

# Stage order of the general pipeline (artifact lookup and tests). Per-pipeline
# stage lists come from get_pipeline_stages(pipeline_type).
STAGES = [
    "research",
    "proposal",
    "idea",
    "script",
    "scene_plan",
    "assets",
    "edit",
    "compose",
    "publish",
]

CANONICAL_STAGE_ARTIFACTS = {
    "research": "research_brief",
    "proposal": "proposal_packet",
    "idea": "brief",
    "script": "script",
    "scene_plan": "scene_plan",
    "assets": "asset_manifest",
    "edit": "edit_decisions",
    "compose": "render_report",
    "publish": "publish_log",
}

# Additional artifacts that may be produced alongside canonical ones.
# These are not stage-defining but are required by governance contracts.
SUPPLEMENTARY_ARTIFACTS = {
    "source_media_review",  # Required before first planning stage when user media exists
    "final_review",  # Required by compose stage before presenting to user
    "video_analysis_brief",  # Reference-video grounding artifact carried alongside stages
    "remake_plan",  # Opt-in remake: moments of the reference carried into each stage
}


def get_pipeline_stages(pipeline_type: str | None) -> list[str]:
    """Return the ordered stage list for a specific pipeline.

    Falls back to STAGES (deterministic canonical order) when pipeline_type
    is not provided or the manifest cannot be loaded.

    Previous versions used a set intersection here, which produced
    nondeterministic ordering. The fallback now uses a stable list.
    """
    if pipeline_type is None:
        # Deterministic canonical fallback — sorted to ensure stable ordering
        import logging

        logging.getLogger(__name__).warning(
            "get_pipeline_stages called without pipeline_type — "
            "using canonical fallback order. Pass pipeline_type for correctness."
        )
        return list(STAGES)

    try:
        from storytold_video.pipeline_loader import get_stage_order, load_pipeline_readonly

        manifest = load_pipeline_readonly(pipeline_type)
        return get_stage_order(manifest)
    except (FileNotFoundError, Exception):
        # Graceful fallback: return all known stages in canonical order
        return list(STAGES)


from storytold_video.paths import SCHEMAS_DIR  # noqa: E402

CHECKPOINT_SCHEMA_PATH = SCHEMAS_DIR / "checkpoints" / "checkpoint.schema.json"

# Canonical project root. Checkpoints, artifacts, and the project marker all
# live under PROJECTS_DIR/<project_id>/ — this is the location the Backlot
# board watches. Callers may still pass a different pipeline_dir (tests do),
# but production runs should use the default.
from storytold_video.paths import PROJECTS_DIR  # noqa: E402  (single source of truth)

PROJECT_MARKER_FILENAME = "project.json"
HISTORY_DIRNAME = "history"


class CheckpointValidationError(ValueError):
    """Raised when a checkpoint or its canonical artifacts are invalid."""


try:  # POSIX advisory lock, as in production_state; elsewhere writes are atomic only
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None  # type: ignore[assignment]

# One folder name under the projects root: no separators, no "..", not absolute.
_PROJECT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def validate_project_id(project_id: str) -> str:
    """Return ``project_id`` when it names one folder inside the projects root."""
    if (
        not isinstance(project_id, str)
        or not _PROJECT_ID.fullmatch(project_id)
        or ".." in project_id
    ):
        raise CheckpointValidationError(
            f"Invalid project_id {project_id!r}: use one folder name of letters, digits, "
            "'-', '_' and '.' (kebab-case from the title, e.g. 'hidden-math-of-nature')."
        )
    return project_id


def _write_json_atomic(path: Path, data: Any) -> None:
    """Write ``path`` through a temp file and ``os.replace``: readers never see half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _validate_style_playbook(style_playbook: str | None) -> None:
    """Fail closed when a checkpoint names a visual identity that cannot load."""

    if style_playbook is None:
        return
    try:
        from storytold_video.playbooks.playbook_loader import list_playbooks, load_playbook

        load_playbook(style_playbook)
    except Exception as exc:
        try:
            available = list_playbooks()
        except Exception:
            available = []
        raise CheckpointValidationError(
            f"Unknown or invalid style_playbook {style_playbook!r}. "
            f"Available playbooks: {available}. Underlying error: {exc}"
        ) from exc


@lru_cache(maxsize=1)
def _load_checkpoint_schema() -> dict[str, Any]:
    with open(CHECKPOINT_SCHEMA_PATH, encoding="utf-8") as f:
        return json.load(f)


def _validate_artifacts_for_stage(
    stage: str,
    status: str,
    artifacts: dict[str, Any],
) -> None:
    # Valid stages come from the pipeline manifest (get_pipeline_stages), which
    # can declare stages beyond the 9 canonical ones (e.g. character-animation's
    # `character_design`/`rig_plan`, screen-demo's `real_capture`). Those have no
    # canonical artifact, so look it up defensively — a missing entry means the
    # stage simply has no required artifact, not a crash.
    required_artifact = CANONICAL_STAGE_ARTIFACTS.get(stage)
    if (
        required_artifact is not None
        and status in {"completed", "awaiting_human"}
        and required_artifact not in artifacts
    ):
        raise CheckpointValidationError(
            f"Stage {stage!r} with status {status!r} must include "
            f"canonical artifact {required_artifact!r}"
        )

    # The proposal packet's schema keeps render_runtime optional while its
    # approval is pending, then requires it for approved packets. A proposal
    # checkpoint can only complete after the human approval gate, so keep the
    # checkpoint state and the embedded approval decision in sync as well.
    if stage == "proposal" and status == "completed":
        proposal = artifacts.get("proposal_packet")
        approval = proposal.get("approval") if isinstance(proposal, dict) else None
        approval_status = approval.get("status") if isinstance(approval, dict) else None
        if approval_status not in {"approved", "approved_with_changes"}:
            raise CheckpointValidationError(
                "A completed proposal checkpoint must include a proposal_packet "
                "with approval.status 'approved' or 'approved_with_changes'"
            )

    for artifact_name, artifact_data in artifacts.items():
        if artifact_name not in ARTIFACT_NAMES:
            continue
        if not isinstance(artifact_data, dict):
            raise CheckpointValidationError(
                f"Artifact {artifact_name!r} must be a JSON object matching its schema"
            )
        try:
            validate_artifact(artifact_name, artifact_data)
        except Exception as exc:
            raise CheckpointValidationError(
                f"Artifact {artifact_name!r} failed schema validation: {exc}"
            ) from exc


def validate_checkpoint(checkpoint: dict[str, Any]) -> None:
    """Validate checkpoint structure and canonical artifact payloads.

    Uses pipeline_type (if present) to resolve the valid stage list.
    Falls back to ALL_KNOWN_STAGES when pipeline_type is absent.
    """
    stage = checkpoint.get("stage")
    status = checkpoint.get("status")
    artifacts = checkpoint.get("artifacts")
    pipeline_type = checkpoint.get("pipeline_type")

    valid_stages = set(get_pipeline_stages(pipeline_type)) if pipeline_type else ALL_KNOWN_STAGES

    if not isinstance(stage, str) or stage not in valid_stages:
        raise CheckpointValidationError(
            f"Invalid stage: {stage!r} for pipeline {pipeline_type!r}. "
            f"Valid stages: {sorted(valid_stages)}"
        )
    if not isinstance(status, str):
        raise CheckpointValidationError(f"Invalid status: {status!r}")
    if not isinstance(artifacts, dict):
        raise CheckpointValidationError("Checkpoint artifacts must be a dictionary")

    _validate_artifacts_for_stage(stage, status, artifacts)

    try:
        jsonschema.validate(instance=checkpoint, schema=_load_checkpoint_schema())
    except jsonschema.ValidationError as exc:
        raise CheckpointValidationError(
            f"Checkpoint failed schema validation: {exc.message}"
        ) from exc


def _checkpoint_path(pipeline_dir: Path, project_id: str, stage: str) -> Path:
    return pipeline_dir / validate_project_id(project_id) / f"checkpoint_{stage}.json"


def init_project(
    project_id: str,
    *,
    title: str,
    pipeline_type: str,
    pipeline_dir: Path | None = None,
    style_playbook: str | None = None,
    series: str | None = None,
) -> Path:
    """Initialize a project workspace with the canonical layout + marker file.

    Creates projects/<project_id>/ with the standard subdirectories and writes
    project.json — the marker the Backlot board uses to render a project's
    identity and stage rail before the first checkpoint exists.

    ``series`` optionally groups several projects (episodes of one show) into
    a single section of the Backlot library. Projects stay flat on disk.

    Idempotent: re-running preserves the original created_at and merges fields.
    Returns the project directory.
    """
    validate_project_id(project_id)
    _validate_style_playbook(style_playbook)
    base = pipeline_dir or PROJECTS_DIR
    project_dir = base / project_id
    for sub in (
        "artifacts",
        "assets/images",
        "assets/video",
        "assets/audio",
        "assets/music",
        "renders",
    ):
        (project_dir / sub).mkdir(parents=True, exist_ok=True)

    marker_path = project_dir / PROJECT_MARKER_FILENAME
    marker: dict[str, Any] = {}
    if marker_path.exists():
        try:
            with open(marker_path, encoding="utf-8") as f:
                marker = json.load(f)
        except (json.JSONDecodeError, OSError):
            marker = {}

    marker.setdefault("version", "1.0")
    marker.setdefault("created_at", datetime.now(UTC).isoformat())
    marker["project_id"] = project_id
    marker["title"] = title
    marker["pipeline_type"] = pipeline_type
    if style_playbook is not None:
        marker["style_playbook"] = style_playbook
    if series is not None:
        marker["series"] = series

    _write_json_atomic(marker_path, marker)

    return project_dir


def _stage_requires_approval(pipeline_type: str | None, stage: str) -> bool | None:
    """Read human_approval_default for a stage from its pipeline manifest.

    Returns None when the stage isn't declared in the manifest or no
    pipeline_type was given — the caller then falls back to the value the
    agent passed in.

    A *provided but unknown* pipeline_type raises: a typo must not silently
    disable gate enforcement (fail-closed, not fail-open). Other manifest
    load failures are logged and fall back — a corrupt manifest shouldn't
    strand an otherwise-valid run, but the degradation must be visible.
    """
    if not pipeline_type or pipeline_type == "unknown":
        return None
    from storytold_video.pipeline_loader import (
        get_stage_human_approval_default,
        load_pipeline_readonly,
    )

    try:
        manifest = load_pipeline_readonly(pipeline_type)
    except FileNotFoundError:
        raise CheckpointValidationError(
            f"Unknown pipeline_type {pipeline_type!r} — cannot resolve gate "
            f"policy for stage {stage!r}. Check the spelling against "
            f"src/storytold_video/resources/pipelines/*.yaml."
        ) from None
    except Exception as exc:
        import logging

        logging.getLogger(__name__).warning(
            "Gate policy unavailable for pipeline %r (%s) — falling back to "
            "the caller's human_approval_required flag.",
            pipeline_type,
            exc,
        )
        return None
    return get_stage_human_approval_default(manifest, stage)


def _enforce_stage_prerequisites(
    pipeline_dir: Path,
    project_id: str,
    pipeline_type: str | None,
    stage: str,
    status: str,
) -> None:
    """Require completed, approved predecessors before advancing a stage.

    ``in_progress`` and failure heartbeats remain writable so an operator can
    inspect or resume a broken run. Only lifecycle advancement
    (``awaiting_human``/``completed``) is gated.
    """

    if status not in {"awaiting_human", "completed"}:
        return
    if not pipeline_type or pipeline_type == "unknown":
        return

    stages = get_pipeline_stages(pipeline_type)
    if stage not in stages:
        return

    incomplete: list[str] = []
    unapproved: list[str] = []
    for predecessor in stages[: stages.index(stage)]:
        path = _checkpoint_path(pipeline_dir, project_id, predecessor)
        if not path.exists():
            incomplete.append(predecessor)
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                checkpoint = json.load(handle)
            validate_checkpoint(checkpoint)
        except (OSError, json.JSONDecodeError, CheckpointValidationError):
            incomplete.append(predecessor)
            continue
        if (
            checkpoint.get("project_id") != project_id
            or checkpoint.get("pipeline_type") != pipeline_type
            or checkpoint.get("stage") != predecessor
        ):
            incomplete.append(predecessor)
            continue
        if checkpoint.get("status") != "completed":
            incomplete.append(predecessor)
            continue
        if _stage_requires_approval(pipeline_type, predecessor) and not checkpoint.get(
            "human_approved"
        ):
            unapproved.append(predecessor)

    if incomplete or unapproved:
        details = []
        if incomplete:
            details.append(f"incomplete or missing: {incomplete}")
        if unapproved:
            details.append(f"completed without required approval: {unapproved}")
        raise CheckpointValidationError(
            f"PREREQUISITE VIOLATION: stage {stage!r} cannot advance; "
            + "; ".join(details)
            + f". Pipeline order: {stages}."
        )


def _remake_context(
    pipeline_dir: Path,
    project_id: str,
    pipeline_type: str | None,
    stage: str,
    artifacts: dict[str, Any],
) -> dict[str, Any]:
    """Artifacts a remake plan's links resolve against: earlier checkpoints, then this one.

    The reference brief may also live in the project's artifacts folder (or at the plan's
    ``reference.brief_path``), and the compose stage adds the composition plan's timeline.
    """
    project_dir = pipeline_dir / project_id
    context: dict[str, Any] = {"project_dir": str(project_dir)}
    stages = get_pipeline_stages(pipeline_type) if pipeline_type else list(STAGES)
    for predecessor in stages[: stages.index(stage)] if stage in stages else []:
        path = _checkpoint_path(pipeline_dir, project_id, predecessor)
        try:
            with open(path, encoding="utf-8") as handle:
                previous = json.load(handle)
        except (OSError, json.JSONDecodeError):
            continue
        for name, value in (previous.get("artifacts") or {}).items():
            if isinstance(value, dict):
                context[name] = value
    for name, value in artifacts.items():
        if isinstance(value, dict):
            context[name] = value
    plan = artifacts.get("remake_plan") or {}
    if "video_analysis_brief" not in context:
        relative = (plan.get("reference") or {}).get("brief_path")
        for candidate in ([project_dir / relative] if relative else []) + [
            project_dir / "artifacts" / "video_analysis_brief.json"
        ]:
            try:
                resolved = candidate.resolve()
                if project_dir.resolve() not in resolved.parents or not resolved.is_file():
                    continue
                with open(resolved, encoding="utf-8") as handle:
                    context["video_analysis_brief"] = json.load(handle)
                break
            except (OSError, json.JSONDecodeError):
                continue
    composition = project_dir / "renders" / "native_composition_plan.json"
    if stage in {"compose", "publish"} and composition.is_file():
        try:
            with open(composition, encoding="utf-8") as handle:
                timeline = json.load(handle).get("timeline")
            if isinstance(timeline, dict):
                context["timeline"] = timeline
        except (OSError, json.JSONDecodeError, AttributeError):
            pass
    return context


def _enforce_remake_plan(
    pipeline_dir: Path,
    project_id: str,
    pipeline_type: str | None,
    stage: str,
    status: str,
    artifacts: dict[str, Any],
) -> None:
    """A checkpoint that carries a remake plan must satisfy the links due at its stage."""
    plan = artifacts.get("remake_plan")
    if not isinstance(plan, dict) or status not in {"awaiting_human", "completed"}:
        return
    from storytold_video.planning.remake_plan import check_remake_plan, remake_stage

    due = remake_stage(stage)
    result = check_remake_plan(
        plan,
        stage=due,
        context=_remake_context(pipeline_dir, project_id, pipeline_type, stage, artifacts),
        require_pass=status == "completed" and due == "compose",
    )
    if result["errors"]:
        raise CheckpointValidationError(
            f"REMAKE PLAN ({due or 'structure'}): "
            + "; ".join(
                e["message"] + (f" Repair: {e['repair']}" if e.get("repair") else "")
                for e in result["errors"]
            )
        )


def _archive_superseded_checkpoint(path: Path, stage: str) -> None:
    """Copy an existing checkpoint into history/ before it is overwritten.

    Preserves the full run record: stage re-runs (script v1 → v2) and gate
    transitions (awaiting_human → completed) remain reconstructable. Repeated
    in_progress refreshes are NOT archived — they are partial-progress
    heartbeats, not versions.

    Archiving is best-effort and must never crash a checkpoint write: the
    Backlot watcher may hold the file open (Windows denies renames of open
    files), so we copy rather than move, and swallow archival I/O failures.
    """
    if not path.exists():
        return
    try:
        with open(path, encoding="utf-8") as f:
            existing = json.load(f)
    except (json.JSONDecodeError, OSError):
        existing = {}
    if existing.get("status") == "in_progress":
        return

    try:
        import shutil

        stamp = str(existing.get("timestamp", ""))
        safe_stamp = "".join(c for c in stamp if c.isalnum()) or f"{path.stat().st_mtime_ns}"
        history_dir = path.parent / HISTORY_DIRNAME
        history_dir.mkdir(parents=True, exist_ok=True)
        target = history_dir / f"checkpoint_{stage}_{safe_stamp}.json"
        if target.exists():
            target = history_dir / f"checkpoint_{stage}_{safe_stamp}_{path.stat().st_mtime_ns}.json"
        shutil.copyfile(path, target)
    except OSError:
        import logging

        logging.getLogger(__name__).warning(
            "Could not archive superseded checkpoint %s to history/", path
        )


def _decision_log_path(pipeline_dir: Path, project_id: str) -> Path:
    return pipeline_dir / project_id / "decision_log.json"


def _merge_decision_log(pipeline_dir: Path, project_id: str, new_log: dict[str, Any]) -> None:
    """Append new decisions to the project-level decision log.

    Each stage may produce decisions. This function merges them into a
    single cumulative file so reviewers and the bench can inspect the
    full audit trail.
    """
    path = _decision_log_path(pipeline_dir, project_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Read-merge-write under a lock, so two writers cannot drop each other's decisions.
    with open(path.with_name(f".{path.name}.lock"), "a+", encoding="utf-8") as lock:
        if fcntl:
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            if path.exists():
                with open(path, encoding="utf-8") as f:
                    existing = json.load(f)
            else:
                existing = {
                    "version": "1.0",
                    "project_id": project_id,
                    "decisions": [],
                }

            existing_ids = {d["decision_id"] for d in existing.get("decisions", [])}
            for decision in new_log.get("decisions", []):
                if decision.get("decision_id") not in existing_ids:
                    existing["decisions"].append(decision)

            _write_json_atomic(path, existing)
        finally:
            if fcntl:
                fcntl.flock(lock, fcntl.LOCK_UN)


def write_checkpoint(
    pipeline_dir: Path,
    project_id: str,
    stage: str,
    status: str,
    artifacts: dict[str, Any],
    *,
    pipeline_type: str | None = None,
    style_playbook: str | None = None,
    checkpoint_policy: str = "guided",
    human_approval_required: bool = False,
    human_approved: bool = False,
    review: dict | None = None,
    cost_snapshot: dict | None = None,
    error: str | None = None,
    metadata: dict | None = None,
) -> Path:
    """Write a checkpoint file for a pipeline stage."""
    # Backfill identity fields from the project marker so omitted kwargs
    # cannot bypass either gate enforcement or style validation, and refuse a
    # pipeline_type that contradicts it ("unknown" included): the marker's
    # pipeline decides which stages are gated.
    validate_project_id(project_id)
    marker = None
    marker_path = pipeline_dir / project_id / PROJECT_MARKER_FILENAME
    if marker_path.exists():
        try:
            with open(marker_path, encoding="utf-8") as f:
                marker = json.load(f)
        except (json.JSONDecodeError, OSError, UnicodeError) as exc:
            raise CheckpointValidationError(
                f"Project marker {marker_path} is unreadable ({exc}); its pipeline_type "
                "decides the approval gates. Re-run init_project for this project."
            ) from None
        if not isinstance(marker, dict):
            raise CheckpointValidationError(f"Project marker {marker_path} is not a JSON object.")
    if isinstance(marker, dict):
        marked = marker.get("pipeline_type")
        if marked and marked != "unknown" and pipeline_type and pipeline_type != marked:
            raise CheckpointValidationError(
                f"pipeline_type {pipeline_type!r} does not match the project's "
                f"{marked!r} (project.json). Pass {marked!r}, or re-run init_project to "
                "change the project's pipeline."
            )
        if not pipeline_type and marked:
            pipeline_type = marked
        if not style_playbook and marker.get("style_playbook"):
            style_playbook = marker["style_playbook"]
    _validate_style_playbook(style_playbook)

    valid_stages = set(get_pipeline_stages(pipeline_type)) if pipeline_type else ALL_KNOWN_STAGES
    if stage not in valid_stages:
        raise ValueError(
            f"Invalid stage: {stage!r} for pipeline {pipeline_type!r}. "
            f"Valid stages: {sorted(valid_stages)}"
        )

    # --- Gate enforcement (GI-4) ---
    # The pipeline manifest is the binding source of truth for whether a stage
    # gates on human approval; a caller may gate MORE strictly (e.g. a
    # manual_all checkpoint policy) but never less. A gated stage can only be
    # written "completed" with explicit evidence of approval
    # (human_approved=True). Skipping a gate is a hard error.
    #
    # Enforcement happens at write time only: a checkpoint already on disk is
    # read as it is, so an in-flight project keeps resuming.
    manifest_gate = _stage_requires_approval(pipeline_type, stage)
    manual_all = checkpoint_policy == "manual_all"
    gated = bool(manifest_gate) or human_approval_required or manual_all
    if gated:
        human_approval_required = True
        if status == "completed" and not human_approved:
            if manifest_gate:
                gate_source = f"human_approval_default: true in the {pipeline_type!r} manifest"
            elif manual_all:
                gate_source = "checkpoint_policy='manual_all' gates every stage"
            else:
                gate_source = "human_approval_required=True was passed by the caller"
            raise CheckpointValidationError(
                f"GATE VIOLATION: stage {stage!r} requires human approval "
                f"({gate_source}) but status='completed' was written without "
                f"human_approved=True. Correct protocol: write "
                f"status='awaiting_human', present the artifact summary to the "
                f"user, END YOUR TURN, and only after the user approves "
                f"re-write with status='completed', human_approved=True."
            )

    _enforce_stage_prerequisites(
        pipeline_dir,
        project_id,
        pipeline_type,
        stage,
        status,
    )

    checkpoint = {
        "version": "1.0",
        "project_id": project_id,
        "pipeline_type": pipeline_type or "unknown",
        "stage": stage,
        "status": status,
        "timestamp": datetime.now(UTC).isoformat(),
        "checkpoint_policy": checkpoint_policy,
        "human_approval_required": human_approval_required,
        "human_approved": human_approved,
        "artifacts": artifacts,
    }
    if style_playbook is not None:
        checkpoint["style_playbook"] = style_playbook
    if review is not None:
        checkpoint["review"] = review
    if cost_snapshot is not None:
        checkpoint["cost_snapshot"] = cost_snapshot
    if error is not None:
        checkpoint["error"] = error
    if metadata is not None:
        checkpoint["metadata"] = metadata

    # Merge decision_log: if this checkpoint carries new decisions,
    # append them to the project-level decision log file, then write the
    # reference back into relevant artifacts so downstream consumers can find it.
    if "decision_log" in artifacts and isinstance(artifacts["decision_log"], dict):
        log_ref = str(_decision_log_path(pipeline_dir, project_id))

        # Write decision_log_ref into proposal_packet and render_report
        # artifacts if they are present in this checkpoint.
        for artifact_key in ("proposal_packet", "render_report"):
            if artifact_key in artifacts and isinstance(artifacts[artifact_key], dict):
                plan_or_top = artifacts[artifact_key]
                # proposal_packet stores it under production_plan
                if artifact_key == "proposal_packet":
                    plan = plan_or_top.get("production_plan")
                    if isinstance(plan, dict):
                        plan["decision_log_ref"] = log_ref
                else:
                    plan_or_top["decision_log_ref"] = log_ref

    validate_checkpoint(checkpoint)

    # Every runtime value a checkpoint writes must be 'native' (FilmCraft).
    from storytold_video.native.runtime_policy import UnsupportedRuntimeError, require_native

    try:
        require_native(artifacts)
    except UnsupportedRuntimeError as exc:
        raise CheckpointValidationError(str(exc)) from exc

    _enforce_remake_plan(pipeline_dir, project_id, pipeline_type, stage, status, artifacts)

    # Reject invalid stage/artifact payloads before persisting their decisions.
    if "decision_log" in artifacts and isinstance(artifacts["decision_log"], dict):
        _merge_decision_log(pipeline_dir, project_id, artifacts["decision_log"])

    path = _checkpoint_path(pipeline_dir, project_id, stage)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Serialize to a temp file first so a mid-write failure (disk full,
    # unserializable metadata) can never leave the stage with a truncated
    # current checkpoint; then archive the superseded file and swap in the
    # new one atomically.
    tmp_path = path.with_suffix(".json.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(checkpoint, f, indent=2)
    # Preserve run history: a superseded completed/awaiting_human checkpoint
    # is copied to history/ (stage versioning, gate audit trail, replay).
    _archive_superseded_checkpoint(path, stage)
    import os

    os.replace(tmp_path, path)

    return path


def read_checkpoint(pipeline_dir: Path, project_id: str, stage: str) -> dict[str, Any] | None:
    """Read a checkpoint file. Returns None if not found."""
    path = _checkpoint_path(pipeline_dir, project_id, stage)
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        checkpoint = json.load(f)
    validate_checkpoint(checkpoint)
    return checkpoint


def get_latest_checkpoint(pipeline_dir: Path, project_id: str) -> dict[str, Any] | None:
    """Find the most recent checkpoint for a project (by file mtime)."""
    project_dir = pipeline_dir / project_id
    if not project_dir.exists():
        return None

    checkpoints = sorted(
        project_dir.glob("checkpoint_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not checkpoints:
        return None

    with open(checkpoints[0], encoding="utf-8") as f:
        checkpoint = json.load(f)
    validate_checkpoint(checkpoint)
    return checkpoint


def get_completed_stages(
    pipeline_dir: Path, project_id: str, pipeline_type: str | None = None
) -> list[str]:
    """Return list of stages that have a completed checkpoint.

    When pipeline_type is provided, only checks stages defined in that
    pipeline's manifest and requires their recorded pipeline_type to match —
    preventing false positives from a previous pipeline's shared stages.
    """
    stages_to_check = get_pipeline_stages(pipeline_type)
    completed = []
    for stage in stages_to_check:
        cp = read_checkpoint(pipeline_dir, project_id, stage)
        if (
            cp
            and cp.get("status") == "completed"
            and (pipeline_type is None or cp.get("pipeline_type") == pipeline_type)
        ):
            completed.append(stage)
    return completed


def get_next_stage(
    pipeline_dir: Path, project_id: str, pipeline_type: str | None = None
) -> str | None:
    """Determine the next stage to run based on completed checkpoints.

    Uses pipeline-specific stage order so that pipelines with different
    stage sequences (e.g. cinematic vs explainer) progress correctly.
    """
    stages = get_pipeline_stages(pipeline_type) if pipeline_type else STAGES
    completed = set(get_completed_stages(pipeline_dir, project_id, pipeline_type))
    for stage in stages:
        if stage not in completed:
            return stage
    return None
