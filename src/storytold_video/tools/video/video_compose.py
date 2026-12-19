"""Native composition: FilmCraft owns the editable timeline and the final export.

It never renders. It plans and judges:

- ``preflight``      passive native status of FilmCraft (and SoundCraft when it owns
                     the mix): registration, reviewed binary, launch rules, roots,
                     host-reported connection, live command list.
- ``plan``           approved ``edit_decisions`` -> ``native_composition_plan.json``:
                     ordered FilmCraft calls with exact integer-frame timing that the
                     AI host executes through its own direct FilmCraft connection.
- ``verify``         the host's verbatim receipts + the exported file -> deterministic
                     gates (offline-media placeholders, probe, reopen, freshness),
                     then the post-render self-review (final_review) and a render_report.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from storytold_video.native import runtime_policy
from storytold_video.native.filmcraft import COMMAND_EVIDENCE, PlanError, build_plan, verify_export
from storytold_video.review.final_review import FinalReviewMixin
from storytold_video.tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    RetryPolicy,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)

DEFAULT_SEQUENCE = {"width": 1920, "height": 1080, "fps": 30, "sample_rate": 48000}


def _load(value: Any) -> Any:
    if (
        isinstance(value, (str, os.PathLike))
        and str(value).endswith(".json")
        and Path(value).is_file()
    ):
        return json.loads(Path(value).read_text(encoding="utf-8"))
    return value


def _write(path: Path, data: dict[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return str(path)


def _inventory(inputs: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """The host inventory (object or path), validated; an invalid one is an error, never guessed."""
    from storytold_video.native.inventory import validate_inventory

    if inputs.get("inventory") is None:
        return None, None
    try:
        inventory = _load(inputs["inventory"])
        if not isinstance(inventory, dict):
            raise ValueError("expected a capability_inventory object or the path of its .json file")
        validate_inventory(inventory)
    except Exception as exc:  # noqa: BLE001 - report, never guess
        return None, f"Invalid capability inventory: {exc}"
    return inventory, None


def app_binding(app_row: dict[str, Any], inventory: dict[str, Any] | None) -> dict[str, Any]:
    """What a plan was made against: binary identity, reviewed version, live server and command set."""
    from storytold_video.native import inventory as inv

    obs = app_row.get("observations", {})
    live = inv.server(inventory, app_row.get("server") or "") if app_row.get("server") else None
    commands = sorted((live or {}).get("native_commands", []))
    return {
        "app": app_row.get("app"),
        "server": app_row.get("server"),
        "binary_sha256": (obs.get("executable") or {}).get("sha256"),
        "version": (obs.get("version") or {}).get("value"),
        "reported_version": (live or {}).get("reported_version"),
        "commands_sha256": hashlib.sha256("\n".join(commands).encode()).hexdigest()
        if commands
        else None,
    }


def binding_drift(bound: dict[str, Any] | None, current: dict[str, Any]) -> dict[str, Any]:
    """Compare a plan's binding with the app as it is now (version change, restart onto another
    binary, command-schema drift). Unknown on either side is not treated as unchanged."""
    if not bound:
        return {
            "status": "unbound",
            "changed": [],
            "note": "plan was made without an inventory; it cannot detect app changes",
        }
    changed = [
        k
        for k in ("server", "binary_sha256", "version", "reported_version", "commands_sha256")
        if bound.get(k) != current.get(k)
    ]
    return {"status": "changed" if changed else "unchanged", "changed": changed}


def _remake_inputs(
    inputs: dict[str, Any], project_dir: Path
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """The remake plan and the reference observations, from the inputs or the project.

    A project without a remake plan is not a remake: nothing changes for it.
    """
    artifacts = project_dir / "artifacts"
    plan = _load(inputs.get("remake_plan"))
    if plan is None and (artifacts / "remake_plan.json").is_file():
        plan = _load(str(artifacts / "remake_plan.json"))
    if not isinstance(plan, dict):
        return None, None
    brief = _load(inputs.get("video_analysis_brief"))
    if brief is None and (artifacts / "video_analysis_brief.json").is_file():
        brief = _load(str(artifacts / "video_analysis_brief.json"))
    observations = brief.get("observations") if isinstance(brief, dict) else None
    return plan, observations if isinstance(observations, dict) else None


def resolve_sequence(inputs: dict[str, Any], edit: dict[str, Any]) -> dict[str, Any]:
    """Explicit ``sequence`` > named media ``profile`` > edit metadata > 1080p30."""
    seq = dict(DEFAULT_SEQUENCE)
    meta = (edit or {}).get("metadata") or {}
    for key in ("width", "height", "fps", "sample_rate"):
        if meta.get(key):
            seq[key] = meta[key]
    profile = inputs.get("profile") or meta.get("profile")
    if profile:
        from storytold_video.native.media_profiles import get_profile

        p = get_profile(profile)
        seq.update(width=p.width, height=p.height, fps=p.fps)
    seq.update({k: v for k, v in (inputs.get("sequence") or {}).items() if v is not None})
    return seq


def creative_gates(
    edit: dict[str, Any],
    scene_plan: list[dict] | None,
    asset_manifest: dict[str, Any] | None = None,
) -> tuple[list[str], list[str]]:
    """Delivery promise and slideshow risk, checked before any plan is made."""
    blocks: list[str] = []
    warnings: list[str] = []
    cuts = edit.get("cuts") or []
    promise = (edit.get("metadata") or {}).get("delivery_promise") or edit.get("delivery_promise")
    if promise:
        from storytold_video.review.delivery_promise import DeliveryPromise

        assets = (asset_manifest or {}).get("assets") if isinstance(asset_manifest, dict) else None
        result = DeliveryPromise.from_dict(promise).validate_cuts(cuts, assets)
        blocks += (
            [f"Delivery promise violation: {v}" for v in result.get("violations", [])]
            if not result["valid"]
            else []
        )
    else:
        warnings.append("No delivery_promise in edit_decisions; promise validation skipped")
    family = edit.get("renderer_family")
    if not family:
        blocks.append(
            "renderer_family is missing: it is locked at proposal and must be carried into the edit"
        )
    scenes = scene_plan or [
        {
            "type": c.get("type", ""),
            "description": c.get("reason", ""),
            "shot_language": c.get("shot_language", {}),
            "shot_intent": c.get("shot_intent"),
            "narrative_role": c.get("narrative_role"),
            "information_role": c.get("information_role"),
            "hero_moment": c.get("hero_moment", False),
        }
        for c in cuts
    ]
    if scenes:
        from storytold_video.review.slideshow_risk import score_slideshow_risk

        risk = score_slideshow_risk(scenes, edit, family, edit.get("render_runtime"))
        if risk["verdict"] == "fail":
            blocks.append(
                f"Slideshow risk {risk['average']:.1f}/5.0 (fail): revise the scene plan before composing"
            )
        elif risk["verdict"] == "revise":
            warnings.append(
                f"Slideshow risk {risk['average']:.1f}/5.0 (revise): consider more scene variety"
            )
    return blocks, warnings


class VideoCompose(FinalReviewMixin, BaseTool):
    name = "video_compose"
    version = "2.0.0"
    tier = ToolTier.CORE
    capability = "video_post"
    provider = "filmcraft"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC
    runtime = ToolRuntime.LOCAL

    dependencies = ["binary:ffprobe"]
    install_instructions = (
        "FilmCraft does the editing and export through the host's direct MCP connection "
        "(see native_app_status). ffprobe is needed only to verify exports: brew install ffmpeg"
    )
    agent_skills = ["native-filmcraft"]
    capabilities = ["native_preflight", "native_composition_plan", "native_export_verification"]
    best_for = [
        "turning an approved edit into an editable FilmCraft timeline and verified export",
        "checking that an export is real (no offline-media placeholders) and matches the plan",
    ]
    not_good_for = ["rendering by itself: the host executes the plan through FilmCraft"]

    input_schema = {
        "type": "object",
        "required": ["operation"],
        "properties": {
            "operation": {"type": "string", "enum": ["preflight", "plan", "verify"]},
            "project_dir": {
                "type": "string",
                "description": "projects/<id>; plans, receipts and renders live here",
            },
            "edit_decisions": {"type": ["object", "string"]},
            "asset_manifest": {"type": ["object", "string"]},
            "proposal_packet": {"type": ["object", "string"]},
            "scene_plan": {"type": "array"},
            "sequence": {
                "type": "object",
                "description": "{width, height, fps, sample_rate}; overrides profile",
            },
            "profile": {
                "type": "string",
                "description": "src/storytold_video/native/media_profiles name",
            },
            "audio_mix_owner": {
                "type": "string",
                "enum": ["filmcraft", "soundcraft"],
                "default": "filmcraft",
            },
            "audio_mix_path": {
                "type": "string",
                "description": "verified SoundCraft mix export (soundcraft owner)",
            },
            "export_name": {"type": "string", "default": "final.mp4"},
            "export_overrides": {
                "type": "object",
                "description": "extra file.exportMedia params (format, crf, ...)",
            },
            "inventory": {
                "type": ["object", "string"],
                "description": "host capability_inventory (or its path)",
            },
            "plan": {
                "type": ["object", "string"],
                "description": "native_composition_plan (or its path) for verify",
            },
            "receipts": {
                "type": ["object", "string"],
                "description": "verbatim FilmCraft results for verify",
            },
            "narration_transcript_path": {"type": "string"},
            "script_path": {"type": "string"},
            "script_text": {"type": "string"},
            "remake_plan": {
                "type": ["object", "string"],
                "description": "remake_plan (or its path; default project_dir/artifacts/remake_plan.json): "
                "plan blocks a timeline that breaks a promised moment, verify checks the moments",
            },
            "video_analysis_brief": {
                "type": ["object", "string"],
                "description": "the reference's analysis brief with observations (or its path; "
                "default project_dir/artifacts/video_analysis_brief.json)",
            },
            "remake_inspections": {
                "type": ["array", "string"],
                "description": "verify: what the agent saw at each planned frame and audio window, "
                "and its judgement per moment, each with phase and export_sha256",
            },
            "remake_phase": {
                "type": "string",
                "enum": ["final", "sample"],
                "default": "final",
                "description": "sample evidence is kept apart and never counts for the final export",
            },
        },
    }
    resource_profile = ResourceProfile(
        cpu_cores=1, ram_mb=256, vram_mb=0, disk_mb=10, network_required=False
    )
    retry_policy = RetryPolicy(max_retries=0, retryable_errors=[])
    idempotency_key_fields = ["operation", "edit_decisions", "asset_manifest", "sequence"]
    side_effects = ["writes plan, verification and report JSON under project_dir/renders"]
    user_visible_verification = [
        "Open the saved FilmCraft project and the export; look at the spot frames"
    ]

    def get_status(self) -> ToolStatus:
        return (
            ToolStatus.AVAILABLE
        )  # planning is pure Python; FilmCraft readiness is reported by preflight

    def get_info(self) -> dict[str, Any]:
        info = super().get_info()
        info["render_engines"] = {
            "native": {
                "app": "filmcraft",
                "available": None,
                "note": "readiness comes from native_app_status / preflight",
            }
        }
        info["command_evidence"] = COMMAND_EVIDENCE
        return info

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        op = inputs.get("operation")
        handler = {"preflight": self._preflight, "plan": self._plan, "verify": self._verify}.get(op)
        if handler is None:
            return ToolResult(
                success=False, error=f"Unknown operation: {op} (use preflight, plan or verify)"
            )
        return handler(inputs)

    # ---- operations ----

    def _preflight(self, inputs: dict[str, Any]) -> ToolResult:
        from storytold_video.native.eligibility import native_status

        inventory, invalid = _inventory(inputs)
        if invalid:
            return ToolResult(success=False, error=invalid)
        plan = _load(inputs.get("plan"))
        mix_owner = inputs.get("audio_mix_owner") or (plan or {}).get("audio_mix_owner")
        apps = ["filmcraft"] + (["soundcraft"] if mix_owner == "soundcraft" else [])
        req = {
            "filmcraft": {
                "tools": (plan or {})
                .get("required", {})
                .get("tools", ["command_run", "media_import"]),
                "commands": (plan or {}).get("required", {}).get("commands", []),
            }
        }
        status = native_status(apps, inventory=inventory, requirements=req)
        ready = all(a["eligible"] for a in status["apps"])
        data: dict[str, Any] = {"ready": ready, **status}
        if plan:
            film = next(a for a in status["apps"] if a["app"] == "filmcraft")
            drift = binding_drift(plan.get("bound_to"), app_binding(film, inventory))
            data["plan_binding"] = drift
            if drift["status"] == "changed":
                # Only this plan is invalidated; verified exports and saved projects stay as they are.
                data["ready"] = False
                data["blockers"] = [
                    {
                        "code": "plan_binding_changed",
                        "message": "FilmCraft changed since planning ("
                        + ", ".join(drift["changed"])
                        + "). Re-run plan with a fresh inventory.",
                    }
                ]
        return ToolResult(success=True, data=data)

    def _plan(self, inputs: dict[str, Any]) -> ToolResult:
        edit = _load(inputs.get("edit_decisions"))
        if not isinstance(edit, dict):
            return ToolResult(success=False, error="edit_decisions is required")
        runtime = edit.get("render_runtime")
        if runtime is not None and not runtime_policy.is_native(runtime):
            return ToolResult(
                success=False,
                error=runtime_policy.UnsupportedRuntimeError(
                    "edit_decisions.render_runtime", runtime
                ).args[0],
                data={"blockers": [{"code": "unsupported_runtime"}]},
            )
        inventory, invalid = _inventory(inputs)
        if invalid:  # before anything is written
            return ToolResult(success=False, error=invalid)
        manifest = _load(inputs.get("asset_manifest"))
        blocks, warnings = creative_gates(edit, inputs.get("scene_plan"), manifest)
        if blocks:
            return ToolResult(
                success=False,
                error="Composition blocked: " + " | ".join(blocks),
                data={"blockers": blocks, "warnings": warnings},
            )
        project_dir = Path(inputs.get("project_dir") or ".").resolve()
        try:
            plan = build_plan(
                edit,
                manifest,
                project_dir=project_dir,
                sequence=resolve_sequence(inputs, edit),
                project_name=project_dir.name or "timeline",
                export_name=inputs.get("export_name", "final.mp4"),
                audio_mix_owner=inputs.get("audio_mix_owner", "filmcraft"),
                audio_mix_path=inputs.get("audio_mix_path"),
                export_overrides=inputs.get("export_overrides"),
            )
        except PlanError as exc:
            return ToolResult(success=False, error=str(exc), data={"blockers": exc.blockers})
        remake_plan, observations = _remake_inputs(inputs, project_dir)
        if remake_plan is not None:
            from storytold_video.planning.remake_plan import timeline_problems

            problems = timeline_problems(remake_plan, observations, plan["timeline"])
            broken = [p for p in problems if p["severity"] == "critical"]
            if broken:
                return ToolResult(
                    success=False,
                    error="Composition blocked: the timeline breaks promised remake moments: "
                    + " | ".join(p.get("repair") or p["message"] for p in broken),
                    data={"blockers": broken, "remake_problems": problems, "warnings": warnings},
                )
            warnings += [f"remake: {p['message']}" for p in problems if p["severity"] == "warning"]
        # Edit fields FilmCraft cannot express are reported for review, never silently dropped.
        plan["warnings"] = warnings + [f"not applied: {u}" for u in plan.get("unapplied", [])]
        plan["renderer_family"] = edit.get("renderer_family")
        if inventory:
            from storytold_video.native.eligibility import native_status

            film = native_status(["filmcraft"], inventory=inventory)["apps"][0]
            plan["bound_to"] = app_binding(film, inventory)
        plan_path = _write(project_dir / "renders" / "native_composition_plan.json", plan)
        return ToolResult(
            success=True,
            artifacts=[plan_path],
            data={
                "plan_path": plan_path,
                "plan_id": plan["plan_id"],
                "steps": len(plan["steps"]),
                "required": plan["required"],
                "sequence": plan["sequence"],
                "warnings": plan["warnings"],
                "unapplied": plan.get("unapplied", []),
                "next": "Run preflight with this plan and a fresh host inventory, then execute the steps in order "
                "through FilmCraft, recording each result verbatim; then call verify.",
            },
        )

    def _verify(self, inputs: dict[str, Any]) -> ToolResult:
        plan = _load(inputs.get("plan"))
        receipts = _load(inputs.get("receipts")) or {}
        if not isinstance(plan, dict):
            return ToolResult(
                success=False, error="plan (native_composition_plan or its path) is required"
            )
        result = verify_export(plan, receipts)
        project_dir = Path(inputs.get("project_dir") or Path(plan["export"]["path"]).parent.parent)
        renders = project_dir / "renders"
        ver_path = _write(renders / "native_export_verification.json", result)
        data: dict[str, Any] = {"verification": result, "verification_path": ver_path}
        if result["status"] == "failed":
            return ToolResult(
                success=False,
                data=data,
                error=(
                    "Export is not acceptable: "
                    + ", ".join(result["failed_gates"])
                    + ". A finished job or a non-empty file is not proof; fix the cause and export again."
                ),
            )
        if result["status"] != "verified":
            # Pending gates are not a finished export: no final review, no render_report.
            return ToolResult(
                success=False,
                data=data,
                error=(
                    "Export verification is incomplete; pending gates: "
                    + ", ".join(result["pending_gates"])
                    + ". Record the missing receipts verbatim and call verify again."
                ),
            )
        edit = _load(inputs.get("edit_decisions")) or {}
        out = Path(plan["export"]["path"])
        script_text = inputs.get("script_text") or self._read_text_file(inputs.get("script_path"))
        manifest = _load(inputs.get("asset_manifest"))
        if manifest is None and (project_dir / "artifacts" / "asset_manifest.json").is_file():
            manifest = _load(str(project_dir / "artifacts" / "asset_manifest.json"))
        remake = None
        remake_plan, observations = _remake_inputs(inputs, project_dir)
        if remake_plan is not None:
            from storytold_video.review import remake_review

            phase = inputs.get("remake_phase") or "final"
            if phase not in remake_review.PHASES:
                return ToolResult(success=False, data=data, error=f"remake_phase {phase!r}")
            inspections = _load(inputs.get("remake_inspections")) or []
            remake = remake_review.evaluate(
                remake_plan,
                observations=observations,
                timeline=plan.get("timeline"),
                export_sha256=result["output"].get("sha256"),
                duration_frames=result["output"].get("frames")
                or plan["sequence"]["duration_frames"],
                inspections=inspections if isinstance(inspections, list) else [],
                phase=phase,
            )
            name = "remake_review.json" if phase == "final" else "remake_review_sample.json"
            remake = remake_review.record(renders / name, remake)
            data.update(remake_review=remake, remake_review_path=str(renders / name))
        review = self._run_final_review(
            out,
            edit_decisions=edit,
            asset_manifest=manifest if isinstance(manifest, dict) else None,
            project_dir=project_dir,
            proposal_packet=_load(inputs.get("proposal_packet")),
            narration_transcript_path=inputs.get("narration_transcript_path"),
            script_text=script_text,
            remake=remake,
        )
        review_path = _write(renders / "final_review.json", review)
        o = result["output"]
        report = {
            "version": "1.0",
            "render_runtime": runtime_policy.NATIVE,
            "outputs": [
                {
                    "path": str(out),
                    "format": out.suffix.lstrip(".") or "mp4",
                    "codec": o.get("video_codec") or "",
                    "resolution": f"{o.get('width')}x{o.get('height')}",
                    "fps": float(eval_fps(o.get("fps"))),
                    "duration_seconds": float(o.get("duration_seconds") or 0),
                    "file_size_bytes": out.stat().st_size if out.is_file() else 0,
                }
            ],
            "verification_notes": [
                f"{g['gate']}: {g['status']} - {g['detail']}" for g in result["gates"]
            ],
            "warnings": list(plan.get("warnings", [])),
            "final_review_ref": review_path,
            "native": {
                "plan_id": plan["plan_id"],
                "plan_path": str(renders / "native_composition_plan.json"),
                "project_path": plan["project_path"],
                "project_sha256": result["native_project"]["sha256"],
                "export_sha256": o.get("sha256"),
                "verification_status": result["status"],
                "failed_gates": result["failed_gates"],
                "pending_gates": result["pending_gates"],
                "verification_path": ver_path,
            },
        }
        if plan.get("renderer_family"):
            report["render_grammar"] = plan["renderer_family"]
        from storytold_video.schemas.artifacts import validate_artifact

        validate_artifact("render_report", report)
        report_path = _write(renders / "render_report.json", report)
        data.update(
            final_review=review,
            final_review_path=review_path,
            render_report=report,
            render_report_path=report_path,
        )
        return ToolResult(
            success=True, artifacts=[str(out), plan["project_path"], report_path], data=data
        )


def eval_fps(label: Any) -> float:
    from fractions import Fraction

    try:
        return float(Fraction(str(label))) if label else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0
