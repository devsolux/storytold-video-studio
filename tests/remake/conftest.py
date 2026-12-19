"""Synthetic remake fixtures: a 20 s reference at 30 fps remade as a 15 s spot at 24 fps.

Nothing here is real media. The reference is "the opening of a coffee grinder promo"
recorded as observations; the remake is "a bike light ad": the rotating dial becomes a
thumb press, then a beam reveals a dark road. Frames 150-750 of the reference map onto
output frames 0-360, and an anchor pins the press-to-beam cut (reference frame 390) to
output frame 120, so the beam event [390, 450) lands on [120, 160).
"""

from __future__ import annotations

import copy
import hashlib
from typing import Any

import pytest

REFERENCE_BYTES = b"synthetic reference video"
REFERENCE_SHA = hashlib.sha256(REFERENCE_BYTES).hexdigest()


def observations() -> dict[str, Any]:
    def frames(start: int, end: int) -> dict[str, Any]:
        return {"start": start, "end": end, "unit": "frame"}

    def event(eid: str, kind: str, start: int, end: int, shot: str, **extra: Any) -> dict:
        return {
            "id": eid,
            "kind": kind,
            "interval": frames(start, end),
            "shot_ids": [shot],
            "description": f"{kind} in {shot}",
            "basis": "agent_observation",
            "evidence": [{"kind": "frames", "interval": frames(start, end)}],
            **extra,
        }

    return {
        "revision": 2,
        "source": {"sha256": REFERENCE_SHA, "bytes": len(REFERENCE_BYTES)},
        "timebase": {"status": "verified", "fps": "30", "method": "ffprobe"},
        "selected_range": frames(150, 750),
        "shots": [
            {"id": f"S{i + 1}", "interval": frames(a, b), "basis": "tool_measurement"}
            for i, (a, b) in enumerate(
                [(150, 270), (270, 390), (390, 450), (450, 480), (480, 510), (510, 750)]
            )
        ],
        "events": [
            event("E1", "hook", 150, 210, "S1"),
            event("E2", "pause", 270, 330, "S2"),
            event("E3", "action", 330, 390, "S2", causes=["E4"]),
            event("E4", "reveal", 390, 450, "S3"),
            event("E5", "detail", 450, 480, "S4"),
            event("E6", "detail", 480, 510, "S5"),
            event("E7", "title", 600, 750, "S6"),
        ],
        "audio": [
            {
                "id": "A1",
                "layer": "music",
                "interval": frames(150, 750),
                "basis": "agent_observation",
            },
            {
                "id": "A2",
                "layer": "silence",
                "interval": frames(270, 330),
                "basis": "agent_observation",
            },
        ],
        "unknowns": [],
    }


def brief(obs: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "version": "1.0",
        "source": {
            "type": "local_file",
            "duration_seconds": 30,
            "local_path": "inputs/reference.mp4",
        },
        "content_analysis": {
            "summary": "product promo",
            "topics": [],
            "target_audience": "general",
        },
        "structure_analysis": {"total_scenes": 6, "scenes": [], "pacing_profile": {}},
        "observations": obs if obs is not None else observations(),
    }


def moment(mid: str, events: list[str], intent: str = "preserve", **extra: Any) -> dict:
    row = {
        "id": mid,
        "source_event_ids": events,
        "intent": intent,
        "required": True,
        "reason": f"the user asked to keep {mid}",
    }
    if intent == "adapt":
        row["translation"] = f"{mid} in the bike light story"
    row.update(extra)
    return row


def proposal_plan() -> dict[str, Any]:
    """The plan as the proposal stage writes it: intents only, no later links."""
    return {
        "version": "1.0",
        "revision": 1,
        "reference": {
            "source_sha256": REFERENCE_SHA,
            "observations_revision": 2,
            "selected_range": {"start": 150, "end": 750, "unit": "frame"},
        },
        "inputs": [
            {
                "id": "ref",
                "role": "reference",
                "path": "inputs/reference.mp4",
                "sha256": REFERENCE_SHA,
                "authorization": "user_owned",
            },
            {
                "id": "product",
                "role": "deliverable_source",
                "path": "inputs/product",
                "authorization": "user_owned",
            },
        ],
        "audio_design": {"narration": "none", "music": "none", "sound_design": "original"},
        "target": {"fps": "24", "start_frame": 0, "end_frame": 360},
        "moments": [
            moment("M1", ["E1"], label="the hook"),
            moment("M2", ["E2"], label="the pause"),
            moment(
                "M3",
                ["E3"],
                "adapt",
                label="the thumb press",
                translation="the rotating dial becomes a thumb press",
            ),
            moment(
                "M4",
                ["E4"],
                "adapt",
                label="the beam",
                translation="the reveal becomes a beam on a dark road",
                inspect=["picture", "audio"],
            ),
            moment("M5", ["E5", "E6"], label="the detail shots"),
            moment(
                "M6",
                ["E7"],
                "adapt",
                required=False,
                label="the end title",
                translation="a new end title",
            ),
        ],
    }


