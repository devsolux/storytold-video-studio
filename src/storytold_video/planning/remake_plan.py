"""Remake plan checks: ids, links due at each stage, coverage, ordering and line fit.

A ``remake_plan`` (``schemas/artifacts/remake_plan.schema.json``) records what the user
wants done with the observed moments of a reference: preserve, adapt or omit each one.
Each stage adds the links that fall due and references ids that stage created:

========== =================================================================
proposal   moments -> observed events, intent, reason, approved omissions
script     ``script_section_ids`` (the original copy), visual action
scene_plan ``scene_ids``, timing ``anchors``, ``ordering``
assets     ``asset_ids`` (an empty list says "no asset: made in FilmCraft")
edit       ``bindings`` to cuts, overlays and sound effects
compose    the final review's remake findings for this plan
========== =================================================================

A link that is not due yet is never required (a proposal cannot require cut ids); one
given early is reported as unchecked. When a link is due it must exist and resolve, and
every required moment needs it unless the user approved its omission: an approved
omission is distinct from a missing implementation.

Everything here is deterministic and reads artifacts only. Creative choices, approvals
and the judgement of what is on screen stay with the agent and the user.
"""

from __future__ import annotations

import hashlib
import math
import re
from fractions import Fraction
from pathlib import Path
from typing import Any

from storytold_video.native.timeline import exact, seconds_to_frames
from storytold_video.planning.remake_timing import (
    TimingError,
    build_mapping,
    canonical_sha256,
    interval_seconds,
    map_events,
    observation_fps,
    resolve_moments,
)

STAGES = ("proposal", "script", "scene_plan", "assets", "edit", "compose")

# Pipeline stage -> the remake stage whose links are due once it advances.
STAGE_OF = {
    "proposal": "proposal",
    "script": "script",
    "scene_plan": "scene_plan",
    "assets": "assets",
    "edit": "edit",
    "compose": "compose",
    "publish": "compose",
}

# Moment field -> the stage that creates the ids it references.
LINK_STAGE = {
    "script_section_ids": "script",
    "scene_ids": "scene_plan",
    "asset_ids": "assets",
    "bindings": "edit",
}

# Fields that define the approved mapping; review findings bind to their hash.
MAPPING_FIELDS = (
    "reference",
    "inputs",
    "audio_design",
    "target",
    "anchors",
    "moments",
    "ordering",
    "exceptions",
)

DEFAULT_WORDS_PER_MINUTE = 150
MAX_CAPTION_CHARS_PER_SECOND = 17.0


class RemakePlanError(ValueError):
    """The plan breaks a rule that is due at this stage."""

    def __init__(self, errors: list[dict[str, Any]]) -> None:
        self.errors = errors
        super().__init__("; ".join(e["message"] for e in errors) or "invalid remake plan")


def remake_stage(stage: str) -> str | None:
    return STAGE_OF.get(stage)


def _due(stage: str | None, link_stage: str) -> bool:
    return stage is not None and STAGES.index(stage) >= STAGES.index(link_stage)


def mapping_sha256(plan: dict[str, Any]) -> str:
    """Hash of the approved mapping (intents, links, anchors, ordering), without notes."""
    data = {k: plan.get(k) for k in MAPPING_FIELDS}
    data["moments"] = [
        {k: v for k, v in m.items() if k != "issues"}
        for m in plan.get("moments") or []
        if isinstance(m, dict)
    ]
    return canonical_sha256(data)


def observations_from(context: dict[str, Any]) -> dict[str, Any] | None:
    brief = context.get("video_analysis_brief")
    if isinstance(brief, dict) and isinstance(brief.get("observations"), dict):
        return brief["observations"]
    obs = context.get("observations")
    return obs if isinstance(obs, dict) else None


def is_active(moment: dict[str, Any]) -> bool:
    """A moment that must appear in the output (anything not omitted)."""
    return moment.get("intent") != "omit"


def _duplicates(items: list[Any], key: str = "id") -> list[str]:
    seen: set[str] = set()
    dup: list[str] = []
    for item in items:
        value = item.get(key) if isinstance(item, dict) else None
        if value in seen and value not in dup:
            dup.append(value)
        seen.add(value)
    return dup


