"""Remake review: were the promised moments delivered in this export?

Python checks what can be checked from data: timing (each moment's span on the actual
timeline, ordering, trims), identity (which reference, observations, plan, timeline and
export the findings belong to), coverage (which frames and audio windows were inspected)
and evidence (phase and export hash of every inspection). The agent looks at the frames
and listens to the windows and records what it saw; meaning and continuity are its
judgement. A matching duration or a folder of extracted frames proves nothing here: a
moment passes only when its frames were inspected and judged.

Technical verification and the creative verdict are reported separately; only both
together, with complete coverage, give ``remake_pass``. Findings are bound to their
inputs; when any of them changes, earlier findings are stale and kept as history.
"""

from __future__ import annotations

import json
import os
from fractions import Fraction
from pathlib import Path
from typing import Any

from storytold_video.native.timeline import frames_to_seconds, parse_fps
from storytold_video.planning.remake_plan import (
    is_active,
    mapping_sha256,
    resolution_problems,
)
from storytold_video.planning.remake_timing import (
    cut_boundaries,
    resolve_moments,
    timeline_sha256,
)

MAX_POINTS = 64
AUDIO_PAD_SECONDS = Fraction(1, 4)
PHASES = ("sample", "final")
VERDICTS = ("ok", "fail", "unclear")
_BINDING_KEYS = (
    "source_sha256",
    "observations_revision",
    "mapping_sha256",
    "timeline_sha256",
    "export_sha256",
)


def review_binding(
    plan: dict[str, Any],
    observations: dict[str, Any] | None,
    timeline: dict[str, Any] | None,
    export_sha256: str | None,
) -> dict[str, Any]:
    """What a set of findings is about. Any difference later makes the findings stale."""
    source = (observations or {}).get("source") or {}
    return {
        "source_sha256": source.get("sha256"),
        "observations_revision": (observations or {}).get("revision"),
        "mapping_sha256": mapping_sha256(plan),
        "timeline_sha256": timeline_sha256(timeline),
        "export_sha256": export_sha256,
    }