SCENES = [
    ("sc1", 0, 1.25, "M1"),
    ("sc2", 1.25, 2.5, None),
    ("sc3", 2.5, 3.75, "M2"),
    ("sc4", 3.75, 5, "M3"),
    ("sc5", 5, 5 + 40 / 24, "M4"),
    ("sc6", 5 + 40 / 24, 5 + 80 / 24, "M5"),
    ("sc7", 5 + 80 / 24, 15, "M6"),
]

# (cut id, source file, in, out) at 24 fps: 60 + 60 + 40 + 40 + 60 + 100 = 360 frames.
CUTS = [
    ("C1", "opening.mp4", 0, 2.5),
    ("C2", "build.mp4", 0, 2.5),
    ("C3", "beam.mp4", 0, 5 / 3),
    ("C4", "details.mp4", 0, 5 / 3),
    ("C5", "road.mp4", 0, 2.5),
    ("C6", "endcard.png", 0, 25 / 6),
]

BINDINGS = {
    "M1": [
        {
            "layer": "picture",
            "cut_id": "C1",
            "media_interval": {"start_seconds": 0, "end_seconds": 1.25},
        }
    ],
    "M2": [
        {
            "layer": "picture",
            "cut_id": "C2",
            "media_interval": {"start_seconds": 0, "end_seconds": 1.25},
        }
    ],
    "M3": [
        {
            "layer": "picture",
            "cut_id": "C2",
            "media_interval": {"start_seconds": 1.25, "end_seconds": 2.5},
        }
    ],
    "M4": [{"layer": "picture", "cut_id": "C3"}],
    "M5": [{"layer": "picture", "cut_id": "C4"}],
    "M6": [{"layer": "picture", "cut_id": "C6"}],
}


def script() -> dict[str, Any]:
    return {
        "version": "1.0",
        "title": "Bike light",
        "total_duration_seconds": 15,
        "sections": [
            {"id": f"s{i + 1}", "text": "", "start_seconds": a, "end_seconds": b}
            for i, (_, a, b, _m) in enumerate(SCENES)
        ],
    }


def scene_plan() -> dict[str, Any]:
    return {
        "version": "1.0",
        "scenes": [
            {
                "id": sid,
                "type": "generated",
                "description": sid,
                "start_seconds": a,
                "end_seconds": b,
            }
            for sid, a, b, _ in SCENES
        ],
    }


def asset_manifest(root) -> dict[str, Any]:
    assets = []
    for cid, name, _, _ in CUTS:
        path = root / "assets" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(f"original {name}".encode())
        assets.append(
            {
                "id": f"a_{cid}",
                "type": "image" if name.endswith(".png") else "video",
                "path": str(path),
                "source_tool": "user_supplied",
                "scene_id": "sc1",
            }
        )
    return {"version": "1.0", "assets": assets}


def edit_decisions(order: list[str] | None = None) -> dict[str, Any]:
    by_id = {c[0]: c for c in CUTS}
    return {
        "version": "1.0",
        "render_runtime": "native",
        "renderer_family": "cinematic-trailer",
        "cuts": [
            {"id": cid, "source": f"a_{cid}", "in_seconds": a, "out_seconds": b}
            for cid, _, a, b in (by_id[c] for c in (order or list(by_id)))
        ],
    }


def full_plan() -> dict[str, Any]:
    """The plan after the edit stage: every link due by then is present."""
    plan = proposal_plan()
    plan["revision"] = 5
    plan["anchors"] = [
        {
            "id": "press_to_beam",
            "source": {"value": 390, "unit": "frame"},
            "target_frame": 120,
            "reason": "the beam starts on the cut after the press",
        }
    ]
    plan["ordering"] = [
        {
            "before": "M3",
            "after": "M4",
            "relation": "after_end",
            "reason": "the press lights the beam",
        }
    ]
    scene_of = {m: sid for sid, _, _, m in SCENES if m}
    for i, m in enumerate(plan["moments"]):
        sid = scene_of[m["id"]]
        m["script_section_ids"] = [f"s{[s[0] for s in SCENES].index(sid) + 1}"]
        m["scene_ids"] = [sid]
        m["asset_ids"] = [b["cut_id"] and f"a_{b['cut_id']}" for b in BINDINGS[m["id"]]]
        m["bindings"] = copy.deepcopy(BINDINGS[m["id"]])
        m["visual_action"] = f"action {i + 1}"
    return plan


def context(root, **extra: Any) -> dict[str, Any]:
    ctx = {
        "video_analysis_brief": brief(),
        "script": script(),
        "scene_plan": scene_plan(),
        "asset_manifest": asset_manifest(root),
        "edit_decisions": edit_decisions(),
        "project_dir": str(root),
    }
    ctx.update(extra)
    return ctx


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    return root