def _ordering_cycle(rules: list[dict[str, Any]]) -> list[str] | None:
    graph: dict[str, list[str]] = {}
    for rule in rules:
        graph.setdefault(rule["before"], []).append(rule["after"])
    state: dict[str, int] = {}
    path: list[str] = []

    def visit(node: str) -> list[str] | None:
        state[node] = 1
        path.append(node)
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1:
                return path[path.index(nxt) :] + [nxt]
            if state.get(nxt) is None:
                found = visit(nxt)
                if found:
                    return found
        path.pop()
        state[node] = 2
        return None

    for node in list(graph):
        if state.get(node) is None:
            found = visit(node)
            if found:
                return found
    return None


def ordering_violations(
    plan: dict[str, Any], spans: dict[str, dict[str, Any] | None], *, visible: bool
) -> list[dict[str, Any]]:
    """Ordering rules broken by the given spans (half-open frames; visible = with transitions)."""
    out: list[dict[str, Any]] = []
    labels = {m["id"]: m.get("label") or m["id"] for m in plan.get("moments") or []}
    for rule in plan.get("ordering") or []:
        before, after = spans.get(rule["before"]), spans.get(rule["after"])
        if not before or not after:
            continue
        relation = rule.get("relation") or "after_end"
        onset = after["visible_start"] if visible and "visible_start" in after else after["start"]
        if relation == "after_end":
            ok, limit, what = onset >= before["end"], before["end"], "ends"
        else:
            ok, limit, what = onset > before["start"], before["start"], "starts"
        if not ok:
            out.append(
                {
                    "before": rule["before"],
                    "after": rule["after"],
                    "relation": relation,
                    "onset": onset,
                    "limit": limit,
                    "message": f"{labels.get(rule['after'], rule['after'])} ({rule['after']}) "
                    f"begins at frame {onset}, before {labels.get(rule['before'], rule['before'])} "
                    f"({rule['before']}) {what} at frame {limit}",
                }
            )
    return out


def _file_sha256(path: Path) -> str | None:
    try:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return None


def reference_reuse(
    plan: dict[str, Any],
    paths: list[tuple[str, str]],
    *,
    project_dir: Path | None,
    reference_bytes: int | None = None,
) -> list[dict[str, Any]]:
    """Deliverable files that are the reference itself (same path, or same bytes and hash).

    Analysing a reference grants no permission to use it. When the user does allow its
    footage in the deliverable, the plan lists the same file again as a
    ``deliverable_source`` with an authorization other than ``unknown``; only that
    declaration lifts the check for it.
    """
    inputs = plan.get("inputs") or []
    refs = [i for i in inputs if i.get("role") == "reference"]
    ref_paths = {str(Path(r["path"]).expanduser()) for r in refs if r.get("path")}
    ref_hashes = {r["sha256"] for r in refs if r.get("sha256")}
    ref_hashes.add(plan.get("reference", {}).get("source_sha256"))
    ref_hashes.discard(None)
    authorized = [
        i
        for i in inputs
        if i.get("role") == "deliverable_source" and i.get("authorization") not in (None, "unknown")
    ]
    ref_paths -= {str(Path(i["path"]).expanduser()) for i in authorized if i.get("path")}
    ref_hashes -= {i["sha256"] for i in authorized if i.get("sha256")}
    found: list[dict[str, Any]] = []
    for used_by, raw in paths:
        if not raw:
            continue
        path = Path(raw).expanduser()
        if not path.is_absolute() and project_dir is not None:
            path = project_dir / path
        if str(path) in ref_paths or raw in ref_paths:
            found.append({"used_by": used_by, "path": raw, "match": "path"})
            continue
        if not ref_hashes or not path.is_file():
            continue
        if reference_bytes is not None and path.stat().st_size != reference_bytes:
            continue
        if _file_sha256(path) in ref_hashes:
            found.append({"used_by": used_by, "path": raw, "match": "sha256"})
    return found