def inspection_plan(
    plan: dict[str, Any],
    resolved: dict[str, dict[str, Any]],
    timeline: dict[str, Any],
    *,
    duration_frames: int,
    max_points: int = MAX_POINTS,
) -> dict[str, Any]:
    """Frames and audio windows to inspect: starts, middles, last frames, joins.

    Points are deduplicated (one frame may serve several moments) and bounded; when the
    bound drops points the plan says so, and coverage can then not be complete.
    """
    fps = parse_fps(timeline["fps"])
    joins = cut_boundaries(timeline)
    labels: dict[int, dict[str, Any]] = {}
    outside: list[dict[str, Any]] = []
    windows: list[dict[str, Any]] = []
    pad = round(AUDIO_PAD_SECONDS * fps)

    def add(frame: int, priority: int, moment_id: str, role: str) -> None:
        if not 0 <= frame < duration_frames:
            outside.append({"frame": frame, "moment_id": moment_id, "role": role})
            return
        row = labels.setdefault(frame, {"frame": frame, "priority": priority, "purposes": []})
        row["priority"] = min(row["priority"], priority)
        purpose = {"moment_id": moment_id, "role": role}
        if purpose not in row["purposes"]:
            row["purposes"].append(purpose)

    for moment in plan.get("moments") or []:
        if not is_active(moment):
            continue
        mid = moment["id"]
        rank = 0 if moment["required"] else 2
        row = resolved.get(mid) or {}
        for span in row.get("spans") or []:
            if span.get("start") is None or span["status"] == "collapsed":
                continue
            start, end = span["start"], span["end"]
            add(start, rank, mid, "start")
            add(end - 1, rank, mid, "last")
            if end - start > 2:
                add((start + end - 1) // 2, rank + 1, mid, "middle")
            if span.get("visible_start", start) < start:
                add(span["visible_start"], rank, mid, "visible_start")
            for join in joins:
                if start <= join <= end:
                    add(join - 1, rank + 1, mid, "join_before")
                    add(join, rank + 1, mid, "join_after")
        if "audio" in (moment.get("inspect") or []) and row.get("span"):
            window = {
                "moment_id": mid,
                "start_frame": max(0, row["span"]["start"] - pad),
                "end_frame": min(duration_frames, row["span"]["end"] + pad),
            }
            window["seconds"] = [
                float(frames_to_seconds(window["start_frame"], fps)),
                float(frames_to_seconds(window["end_frame"], fps)),
            ]
            windows.append(window)

    ranked = sorted(labels.values(), key=lambda r: (r["priority"], r["frame"]))
    kept, dropped = ranked[:max_points], ranked[max_points:]
    points = [
        {
            "frame": r["frame"],
            "seconds": float(frames_to_seconds(r["frame"], fps)),
            "purposes": r["purposes"],
        }
        for r in sorted(kept, key=lambda r: r["frame"])
    ]
    return {
        "fps": timeline["fps"],
        "points": points,
        "audio_windows": windows,
        "dropped": [{"frame": r["frame"], "purposes": r["purposes"]} for r in dropped],
        "outside_export": outside,
        "bounded": bool(dropped),
    }


def _accepted(
    inspections: list[dict[str, Any]], *, phase: str, export_sha256: str | None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split inspections into those that may count and findings about the rest."""
    usable: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    wrong_phase = stale = malformed = 0
    for item in inspections:
        if not isinstance(item, dict) or item.get("verdict") not in VERDICTS:
            malformed += 1
            continue
        if item.get("phase") != phase:
            wrong_phase += 1
            continue
        if not export_sha256 or item.get("export_sha256") != export_sha256:
            stale += 1
            continue
        usable.append(item)
    if wrong_phase:
        findings.append(
            {
                "code": "evidence_phase",
                "severity": "critical",
                "message": f"{wrong_phase} inspection(s) belong to another phase (a sample is not the "
                f"{phase} export) and were not counted",
            }
        )
    if stale:
        findings.append(
            {
                "code": "evidence_stale",
                "severity": "warning",
                "message": f"{stale} inspection(s) were made on a different export and were not counted",
            }
        )
    if malformed:
        findings.append(
            {
                "code": "evidence_malformed",
                "severity": "warning",
                "message": f"{malformed} inspection(s) lack a verdict of ok, fail or unclear",
            }
        )
    return usable, findings


def evaluate(
    plan: dict[str, Any],
    *,
    observations: dict[str, Any] | None,
    timeline: dict[str, Any] | None,
    export_sha256: str | None,
    duration_frames: int | None = None,
    inspections: list[dict[str, Any]] | None = None,
    phase: str = "final",
    max_points: int = MAX_POINTS,
) -> dict[str, Any]:
    """The remake findings for one export (``checks.remake`` of the final review)."""
    if phase not in PHASES:
        raise ValueError(f"phase must be one of {PHASES}")
    binding = review_binding(plan, observations, timeline, export_sha256)
    technical: list[dict[str, Any]] = []
    creative: list[dict[str, Any]] = []
    labels = {m["id"]: m.get("label") or m["id"] for m in plan.get("moments") or []}

    ref = plan.get("reference") or {}
    if binding["source_sha256"] != ref.get("source_sha256"):
        technical.append(
            {
                "code": "stale_reference",
                "severity": "critical",
                "message": "the plan's reference is not the analysed one (content hash differs)",
            }
        )
    if binding["observations_revision"] != ref.get("observations_revision"):
        technical.append(
            {
                "code": "stale_observations",
                "severity": "critical",
                "message": "the plan was made against another observations revision",
            }
        )
    for m in plan.get("moments") or []:
        if not is_active(m) and m["required"] and not m.get("omission_approval"):
            technical.append(
                {
                    "code": "omission_unapproved",
                    "severity": "critical",
                    "moment_id": m["id"],
                    "message": f"{m['id']}: a promised moment was dropped without the user's approval",
                    "repair": f"Restore {labels[m['id']]} or ask the user to approve its omission.",
                }
            )
    if not export_sha256:
        technical.append(
            {
                "code": "export_unverified",
                "severity": "critical",
                "message": "no verified export hash: findings cannot be bound to an export",
            }
        )

    resolved: dict[str, dict[str, Any]] = {}
    plan_points: dict[str, Any] = {
        "points": [],
        "audio_windows": [],
        "dropped": [],
        "bounded": False,
    }
    if not isinstance(timeline, dict):
        technical.append(
            {
                "code": "timeline_missing",
                "severity": "critical",
                "message": "the composition plan has no timeline block: re-run video_compose plan",
            }
        )
    else:
        duration = int(
            duration_frames if duration_frames is not None else timeline["duration_frames"]
        )
        resolved = resolve_moments(plan, timeline)
        technical += resolution_problems(plan, resolved)
        for m in plan.get("moments") or []:
            if is_active(m) and m["required"] and not m.get("bindings"):
                technical.append(
                    {
                        "code": "moment_missing",
                        "severity": "critical",
                        "moment_id": m["id"],
                        "message": f"{m['id']} ({labels[m['id']]}): promised but not bound to the "
                        "edit: a missing implementation, not an approved omission",
                        "repair": f"Bind {labels[m['id']]} to the cut that shows it, or ask the "
                        "user to approve its omission.",
                    }
                )
            span = (resolved.get(m["id"]) or {}).get("span")
            if is_active(m) and span and span["end"] > duration:
                technical.append(
                    {
                        "code": "beyond_export",
                        "severity": "critical",
                        "moment_id": m["id"],
                        "message": f"{m['id']}: ends at frame {span['end']}, after the export's "
                        f"{duration} frames",
                    }
                )
        plan_points = inspection_plan(
            plan, resolved, timeline, duration_frames=duration, max_points=max_points
        )

    usable, evidence_findings = _accepted(
        inspections or [], phase=phase, export_sha256=export_sha256
    )
    technical += [f for f in evidence_findings if f["severity"] == "critical"]
    warnings = [f for f in evidence_findings if f["severity"] != "critical"]

    # ---- coverage: every planned frame and window inspected -------------------------
    frames_seen: dict[int, list[dict[str, Any]]] = {}
    windows_seen: list[dict[str, Any]] = []
    judgements: dict[str, list[dict[str, Any]]] = {}
    for item in usable:
        kind = item.get("kind") or ("frame" if "frame" in item else "moment")
        if kind == "frame" and isinstance(item.get("frame"), int):
            frames_seen.setdefault(item["frame"], []).append(item)
        elif kind == "audio_window" and isinstance(item.get("window"), dict):
            windows_seen.append(item)
        elif kind == "moment" and item.get("moment_id"):
            judgements.setdefault(item["moment_id"], []).append(item)
    missing: list[dict[str, Any]] = []
    planned = inspected = 0
    for point in plan_points["points"]:
        for purpose in point["purposes"]:
            planned += 1
            seen = [
                i
                for i in frames_seen.get(point["frame"], [])
                if i.get("moment_id") in (None, purpose["moment_id"])
            ]
            if seen:
                inspected += 1
            else:
                missing.append({"frame": point["frame"], **purpose})
    for window in plan_points["audio_windows"]:
        planned += 1
        covers = [
            i
            for i in windows_seen
            if i.get("moment_id") in (None, window["moment_id"])
            and i["window"].get("start_frame", 1 << 62) <= window["start_frame"]
            and i["window"].get("end_frame", -1) >= window["end_frame"]
        ]
        if covers:
            inspected += 1
        else:
            missing.append(
                {
                    "window": [window["start_frame"], window["end_frame"]],
                    "moment_id": window["moment_id"],
                    "role": "audio",
                }
            )
    for m in plan.get("moments") or []:
        if is_active(m) and m["required"]:
            planned += 1
            if judgements.get(m["id"]):
                inspected += 1
            else:
                missing.append({"moment_id": m["id"], "role": "judgement"})
    complete = not missing and not plan_points["bounded"] and timeline is not None
    if plan_points["bounded"]:
        warnings.append(
            {
                "code": "coverage_bounded",
                "severity": "warning",
                "message": f"{len(plan_points['dropped'])} inspection point(s) were dropped by the "
                f"bound of {max_points}; coverage is incomplete",
            }
        )

    # ---- creative verdicts: what the agent saw and heard -----------------------------
    repairs: list[dict[str, Any]] = [
        {"moment_id": f.get("moment_id"), "code": f["code"], "target": f["repair"]}
        for f in technical
        if f.get("repair") and f["severity"] == "critical"
    ]
    for item in usable:
        mid = item.get("moment_id")
        if item["verdict"] == "fail":
            where = (
                f" at frame {item['frame']}"
                if "frame" in item
                else f" in frames [{item['window'].get('start_frame')}, {item['window'].get('end_frame')})"
                if isinstance(item.get("window"), dict)
                else ""
            )
            cut = next(
                (
                    s.get("cut_id")
                    for s in (resolved.get(mid) or {}).get("spans", [])
                    if s.get("cut_id")
                ),
                None,
            )
            target = item.get("repair") or (
                f"Revise {labels.get(mid, mid)}{' in cut ' + cut if cut else ''}"
                f"{where}: {item.get('note') or 'it does not show what was promised'}; "
                "then inspect it again."
            )
            creative.append(
                {
                    "code": "promise_not_met",
                    "severity": "critical",
                    "moment_id": mid or "",
                    "message": f"{labels.get(mid, mid)}{where}: {item.get('note') or 'failed'}",
                    "repair": target,
                }
            )
            repairs.append({"moment_id": mid, "code": "promise_not_met", "target": target})
        elif item["verdict"] == "unclear":
            creative.append(
                {
                    "code": "unclear",
                    "severity": "warning",
                    "moment_id": mid or "",
                    "message": f"{labels.get(mid, mid)}: unclear{(' - ' + item['note']) if item.get('note') else ''}",
                }
            )
    gaps: dict[str, dict[str, list[Any]]] = {}
    for f in missing:
        row = gaps.setdefault(
            f.get("moment_id") or "", {"frames": [], "windows": [], "judgement": []}
        )
        if "frame" in f:
            if f["frame"] not in row["frames"]:
                row["frames"].append(f["frame"])
        elif "window" in f:
            row["windows"].append(f["window"])
        else:
            row["judgement"].append(True)
    for mid, row in gaps.items():
        parts = []
        if row["frames"]:
            parts.append("frame(s) " + ", ".join(str(n) for n in sorted(row["frames"])))
        if row["windows"]:
            parts.append("audio window(s) " + ", ".join(f"[{a}, {b})" for a, b in row["windows"]))
        if row["judgement"]:
            parts.append("no recorded judgement")
        creative.append(
            {
                "code": "uninspected",
                "severity": "warning",
                "moment_id": mid,
                "message": f"{labels.get(mid, mid)} ({mid}): not inspected: " + "; ".join(parts),
            }
        )

    tech_failed = any(f["severity"] == "critical" for f in technical)
    if any(f["code"] == "promise_not_met" for f in creative):
        creative_status = "not_met"
    elif missing or any(f["code"] == "unclear" for f in creative) or not complete:
        creative_status = "unresolved"
    else:
        creative_status = "met"
    moments = []
    for m in plan.get("moments") or []:
        row = resolved.get(m["id"]) or {}
        if is_active(m):
            status = "placed" if row.get("span") else "missing"
        elif not m["required"]:
            status = "omitted"
        elif m.get("omission_approval"):
            status = "omitted_approved"
        else:
            status = "omission_unapproved"
        moments.append(
            {
                "id": m["id"],
                "label": labels[m["id"]],
                "intent": m["intent"],
                "required": m["required"],
                "status": status,
                "span": row.get("span"),
            }
        )
    return {
        "phase": phase,
        "binding": binding,
        "technical": {
            "status": "failed" if tech_failed else "passed",
            "findings": technical + warnings,
        },
        "creative": {"status": creative_status, "findings": creative},
        "coverage": {
            "status": "complete" if complete else "incomplete",
            "planned_points": planned,
            "inspected_points": inspected,
            "dropped_points": len(plan_points["dropped"]),
            "missing": missing,
        },
        "inspection_plan": plan_points,
        "moments": moments,
        "repairs": repairs,
        "stale": [],
        "remake_pass": not tech_failed and creative_status == "met" and complete,
    }


def record(path: str | Path, result: dict[str, Any]) -> dict[str, Any]:
    """Write ``result`` as the current findings; keep earlier findings as history.

    When the binding changed (another reference, observations, mapping, timeline or
    export), the earlier findings are marked stale with what changed, in ``result`` and in
    the history. History is never rewritten, only appended to.
    """
    path = Path(path)
    previous: dict[str, Any] = {}
    if path.is_file():
        try:
            previous = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = {}
    history = list(previous.get("history") or [])
    before = previous.get("current")
    if isinstance(before, dict):
        changed = [
            k
            for k in _BINDING_KEYS
            if (before.get("binding") or {}).get(k) != result["binding"].get(k)
        ]
        entry = {
            "binding": before.get("binding"),
            "phase": before.get("phase"),
            "remake_pass": before.get("remake_pass"),
            "technical": (before.get("technical") or {}).get("status"),
            "creative": (before.get("creative") or {}).get("status"),
            "superseded_because": changed or ["re-evaluated"],
        }
        history.append(entry)
        if changed:
            result["stale"] = [
                {
                    "changed": changed,
                    "previous_remake_pass": before.get("remake_pass"),
                    "note": "earlier findings no longer apply: "
                    + ", ".join(k.replace("_", " ") for k in changed)
                    + " changed",
                }
            ]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(
        json.dumps({"current": result, "history": history}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)
    return result