def _scene_frames(scene: dict[str, Any], fps: Fraction) -> tuple[int, int] | None:
    try:
        return (
            seconds_to_frames(scene["start_seconds"], fps),
            seconds_to_frames(scene["end_seconds"], fps),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _edit_paths(edit: dict[str, Any], assets: dict[str, dict[str, Any]]) -> list[tuple[str, str]]:
    def path_of(source: Any) -> str:
        source = str(source or "")
        return str((assets.get(source) or {}).get("path") or source)

    rows = [(f"cut {c.get('id')}", path_of(c.get("source"))) for c in edit.get("cuts") or []]
    rows += [
        (f"overlay {i}", path_of(o.get("asset_id")))
        for i, o in enumerate(edit.get("overlays") or [], start=1)
    ]
    audio = edit.get("audio") or {}
    rows += [
        (f"sfx {i}", path_of(s.get("asset_id")))
        for i, s in enumerate(audio.get("sfx") or [], start=1)
        if isinstance(s, dict)
    ]
    music = audio.get("music") or {}
    if isinstance(music, dict) and music.get("asset_id"):
        rows.append(("music", path_of(music["asset_id"])))
    return rows


def check_remake_plan(
    plan: dict[str, Any],
    *,
    stage: str | None,
    context: dict[str, Any] | None = None,
    require_pass: bool = False,
) -> dict[str, Any]:
    """Every rule due at ``stage``; returns errors, warnings and the mapped/resolved spans.

    ``context`` holds the artifacts available so far: ``video_analysis_brief`` (or
    ``observations``), ``script``, ``scene_plan``, ``asset_manifest``, ``edit_decisions``,
    ``timeline`` (a composition plan's ``timeline`` block), ``final_review`` and
    ``project_dir``. ``stage`` None runs the structural rules only.
    """
    from storytold_video.schemas.artifacts import validate_artifact

    context = context or {}
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    result: dict[str, Any] = {
        "stage": stage,
        "errors": errors,
        "warnings": warnings,
        "mapping_sha256": None,
        "mapped": {},
        "resolved": {},
    }

    def error(code: str, message: str, **facts: Any) -> None:
        errors.append({"code": code, "message": message, **facts})

    def warn(code: str, message: str, **facts: Any) -> None:
        warnings.append({"code": code, "message": message, **facts})

    try:
        validate_artifact("remake_plan", plan)
    except Exception as exc:  # noqa: BLE001 - jsonschema message is the finding
        error("schema", f"remake_plan does not match its schema: {getattr(exc, 'message', exc)}")
        return result
    result["mapping_sha256"] = mapping_sha256(plan)

    moments = plan["moments"]
    by_id = {m["id"]: m for m in moments}
    for field, items in (
        ("moments", moments),
        ("anchors", plan.get("anchors") or []),
        ("inputs", plan["inputs"]),
        ("constraints", plan.get("constraints") or []),
        ("exceptions", plan.get("exceptions") or []),
    ):
        for dup in _duplicates(items):
            error("duplicate_id", f"{field}: id {dup!r} is used more than once", id=dup)

    if not any(i.get("role") == "reference" for i in plan["inputs"]):
        error("reference_input", "inputs must name the reference (role 'reference')")
    for ref in (i for i in plan["inputs"] if i.get("role") == "reference"):
        if ref.get("sha256") and ref["sha256"] != plan["reference"]["source_sha256"]:
            error(
                "reference_input",
                f"input {ref['id']!r} is not the analysed reference (its sha256 differs)",
            )

    for rule in plan.get("ordering") or []:
        for side in ("before", "after"):
            if rule[side] not in by_id:
                error("dangling_link", f"ordering names unknown moment {rule[side]!r}")
        if rule["before"] == rule["after"]:
            error("ordering", f"ordering puts {rule['before']!r} before itself")
    cycle = _ordering_cycle([r for r in plan.get("ordering") or [] if r["before"] != r["after"]])
    if cycle:
        error("ordering", "ordering rules contradict each other: " + " -> ".join(cycle))
    exceptions: dict[str, set[str]] = {}
    for exc in plan.get("exceptions") or []:
        if exc["moment_id"] not in by_id:
            error("dangling_link", f"exception {exc['id']!r} names unknown moment")
        exceptions.setdefault(exc["moment_id"], set()).add(exc["rule"])

    for m in moments:
        mid = m["id"]
        if m["intent"] == "omit":
            if m["required"] and not m.get("omission_approval"):
                error(
                    "omission_unapproved",
                    f"{mid}: a required moment is omitted without the user's approval "
                    "(record omission_approval with its decision, or keep the moment)",
                    moment_id=mid,
                )
            if m.get("bindings"):
                warn("omitted_but_bound", f"{mid}: omitted but still bound to the edit")
        elif m["intent"] == "adapt" and not m.get("translation"):
            error(
                "translation_missing",
                f"{mid}: an adapted moment needs its translation (what it becomes)",
                moment_id=mid,
            )
        for field, link_stage in LINK_STAGE.items():
            if field in m and m[field] and not _due(stage, link_stage):
                warn(
                    "not_due",
                    f"{mid}.{field} is not checked before the {link_stage} stage",
                    moment_id=mid,
                )

    if stage is None:
        return result

    # ---- proposal: the reference and its observed events --------------------------
    obs = observations_from(context)
    if obs is None:
        error(
            "observations_missing",
            "no structured observations: run video_analyzer with structured_observations "
            "and record the events before planning a remake",
        )
        return result
    if not obs.get("source", {}).get("sha256"):
        error(
            "reference_unhashed",
            "the analysed reference has no content hash (no file was analysed); "
            "supply or download the file and analyse it again",
        )
    elif obs["source"]["sha256"] != plan["reference"]["source_sha256"]:
        error(
            "stale_reference",
            "the plan was made against different reference content (sha256 differs)",
        )
    if obs.get("revision") != plan["reference"]["observations_revision"]:
        error(
            "stale_observations",
            f"the plan was made against observations revision "
            f"{plan['reference']['observations_revision']}, the brief is at {obs.get('revision')}: "
            "review the moments against the current observations",
        )
    ref_fps = observation_fps(obs)
    try:
        range_s = interval_seconds(plan["reference"]["selected_range"], ref_fps)
        whole_s = interval_seconds(obs["selected_range"], ref_fps)
        if range_s[0] < whole_s[0] or range_s[1] > whole_s[1]:
            error("range", "the retained range is outside the analysed range")
    except (TimingError, ValueError, KeyError) as exc:
        error("range", f"retained range unusable: {exc}")
        return result

    events = [e for e in obs.get("events") or [] if isinstance(e, dict)]
    if not events:
        error(
            "no_events",
            "the observations record no events (analysis failed or was not reviewed); "
            "observe the moments before planning",
        )
    for dup in _duplicates(events):
        error("duplicate_id", f"observations: event id {dup!r} is used more than once")
    for dup in _duplicates(obs.get("shots") or []):
        error("duplicate_id", f"observations: shot id {dup!r} is used more than once")
    event_ids = {e["id"] for e in events}
    covered: set[str] = set()
    for m in moments:
        for eid in m["source_event_ids"]:
            if eid not in event_ids:
                error(
                    "dangling_link", f"{m['id']}: unknown source event {eid!r}", moment_id=m["id"]
                )
            covered.add(eid)
    for event in events:
        try:
            start, end = interval_seconds(event["interval"], ref_fps)
        except (TimingError, ValueError, KeyError) as exc:
            error("event_interval", f"event {event.get('id')!r}: {exc}")
            continue
        if start < range_s[1] and end > range_s[0] and event["id"] not in covered:
            error(
                "coverage_gap",
                f"event {event['id']!r} ({event.get('kind')}) lies in the retained range but "
                "no moment says whether to preserve, adapt or omit it",
            )

    # ---- script ---------------------------------------------------------------------
    def links(field: str, artifact: str, key: str) -> None:
        if not _due(stage, LINK_STAGE[field]):
            return
        data = context.get(artifact)
        ids = (
            {row.get("id") for row in (data or {}).get(key) or [] if isinstance(row, dict)}
            if isinstance(data, dict)
            else None
        )
        if ids is None:
            error("artifact_missing", f"{artifact} is needed to check {field}")
            return
        for m in moments:
            refs = m.get(field)
            if is_active(m) and m["required"] and field not in m:
                error(
                    "coverage_gap",
                    f"{m['id']}: no {field} yet (due at {LINK_STAGE[field]})",
                    moment_id=m["id"],
                )
            elif is_active(m) and m["required"] and not refs and field != "asset_ids":
                error("coverage_gap", f"{m['id']}: {field} is empty", moment_id=m["id"])
            for ref in refs or []:
                if ref not in ids:
                    error(
                        "dangling_link",
                        f"{m['id']}: {field} names {ref!r}, which {artifact} does not have",
                        moment_id=m["id"],
                    )

    links("script_section_ids", "script", "sections")
    if _due(stage, "script") and isinstance(context.get("script"), dict):
        fit = narration_fit(plan, context["script"], observations=obs)
        result["narration_fit"] = fit
        for finding in fit["findings"]:
            warn(
                finding["code"],
                finding["message"],
                **{k: v for k, v in finding.items() if k not in ("code", "message")},
            )

    # ---- scene plan: scenes, anchors and the mapped timing ---------------------------
    links("scene_ids", "scene_plan", "scenes")
    mapped_spans: dict[str, dict[str, Any] | None] = {}
    if _due(stage, "scene_plan"):
        try:
            mapping = build_mapping(plan, obs)
        except (TimingError, ValueError) as exc:
            error("mapping", f"timing mapping unusable: {exc}")
            mapping = None
        if mapping is not None:
            for problem in mapping.problems:
                (warn if problem["code"] == "anchor_collapse" else error)(
                    problem["code"], problem["message"]
                )
            scenes = {
                s.get("id"): s
                for s in (context.get("scene_plan") or {}).get("scenes") or []
                if isinstance(s, dict)
            }
            for m in moments:
                rows = map_events(mapping, obs, m["source_event_ids"])
                result["mapped"][m["id"]] = rows
                good = [
                    r
                    for r in rows.values()
                    if r.get("start") is not None and r["status"] != "collapsed"
                ]
                mapped_spans[m["id"]] = (
                    {"start": min(r["start"] for r in good), "end": max(r["end"] for r in good)}
                    if good and is_active(m)
                    else None
                )
                if not is_active(m):
                    continue
                for eid, row in rows.items():
                    if row["status"] in ("out_of_range", "collapsed", "unknown_event", "invalid"):
                        (error if m["required"] else warn)(
                            f"event_{row['status']}",
                            f"{m['id']}: event {eid!r} is {row['status'].replace('_', ' ')} "
                            f"in the mapping{': ' + '; '.join(row['notes']) if row['notes'] else ''}",
                            moment_id=m["id"],
                        )
                    elif row["status"] == "partial":
                        warn(
                            "event_partial",
                            f"{m['id']}: event {eid!r} " + row["notes"][0],
                            moment_id=m["id"],
                        )
                span = mapped_spans[m["id"]]
                frames = [
                    _scene_frames(scenes[s], mapping.target_fps)
                    for s in m.get("scene_ids") or []
                    if s in scenes
                ]
                frames = [f for f in frames if f]
                if span and frames and "scene_fit" not in exceptions.get(m["id"], set()):
                    lo, hi = min(f[0] for f in frames), max(f[1] for f in frames)
                    if span["start"] < lo - 1 or span["end"] > hi + 1:
                        warn(
                            "scene_fit",
                            f"{m['id']}: maps to frames [{span['start']}, {span['end']}) but its "
                            f"scenes cover [{lo}, {hi}); move the anchor or the scene",
                            moment_id=m["id"],
                        )
            for v in ordering_violations(plan, mapped_spans, visible=False):
                error(
                    "ordering",
                    "planned timing breaks the order: " + v["message"],
                    **{k: x for k, x in v.items() if k not in ("code", "message")},
                )

    # ---- assets ---------------------------------------------------------------------
    links("asset_ids", "asset_manifest", "assets")
    project_dir = Path(context["project_dir"]) if context.get("project_dir") else None
    assets = {
        a.get("id"): a
        for a in (context.get("asset_manifest") or {}).get("assets") or []
        if isinstance(a, dict)
    }
    ref_bytes = obs.get("source", {}).get("bytes")
    if _due(stage, "assets"):
        for hit in reference_reuse(
            plan,
            [(f"asset {aid}", str(a.get("path") or "")) for aid, a in assets.items()],
            project_dir=project_dir,
            reference_bytes=ref_bytes,
        ):
            error(
                "reference_reused",
                f"{hit['used_by']} is the reference itself ({hit['match']}): reference analysis "
                "grants no permission to reuse its footage, music, branding or voices",
            )

    # ---- edit: bindings to the cuts -------------------------------------------------
    if _due(stage, "edit"):
        edit = context.get("edit_decisions")
        if not isinstance(edit, dict):
            error("artifact_missing", "edit_decisions is needed to check bindings")
        else:
            cuts = {c.get("id"): c for c in edit.get("cuts") or [] if isinstance(c, dict)}
            n_overlays = len(edit.get("overlays") or [])
            sfx = (edit.get("audio") or {}).get("sfx") or []
            for m in moments:
                bindings = m.get("bindings") or []
                if is_active(m) and m["required"] and not bindings:
                    error("coverage_gap", f"{m['id']}: not bound to any cut yet", moment_id=m["id"])
                for b in bindings:
                    error_for = _binding_problem(b, cuts, n_overlays, sfx)
                    if error_for:
                        error("dangling_link", f"{m['id']}: {error_for}", moment_id=m["id"])
            for hit in reference_reuse(
                plan, _edit_paths(edit, assets), project_dir=project_dir, reference_bytes=ref_bytes
            ):
                error(
                    "reference_reused",
                    f"{hit['used_by']} uses the reference itself ({hit['match']})",
                )

        timeline = context.get("timeline")
        if not isinstance(timeline, dict) and isinstance(edit, dict):
            from storytold_video.native.filmcraft import preview_timeline

            timeline = preview_timeline(edit, plan["target"]["fps"], assets=assets)
        if isinstance(timeline, dict) and not errors:
            resolved = resolve_moments(plan, timeline)
            result["resolved"] = resolved
            result["timeline_preview"] = bool(timeline.get("preview"))
            problems = resolution_problems(plan, resolved, mapped_spans, exceptions)
            for p in problems:
                facts = {k: v for k, v in p.items() if k not in ("code", "message")}
                (error if p["severity"] == "critical" else warn)(p["code"], p["message"], **facts)

    # ---- compose: findings for this plan --------------------------------------------
    if _due(stage, "compose"):
        review = context.get("final_review")
        remake = (
            ((review or {}).get("checks") or {}).get("remake") if isinstance(review, dict) else None
        )
        if not isinstance(remake, dict):
            error(
                "evidence_missing",
                "the final review has no remake findings: run video_compose verify with the remake plan",
            )
        else:
            bound = (remake.get("binding") or {}).get("mapping_sha256")
            if bound != result["mapping_sha256"]:
                error(
                    "stale_evidence",
                    "the final review's remake findings were made for another version of the plan",
                )
            elif remake.get("phase") != "final":
                error("evidence_phase", "sample evidence cannot stand for the final export")
            elif require_pass and not remake.get("remake_pass"):
                repairs = "; ".join(r.get("target", "") for r in remake.get("repairs") or [])
                error(
                    "remake_not_passed",
                    "the promised moments are not all verified in the export: "
                    + (repairs or "see final_review.checks.remake"),
                )
    return result


def timeline_problems(
    plan: dict[str, Any],
    observations: dict[str, Any] | None,
    timeline: dict[str, Any],
) -> list[dict[str, Any]]:
    """What a timeline does to the promised moments (for the composition plan gate).

    Resolves every binding on the timeline and compares it with the mapped timing when the
    observations allow a mapping. Critical problems (a missing or trimmed moment, a broken
    order) mean the plan would export a broken promise.
    """
    exceptions: dict[str, set[str]] = {}
    for exc in plan.get("exceptions") or []:
        exceptions.setdefault(exc["moment_id"], set()).add(exc["rule"])
    mapped: dict[str, dict[str, Any] | None] = {}
    if observations:
        try:
            mapping = build_mapping(plan, observations)
            for m in plan.get("moments") or []:
                rows = [
                    r
                    for r in map_events(mapping, observations, m["source_event_ids"]).values()
                    if r.get("start") is not None and r["status"] != "collapsed"
                ]
                mapped[m["id"]] = (
                    {"start": min(r["start"] for r in rows), "end": max(r["end"] for r in rows)}
                    if rows and is_active(m)
                    else None
                )
        except (TimingError, ValueError, KeyError):
            mapped = {}
    problems = resolution_problems(plan, resolve_moments(plan, timeline), mapped, exceptions)
    for m in plan.get("moments") or []:
        if is_active(m) and m["required"] and not m.get("bindings"):
            problems.append(
                {
                    "code": "moment_missing",
                    "severity": "critical",
                    "moment_id": m["id"],
                    "message": f"{m['id']}: promised but not bound to any cut",
                }
            )
    return problems


def _binding_problem(
    binding: dict[str, Any], cuts: dict[str, Any], n_overlays: int, sfx: list[Any]
) -> str | None:
    layer = binding["layer"]
    if layer in ("picture", "title") or (layer == "audio" and "cut_id" in binding):
        cid = binding.get("cut_id")
        if not cid:
            return f"a {layer} binding needs cut_id"
        cut = cuts.get(cid)
        if cut is None:
            return f"cut {cid!r} is not in edit_decisions"
        if layer == "title" and not cut.get("title"):
            return f"cut {cid!r} is not a title card"
        media = binding.get("media_interval")
        if media:
            m0, m1 = exact(media["start_seconds"]), exact(media["end_seconds"])
            if m1 <= m0:
                return f"media_interval on cut {cid!r} is empty or reversed"
            cin, cout = exact(cut.get("in_seconds", 0)), exact(cut.get("out_seconds", 0))
            if m1 <= cin or m0 >= cout:
                return (
                    f"media [{float(m0):g}, {float(m1):g}) s is trimmed away by cut {cid!r} "
                    f"([{float(cin):g}, {float(cout):g}) s)"
                )
        return None
    if layer == "overlay":
        index = binding.get("overlay")
        if not index or index > n_overlays:
            return f"overlay {index} is not in edit_decisions.overlays"
        return None
    if layer == "audio":
        index = binding.get("sfx")
        if not index or index > len(sfx) or not (sfx[index - 1] or {}).get("asset_id"):
            return f"sfx {index} is not a placed sound in edit_decisions.audio.sfx"
        return None
    return f"unknown binding layer {layer!r}"


def _the(label: str) -> str:
    """``beam`` -> ``the beam``; a label that already has an article keeps it."""
    return label if re.match(r"(?i)(the|a|an)\s", label) else f"the {label}"


def resolution_problems(
    plan: dict[str, Any],
    resolved: dict[str, dict[str, Any]],
    mapped_spans: dict[str, dict[str, Any] | None] | None = None,
    exceptions: dict[str, set[str]] | None = None,
) -> list[dict[str, Any]]:
    """What the resolved timeline breaks: missing spans, trims, order, drift from the mapping."""
    problems: list[dict[str, Any]] = []
    exceptions = exceptions or {}
    labels = {m["id"]: m.get("label") or m["id"] for m in plan.get("moments") or []}
    spans: dict[str, dict[str, Any] | None] = {}
    for m in plan.get("moments") or []:
        mid = m["id"]
        row = resolved.get(mid) or {"spans": [], "span": None}
        spans[mid] = row["span"] if is_active(m) else None
        if not is_active(m):
            continue
        severity = "critical" if m["required"] else "warning"
        for s in row["spans"]:
            if s["status"] in ("dangling", "invalid", "trimmed_away", "collapsed"):
                problems.append(
                    {
                        "code": f"binding_{s['status']}",
                        "severity": severity,
                        "moment_id": mid,
                        "message": f"{mid}: {s.get('message') or '; '.join(s.get('notes') or [])}",
                    }
                )
            elif s["status"] == "partial":
                problems.append(
                    {
                        "code": "binding_partial",
                        "severity": "warning",
                        "moment_id": mid,
                        "message": f"{mid}: " + "; ".join(s["notes"]),
                    }
                )
        if row["span"] is None and m.get("bindings"):
            problems.append(
                {
                    "code": "moment_unplaced",
                    "severity": severity,
                    "moment_id": mid,
                    "message": f"{mid}: none of its bindings lands on the timeline",
                }
            )
        mapped = (mapped_spans or {}).get(mid)
        if mapped and row["span"] and "timing" not in exceptions.get(mid, set()):
            if row["span"]["start"] != mapped["start"] or row["span"]["end"] != mapped["end"]:
                problems.append(
                    {
                        "code": "timing_drift",
                        "severity": "info",
                        "moment_id": mid,
                        "message": f"{mid}: placed at [{row['span']['start']}, {row['span']['end']}) "
                        f"against the mapped [{mapped['start']}, {mapped['end']})",
                    }
                )
    cut_of = {
        mid: next(
            (
                s.get("cut_id")
                for s in (resolved.get(mid) or {}).get("spans", [])
                if s.get("cut_id")
            ),
            None,
        )
        for mid in spans
    }
    for v in ordering_violations(plan, spans, visible=True):
        cut = cut_of.get(v["after"])
        where = f" in cut {cut}" if cut else ""
        problems.append(
            {
                "code": "ordering",
                "severity": "critical",
                "moment_id": v["after"],
                "message": v["message"],
                "repair": f"Move {_the(labels.get(v['after'], v['after']))} onset after "
                f"{_the(labels.get(v['before'], v['before']))}{where}, then inspect the join again.",
            }
        )
    return problems


# --------------------------------------------------------------------------- line fit

_SENTENCE_END = re.compile(r"[.!?]+(\s|$)")


def _words(text: str) -> list[str]:
    return [w for w in re.split(r"\s+", text.strip()) if re.search(r"\w", w)]


def narration_fit(
    plan: dict[str, Any],
    script: dict[str, Any],
    *,
    observations: dict[str, Any] | None = None,
    words_per_minute: float = DEFAULT_WORDS_PER_MINUTE,
    measured_seconds: dict[str, float] | None = None,
    max_caption_cps: float = MAX_CAPTION_CHARS_PER_SECOND,
) -> dict[str, Any]:
    """Will each line fit its time? Estimates before generation, measured durations after.

    Reports overflow with the line, the time it needs, the time it has and a proposed fix;
    flags narration over a preserved pause and captions too dense to read. It never
    shortens, speeds up or rewrites anything: material changes go to the user.
    """
    measured = measured_seconds or {}
    narrated = (plan.get("audio_design") or {}).get("narration", "none") != "none"
    sections = {s.get("id"): s for s in script.get("sections") or [] if isinstance(s, dict)}
    moments_of: dict[str, list[dict[str, Any]]] = {}
    for m in plan.get("moments") or []:
        if not is_active(m):
            continue
        for sid in m.get("script_section_ids") or []:
            moments_of.setdefault(sid, []).append(m)
    pause_events = {
        e["id"]
        for e in (observations or {}).get("events") or []
        if isinstance(e, dict) and e.get("kind") == "pause"
    }
    lines: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    for sid, section in sections.items():
        text = str(section.get("text") or "")
        words = _words(text)
        linked = moments_of.get(sid, [])
        try:
            available = exact(section["end_seconds"]) - exact(section["start_seconds"])
        except (KeyError, TypeError, ValueError):
            continue
        excerpt = text if len(text) <= 80 else text[:77] + "..."
        if narrated and words:
            budgets = [
                exact(m["narration_budget_seconds"])
                for m in linked
                if "narration_budget_seconds" in m
            ]
            if budgets:
                available = min([available, *budgets])
            if sid in measured:
                needed, basis = exact(measured[sid]), "measured"
            else:
                # Words at the planned rate, plus a short breath at each sentence end.
                needed = Fraction(len(words) * 60) / exact(words_per_minute)
                needed += Fraction(1, 4) * max(0, len(_SENTENCE_END.findall(text)) - 1)
                basis = "estimate"
            row = {
                "section_id": sid,
                "moment_ids": [m["id"] for m in linked],
                "words": len(words),
                "needed_seconds": round(float(needed), 3),
                "available_seconds": round(float(available), 3),
                "basis": basis,
                "fits": needed <= available,
            }
            lines.append(row)
            if needed > available:
                max_words = math.floor(available * exact(words_per_minute) / 60)
                findings.append(
                    {
                        "code": "narration_overflow",
                        "section_id": sid,
                        "text": excerpt,
                        "needed_seconds": row["needed_seconds"],
                        "available_seconds": row["available_seconds"],
                        "message": f"section {sid!r} needs {float(needed):.2f} s ({basis}) but has "
                        f'{float(available):.2f} s: "{excerpt}"',
                        "proposed_fix": f"cut it to {max_words} words or fewer, or give the section "
                        f"{float(needed - available):.2f} s more (a timing change: ask the user); "
                        "never speed the voice up or truncate it",
                    }
                )
            for m in linked:
                if set(m["source_event_ids"]) & pause_events:
                    findings.append(
                        {
                            "code": "narration_over_pause",
                            "section_id": sid,
                            "moment_id": m["id"],
                            "message": f"section {sid!r} speaks over the preserved pause {m['id']}",
                            "proposed_fix": "move the line out of the pause or leave the section silent",
                        }
                    )
        for m in linked:
            space = m.get("caption_space_seconds")
            if space is None or not text:
                continue
            cps = len(text) / float(space) if space else math.inf
            if cps > max_caption_cps:
                findings.append(
                    {
                        "code": "caption_density",
                        "section_id": sid,
                        "moment_id": m["id"],
                        "message": f"{m['id']}: {len(text)} characters in {space} s is {cps:.1f} "
                        f"characters per second (readable up to {max_caption_cps:g})",
                        "proposed_fix": f"shorten the text to {int(max_caption_cps * float(space))} "
                        "characters or give it more time",
                    }
                )
    return {
        "applicable": narrated,
        "words_per_minute": words_per_minute,
        "lines": lines,
        "findings": findings,
    }


def validate_remake_plan(
    plan: dict[str, Any],
    *,
    stage: str | None,
    context: dict[str, Any] | None = None,
    require_pass: bool = False,
) -> dict[str, Any]:
    """:func:`check_remake_plan`, raising :class:`RemakePlanError` when a due rule fails."""
    result = check_remake_plan(plan, stage=stage, context=context, require_pass=require_pass)
    if result["errors"]:
        raise RemakePlanError(result["errors"])
    return result
