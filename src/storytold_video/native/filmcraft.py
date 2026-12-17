"""Deterministic FilmCraft composition plans and export verification gates.

FilmCraft owns the final editable timeline and export. This module never calls
FilmCraft: it turns approved ``edit_decisions`` into an exact, ordered list of
native calls that the AI host executes through its own direct FilmCraft
connection, and it judges the receipts the host brings back.

Command ids used here were confirmed in the live ``command_list`` of a direct
FilmCraft 0.20.1 connection on 2026-12-16 and against the adopted 0.21.1 card
(``skills/native/apps/filmcraft.md``). The host must still re-confirm them
against the live command list before executing (``required.commands``), because
a different installed version may differ.

Binding convention: a plan never contains native ids. ``{"$media": "m3"}`` is
replaced by the project-item id ``media_import`` returned for that media path,
and ``{"$clip": "c2"}`` by the clip id ``timeline.place`` returned for that step.
Ids never cross apps or sessions; files do.
"""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path
from typing import Any

from storytold_video.native.timeline import (
    FILMCRAFT_TICKS_PER_SECOND,
    exact,
    fps_label,
    frames_to_seconds,
    frames_to_ticks,
    parse_fps,
    seconds_to_frames,
)

# Command ids and the evidence that they exist. Never extend this set without
# live discovery evidence; an unknown effect or parameter is resolved at run time
# through the listed discovery call, not guessed.
COMMAND_EVIDENCE = (
    "live command_list, direct FilmCraft 0.20.1 (2026-12-16); card 0.21.1 (Storytold v1.6.13)"
)
TOOLS = (
    "media_import",
    "command_run",
    "command_list",
    "sequence_inspect",
    "doc_inspect",
    "render_frame",
)
COMMANDS = {
    "file.newSequence",
    "timeline.place",
    "clip.speedDuration",
    "clip.audioGain",
    "sequence.applyVideoTransition",
    "sequence.applyAudioTransition",
    "effects.setParam",
    "effects.list",
    "essentialSound.generateDucking",
    "graphics.newText",
    "captions.import",
    "file.saveAs",
    "file.open",
    "media.findMissing",
    "media.status",
    "file.exportMedia",
    "jobs.list",
    "jobs.cancel",
}
# Native commands that download models inside the app. Never part of a composition
# plan; the host asks the user separately (a ``native_download`` approval) first.
AUTHORIZATION_REQUIRED_COMMANDS = frozenset({"tts.downloadVoices", "transcript.downloadModel"})
DISSOLVES = {"fade", "dissolve", "crossfade", "cross_dissolve", "cross-dissolve", "mix"}
NO_TRANSITION = {"", "cut", "none", "hard", "hard_cut", "hard-cut"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mxf"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif", ".exr", ".psd"}
AUDIO_EXT = {".wav", ".mp3", ".flac", ".aif", ".aiff", ".ogg", ".m4a", ".aac", ".opus"}


class PlanError(ValueError):
    """The edit cannot be expressed as a verified native plan; ``blockers`` says why."""

    def __init__(self, blockers: list[dict[str, Any]]) -> None:
        self.blockers = blockers
        super().__init__("; ".join(b["message"] for b in blockers))


def _sha(data: Any) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def media_kind(path: str) -> str | None:
    ext = Path(path).suffix.lower()
    return (
        "video"
        if ext in VIDEO_EXT
        else "image"
        if ext in IMAGE_EXT
        else "audio"
        if ext in AUDIO_EXT
        else None
    )


def resolve_source(source: str, assets: dict[str, dict[str, Any]], base: Path | None) -> str | None:
    if source in assets:
        source = assets[source].get("path") or ""
    if not source:
        return None
    p = Path(source)
    if not p.is_absolute() and base is not None:
        p = base / p
    return str(p.resolve()) if p.exists() else None


def _gain_db(volume: float) -> float:
    if volume <= 0:
        return -96.0
    return round(20 * math.log10(volume), 2)


def build_plan(
    edit_decisions: dict[str, Any],
    asset_manifest: dict[str, Any] | None,
    *,
    project_dir: str | Path,
    sequence: dict[str, Any],
    project_name: str = "timeline",
    export_name: str = "final.mp4",
    audio_mix_owner: str = "filmcraft",
    audio_mix_path: str | None = None,
    export_overrides: dict[str, Any] | None = None,
    media_durations: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Approved edit -> ordered native FilmCraft calls with exact integer timing.

    ``sequence`` = {width, height, fps, sample_rate?}. ``audio_mix_owner='soundcraft'``
    means SoundCraft delivered the finished mix as a file (``audio_mix_path``, its verified
    export); FilmCraft then places that one file instead of building the mix. Source-clip
    audio follows ``audio.source_audio``: ``keep``, ``mute``, or ``auto`` (kept unless the
    edit has narration or a mix); kept footage audio stays on A1 and the other audio goes below
    it. Raises :class:`PlanError` with structured blockers rather than producing a
    degraded plan.

    Source ranges are checked against each file's real length (``media_durations``
    or ffprobe): FilmCraft accepts a span longer than its media and fills the rest,
    which a live run on 2026-12-16 showed (3.5 s placed from a 3.0 s WAV).
    """
    project_dir = Path(project_dir).resolve()
    known = dict(media_durations or {})
    notes: list[str] = []

    def length(path: str) -> Fraction | None:
        if path not in known:
            try:
                fmt = ffprobe(path).get("format", {})
                known[path] = float(fmt["duration"]) if fmt.get("duration") else None
            except Exception:  # noqa: BLE001 - unknown length is reported, not guessed
                known[path] = None
                notes.append(f"length of {Path(path).name} unknown: its source range is unchecked")
        return exact(known[path]) if known[path] is not None else None

    def within_media(ref: str | None, used_by: str, end: Fraction) -> None:
        if ref is None or media[ref]["kind"] == "image":
            return
        total = length(media[ref]["path"])
        if total is not None and end > total + Fraction(1, 1000) + 1 / fps:
            blockers.append(
                {
                    "code": "source_range",
                    "message": f"{used_by}: needs {float(end):.3f} s of {Path(media[ref]['path']).name}, which is "
                    f"{float(total):.3f} s long; FilmCraft would pad it, so fix the edit",
                }
            )

    runtime = (edit_decisions.get("render_runtime") or "").lower()
    blockers: list[dict[str, Any]] = []
    if runtime != "native":
        blockers.append(
            {
                "code": "unsupported_runtime" if runtime else "runtime_missing",
                "message": f"render_runtime must be 'native' (locked at proposal); got '{runtime or 'nothing'}'.",
            }
        )
    if audio_mix_owner not in ("filmcraft", "soundcraft"):
        blockers.append(
            {"code": "mix_owner", "message": "audio_mix_owner must be filmcraft or soundcraft"}
        )
    if audio_mix_owner == "soundcraft" and not audio_mix_path:
        blockers.append(
            {
                "code": "mix_missing",
                "message": "SoundCraft owns the mix but no verified mix file was given",
            }
        )

    fps = parse_fps(sequence["fps"])
    try:
        frames_to_ticks(1, fps)
    except ValueError as exc:
        blockers.append({"code": "fps_timebase", "message": str(exc)})
    width, height = int(sequence["width"]), int(sequence["height"])
    sample_rate = int(sequence.get("sample_rate", 48000))

    assets = {
        a["id"]: a
        for a in (asset_manifest or {}).get("assets", [])
        if isinstance(a, dict) and "id" in a
    }
    media: dict[str, dict[str, Any]] = {}

    def media_ref(source: str, used_by: str, expect: set[str]) -> str | None:
        path = resolve_source(source, assets, project_dir)
        if path is None:
            blockers.append(
                {
                    "code": "media_missing",
                    "message": f"{used_by}: source '{source}' does not resolve to an existing file",
                }
            )
            return None
        kind = media_kind(path)
        if kind not in expect:
            blockers.append(
                {
                    "code": "media_kind",
                    "message": f"{used_by}: {Path(path).name} is {kind or 'an unsupported format'}, expected {sorted(expect)}",
                }
            )
            return None
        for ref, row in media.items():
            if row["path"] == path:
                row["used_by"].append(used_by)
                return ref
        ref = f"m{len(media) + 1}"
        media[ref] = {"ref": ref, "path": path, "kind": kind, "used_by": [used_by]}
        return ref

    steps: list[dict[str, Any]] = []
    # Edit fields the plan cannot express natively. They are reported, never silently dropped.
    unapplied: list[str] = []

    def step(
        command: str | None,
        params: dict[str, Any],
        purpose: str,
        *,
        tool: str = "command_run",
        produces: str | None = None,
        mutating: bool = True,
        resolve: dict[str, Any] | None = None,
    ) -> None:
        row: dict[str, Any] = {
            "n": len(steps) + 1,
            "app": "filmcraft",
            "tool": tool,
            "command": command,
            "params": params,
            "purpose": purpose,
            "mutating": mutating,
        }
        if produces:
            row["produces"] = produces
        if resolve:
            row["resolve"] = resolve
        steps.append(row)

    # ---- primary picture track (V1): back-to-back at exact integer frames ----
    cuts = edit_decisions.get("cuts") or []
    if not cuts:
        blockers.append({"code": "no_cuts", "message": "edit_decisions has no cuts"})
    placements: list[dict[str, Any]] = []
    cursor = 0
    for cut in cuts:
        cid = cut.get("id") or f"cut{len(placements) + 1}"
        layer = cut.get("layer", "primary")
        if layer != "primary":
            blockers.append(
                {
                    "code": "cut_layer",
                    "message": f"{cid}: layer '{layer}' is not part of the cut sequence; express it as an overlays[] "
                    "entry (timeline start/end, placed on V2) or a background asset",
                }
            )
            continue
        if cut.get("backgroundColor") and not cut.get("title"):
            unapplied.append(
                f"{cid}: backgroundColor {cut['backgroundColor']} (no backing colour is planned)"
            )
        speed = exact(cut.get("speed", 1) or 1)
        src_in, src_out = exact(cut["in_seconds"]), exact(cut["out_seconds"])
        if src_out <= src_in:
            blockers.append(
                {"code": "cut_range", "message": f"{cid}: out_seconds must exceed in_seconds"}
            )
            continue
        title = cut.get("title")
        out_frames = seconds_to_frames((src_out - src_in) / speed, fps)
        if out_frames < 1:
            blockers.append(
                {
                    "code": "cut_too_short",
                    "message": f"{cid}: shorter than one frame at {fps_label(fps)} fps",
                }
            )
            continue
        if title:
            placements.append({"cut": cid, "title": title, "start": cursor, "frames": out_frames})
        else:
            ref = media_ref(cut["source"], cid, {"video", "image"})
            if ref is None:
                continue
            within_media(ref, cid, src_out)
            placements.append(
                {
                    "cut": cid,
                    "media": ref,
                    "start": cursor,
                    "frames": out_frames,
                    "source_in": src_in,
                    "source_frames": seconds_to_frames(src_out - src_in, fps),
                    "speed": speed,
                    "kind": media[ref]["kind"],
                    "transform": cut.get("transform") or {},
                    "transition_in": (cut.get("transition_in") or "").lower(),
                    "transition_out": (cut.get("transition_out") or "").lower(),
                    "transition_frames": seconds_to_frames(
                        cut.get("transition_duration", 0.5) or 0, fps
                    ),
                }
            )
        cursor += out_frames
    duration_frames = cursor

    overlays = []
    for i, ov in enumerate(edit_decisions.get("overlays") or [], start=1):
        ref = media_ref(ov["asset_id"], f"overlay{i}", {"video", "image"})
        start, end = (
            seconds_to_frames(ov["start_seconds"], fps),
            seconds_to_frames(ov["end_seconds"], fps),
        )
        if ref and end > start:
            overlays.append(
                {"id": f"ov{i}", "media": ref, "start": start, "frames": end - start, "spec": ov}
            )
        elif ref:
            blockers.append(
                {"code": "overlay_range", "message": f"overlay{i}: end must be after start"}
            )

    audio = edit_decisions.get("audio") or {}
    narration = []
    for i, seg in enumerate((audio.get("narration") or {}).get("segments") or [], start=1):
        ref = media_ref(seg["asset_id"], f"narration{i}", {"audio"})
        if ref:
            row = {
                "id": f"n{i}",
                "media": ref,
                "start": seconds_to_frames(seg["start_seconds"], fps),
            }
            if seg.get("end_seconds") is not None:
                row["frames"] = seconds_to_frames(seg["end_seconds"], fps) - row["start"]
                within_media(ref, f"narration{i}", frames_to_seconds(row["frames"], fps))
            narration.append(row)
    music_cfg = audio.get("music") or edit_decisions.get("music") or {}
    music = None
    if music_cfg.get("asset_id"):
        ref = media_ref(music_cfg["asset_id"], "music", {"audio"})
        if music_cfg.get("loop"):
            blockers.append(
                {
                    "code": "music_loop",
                    "message": "music.loop is not planned: supply a bed at least as "
                    "long as the programme (SoundCraft can extend it) or end it with end_seconds",
                }
            )
        elif ref:
            music = {
                "media": ref,
                "cfg": music_cfg,
                "start": seconds_to_frames(music_cfg.get("start_seconds", 0) or 0, fps),
                "source_in": exact(music_cfg.get("source_in_seconds", 0) or 0),
                "end": (
                    seconds_to_frames(music_cfg["end_seconds"], fps)
                    if music_cfg.get("end_seconds") is not None
                    else None
                ),
            }
    sfx = []
    for i, fx in enumerate(audio.get("sfx") or [], start=1):
        if not fx.get("asset_id"):
            continue
        ref = media_ref(fx["asset_id"], f"sfx{i}", {"audio"})
        if ref:
            sfx.append(
                {
                    "id": f"sfx{i}",
                    "media": ref,
                    "start": seconds_to_frames(fx.get("start_seconds", 0), fps),
                    "volume": fx.get("volume", 1.0),
                }
            )

    mix = None
    if audio_mix_owner == "soundcraft" and audio_mix_path:
        ref = media_ref(audio_mix_path, "soundcraft_mix", {"audio"})
        if ref:
            mix = {"media": ref}
            narration, music, sfx = [], None, []  # inside the SoundCraft mix already
    external_audio = bool(mix or narration or music or sfx)
    # Source (camera) audio: kept unless a narration or a finished mix replaces it, or the edit says so.
    source_audio = (audio.get("source_audio") or "auto").lower()
    if source_audio not in ("auto", "keep", "mute"):
        blockers.append(
            {"code": "source_audio", "message": "audio.source_audio must be auto, keep or mute"}
        )
    mute_source = source_audio == "mute" or (source_audio == "auto" and bool(mix or narration))
    # Kept footage audio stays on A1, so the mix, narration, music and sfx go on the tracks below it
    # (placed on A1 they would overwrite it).
    source_on_a1 = not mute_source and any(p.get("kind") == "video" for p in placements)

    subtitles = edit_decisions.get("subtitles") or {}
    caption_path = None
    if subtitles.get("enabled") and subtitles.get("source"):
        styled = [
            k
            for k in (
                "font",
                "font_size",
                "color",
                "outline_color",
                "background",
                "position",
                "max_words_per_line",
            )
            if subtitles.get(k) is not None
        ]
        if (subtitles.get("style") or "sentence") in ("word-by-word", "karaoke"):
            styled.append(f"style {subtitles['style']}")
        if styled:
            unapplied.append(
                "captions use FilmCraft's caption style; not applied: " + ", ".join(styled)
            )
        caption_path = resolve_source(subtitles["source"], assets, project_dir)
        if caption_path is None or Path(caption_path).suffix.lower() not in {
            ".srt",
            ".vtt",
            ".scc",
            ".mcc",
            ".stl",
            ".ttml",
            ".dfxp",
        }:
            blockers.append(
                {
                    "code": "captions",
                    "message": "subtitles.source must be an existing caption file (SRT/VTT/…)",
                }
            )

    if music:
        total = length(media[music["media"]]["path"])
        stop = music["end"] if music["end"] is not None else duration_frames
        if stop <= music["start"]:
            blockers.append(
                {"code": "music_range", "message": "music: end_seconds must be after start_seconds"}
            )
        else:
            wanted = stop - music["start"]
            if total is not None:
                available = seconds_to_frames(max(total - music["source_in"], Fraction(0)), fps)
                if available < wanted:
                    if music["end"] is not None:
                        within_media(
                            music["media"],
                            "music",
                            music["source_in"] + frames_to_seconds(wanted, fps),
                        )
                    else:
                        unapplied.append(
                            f"music ends at {float(frames_to_seconds(music['start'] + available, fps)):.3f} s, "
                            f"before the programme ({float(frames_to_seconds(duration_frames, fps)):.3f} s); "
                            "it is not looped"
                        )
                        wanted = available
            music["frames"] = wanted

    if blockers:
        raise PlanError(blockers)

    # ---- steps ----
    if media:
        step(
            None,
            {"paths": [m["path"] for m in media.values()]},
            "import every referenced media file once; bind each returned item id to its $media ref",
            tool="media_import",
            produces="media_items",
        )
    step(
        "file.newSequence",
        {
            "name": project_name,
            "width": width,
            "height": height,
            "fps": round(float(fps), 3),
            "sampleRate": sample_rate,
            "video": max(1, 1 + bool(overlays)),
            "audio": max(1, source_on_a1 + bool(mix) + bool(narration) + bool(music) + bool(sfx)),
        },
        f"sequence {width}x{height} @ {fps_label(fps)} fps; confirm the live rate with sequence_inspect before placing",
        produces="sequence",
    )
    step(
        None,
        {},
        "read back the sequence rate and tick base; abort if it differs from the plan",
        tool="sequence_inspect",
        mutating=False,
    )

    for p in placements:
        if "title" in p:
            t = p["title"]
            params = {
                "text": t.get("text", ""),
                "seconds": float(frames_to_seconds(p["frames"], fps)),
                "track": 0,
                "time": frames_to_ticks(p["start"], fps),
            }
            if t.get("size"):
                params["size"] = t["size"]
            if t.get("font"):
                params["font"] = t["font"]
            step("graphics.newText", params, f"{p['cut']}: title card", produces=f"clip:{p['cut']}")
            continue
        place = {
            "item": {"$media": p["media"]},
            "track": "V1",
            "time": frames_to_ticks(p["start"], fps),
            "insert": False,
            "duration": frames_to_ticks(
                p["frames"] if p["kind"] == "image" else p["source_frames"], fps
            ),
        }
        if p["kind"] == "video":
            place["sourceIn"] = {"seconds": float(p["source_in"])}
            if mute_source:
                place["audio"] = False  # the planned narration or mix replaces the source audio
            else:
                place["audioTrack"] = "A1"
        step(
            "timeline.place",
            place,
            f"{p['cut']}: place on V1 at frame {p['start']}",
            produces=f"clip:{p['cut']}",
        )
        if p["kind"] == "video" and p["speed"] != 1:
            step(
                "clip.speedDuration",
                {"clips": [{"$clip": p["cut"]}], "speed": float(p["speed"] * 100), "ripple": False},
                f"{p['cut']}: speed {float(p['speed'])}x; sequence_inspect must then show {p['frames']} frames",
            )
        tf = p["transform"] or {}
        static = {
            k: tf[k] for k in ("scale", "position") if tf.get(k) not in (None, 1, 1.0, "center")
        }
        if static:
            step(
                "effects.setParam",
                {"clip": {"$clip": p["cut"]}, "effect": "motion", "values": static},
                f"{p['cut']}: static framing {json.dumps(static)}",
                resolve={
                    "via": "sequence_inspect",
                    "need": "the motion effect's scale/position parameter names and "
                    "units for this clip; convert the named position to coordinates; never guess",
                },
            )
        if tf.get("crop"):
            step(
                "effects.apply",
                {"clips": [{"$clip": p["cut"]}], "effect": None, "values": tf["crop"]},
                f"{p['cut']}: crop {json.dumps(tf['crop'])}",
                resolve={
                    "via": "command_run effects.list",
                    "params": {"kind": "VideoEffect"},
                    "need": "the installed crop effect and its edge parameters; block if none exists",
                },
            )
        anim = tf.get("animation")
        if anim and anim != "static":
            step(
                "effects.setParam",
                {"clip": {"$clip": p["cut"]}, "effect": "motion", "keyframe": True},
                f"{p['cut']}: '{anim}' motion keyframes at clip start and end",
                resolve={
                    "via": "sequence_inspect",
                    "need": "the motion effect's scale/position parameter names "
                    "and ranges for this clip; never guess a parameter name",
                },
            )
    for prev, nxt in zip(placements, placements[1:], strict=False):
        kind = nxt.get("transition_in") or prev.get("transition_out") or ""
        if kind in NO_TRANSITION or "title" in nxt or "title" in prev:
            continue
        frames = nxt.get("transition_frames") or seconds_to_frames(Fraction(1, 2), fps)
        params = {"clip": {"$clip": nxt["cut"]}, "edge": "in", "align": "center", "frames": frames}
        if kind in DISSOLVES:
            params["effect"] = "cross_dissolve"
            step(
                "sequence.applyVideoTransition",
                params,
                f"{prev['cut']}->{nxt['cut']}: cross dissolve, {frames} frames",
            )
        else:
            params["effect"] = None
            step(
                "sequence.applyVideoTransition",
                params,
                f"{prev['cut']}->{nxt['cut']}: '{kind}' transition",
                resolve={
                    "via": "command_run effects.list",
                    "params": {"kind": "VideoTransition"},
                    "need": f"the installed transition matching '{kind}'; block if none matches",
                },
            )

    for ov in overlays:
        step(
            "timeline.place",
            {
                "item": {"$media": ov["media"]},
                "track": "V2",
                "time": frames_to_ticks(ov["start"], fps),
                "insert": False,
                "duration": frames_to_ticks(ov["frames"], fps),
                "audio": False,
            },
            f"{ov['id']}: overlay on V2",
            produces=f"clip:{ov['id']}",
        )
        spec = ov["spec"]
        if spec.get("position") or spec.get("opacity") is not None or spec.get("animation"):
            step(
                "effects.setParam",
                {"clip": {"$clip": ov["id"]}, "effect": "motion"},
                f"{ov['id']}: position/scale/opacity {json.dumps({k: spec.get(k) for k in ('position', 'opacity', 'animation') if spec.get(k) is not None})}",
                resolve={
                    "via": "sequence_inspect",
                    "need": "motion/opacity parameter names and units for this clip",
                },
            )

    track = 2 if source_on_a1 else 1
    if mix:
        step(
            "timeline.place",
            {
                "item": {"$media": mix["media"]},
                "track": f"A{track}",
                "time": 0,
                "insert": False,
                "video": False,
                "duration": frames_to_ticks(duration_frames, fps),
            },
            f"the verified SoundCraft mix on A{track} (SoundCraft owns levels, ducking and fades)",
            produces="clip:mix",
        )
        track += 1
    if narration:
        for seg in narration:
            params = {
                "item": {"$media": seg["media"]},
                "track": f"A{track}",
                "time": frames_to_ticks(seg["start"], fps),
                "insert": False,
                "video": False,
            }
            if seg.get("frames"):
                params["duration"] = frames_to_ticks(seg["frames"], fps)
            step(
                "timeline.place",
                params,
                f"{seg['id']}: narration on A{track}",
                produces=f"clip:{seg['id']}",
            )
        track += 1
    if music:
        cfg = music["cfg"]
        place = {
            "item": {"$media": music["media"]},
            "track": f"A{track}",
            "time": frames_to_ticks(music["start"], fps),
            "insert": False,
            "video": False,
            "duration": frames_to_ticks(music["frames"], fps),
        }
        if music["source_in"]:
            place["sourceIn"] = {"seconds": float(music["source_in"])}
        step(
            "timeline.place",
            place,
            f"music on A{track}, frames {music['start']}-{music['start'] + music['frames']}",
            produces="clip:music",
        )
        if cfg.get("volume") is not None:
            step(
                "clip.audioGain",
                {"clips": [{"$clip": "music"}], "mode": "set", "db": _gain_db(cfg["volume"])},
                f"music gain {cfg['volume']} -> {_gain_db(cfg['volume'])} dB",
            )
        for edge, key in (("in", "fade_in_seconds"), ("out", "fade_out_seconds")):
            if cfg.get(key):
                step(
                    "sequence.applyAudioTransition",
                    {
                        "clip": {"$clip": "music"},
                        "effect": "constant_power",
                        "edge": edge,
                        "align": "start" if edge == "in" else "end",
                        "frames": seconds_to_frames(cfg[key], fps),
                    },
                    f"music fade {edge}, {cfg[key]} s",
                )
        ducking = cfg.get("ducking")
        if isinstance(ducking, dict) and any(
            k in ducking for k in ("threshold_db", "reduction_db", "attack_ms", "release_ms")
        ):
            unapplied.append(
                "ducking thresholds/times: FilmCraft generateDucking uses its own settings"
            )
        if ducking and (
            ducking is True or (isinstance(ducking, dict) and ducking.get("enabled", True))
        ):
            step(
                "essentialSound.generateDucking",
                {"clips": [{"$clip": "music"}]},
                "duck music under dialogue; listen to the result (judgment stays with the host/user)",
                resolve={
                    "via": "command_list",
                    "need": "confirm the command is enabled and which clips need a "
                    "Dialogue/Music role first",
                },
            )
        track += 1
    for fx in sfx:
        step(
            "timeline.place",
            {
                "item": {"$media": fx["media"]},
                "track": f"A{track}",
                "time": frames_to_ticks(fx["start"], fps),
                "insert": False,
                "video": False,
            },
            f"{fx['id']}: sound effect",
            produces=f"clip:{fx['id']}",
        )
        if fx["volume"] != 1.0:
            step(
                "clip.audioGain",
                {"clips": [{"$clip": fx["id"]}], "mode": "set", "db": _gain_db(fx["volume"])},
                f"{fx['id']} gain",
            )

    if caption_path:
        step(
            "captions.import", {"path": caption_path}, "import the caption file as a caption track"
        )

    (project_dir / "native").mkdir(parents=True, exist_ok=True)
    (project_dir / "renders").mkdir(parents=True, exist_ok=True)
    project_path = str(project_dir / "native" / f"{project_name}.fcproj")
    export_path = str(project_dir / "renders" / export_name)
    step(
        None,
        {},
        "read back the whole timeline: clip count per track, durationFrames, offline flags",
        tool="sequence_inspect",
        mutating=False,
    )
    step(
        "file.saveAs",
        {"path": project_path},
        "save the editable project before export (media stays beside it)",
    )
    step("media.findMissing", {}, "pre-export gate: must list no missing media", mutating=False)
    export = {
        "path": export_path,
        "format": "h264",
        "width": width,
        "height": height,
        "fps": float(fps),
        "audio": bool(
            external_audio
            or (not mute_source and any(p.get("kind") == "video" for p in placements))
        ),
        "audioCodec": "aac",
        "range": "entire",
        "wait": True,
    }
    if caption_path:
        export["burnCaptions"] = (subtitles.get("style") or "burn") != "sidecar"
        if not export["burnCaptions"]:
            export["captionSidecar"] = "srt"
    export.update(export_overrides or {})
    step(
        "file.exportMedia",
        export,
        "export; the result's offlineMedia must be [] and encoder/warnings are recorded",
    )
    step(
        "file.open",
        {"path": project_path},
        "reopen the saved project for verification",
        mutating=False,
    )
    step(
        None,
        {},
        "reopened timeline must match the plan (durationFrames, clips)",
        tool="sequence_inspect",
        mutating=False,
    )
    step("media.findMissing", {}, "reopened project must list no missing media", mutating=False)
    spots = sorted({0, duration_frames // 2, max(duration_frames - 1, 0)})
    for f in spots:
        step(
            None,
            {"seconds": float(frames_to_seconds(f, fps)), "max_side": 960},
            f"spot frame {f} for visual review",
            tool="render_frame",
            mutating=False,
        )

    used_commands = sorted({s["command"] for s in steps if s["command"]})
    if AUTHORIZATION_REQUIRED_COMMANDS & set(used_commands):  # never stripped by python -O
        raise PlanError(
            [
                {
                    "code": "native_download_in_plan",
                    "message": "plans never download models inside the app; ask the user first",
                }
            ]
        )
    used_tools = sorted({s["tool"] for s in steps})
    counts = {"V1": sum(1 for p in placements), "V2": len(overlays)}
    plan = {
        "version": "1.0",
        "kind": "native_composition_plan",
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "timeline_owner": "filmcraft",
        "audio_mix_owner": audio_mix_owner,
        "command_evidence": COMMAND_EVIDENCE,
        "inputs": {
            "edit_decisions_sha256": _sha(edit_decisions),
            "asset_manifest_sha256": _sha(asset_manifest or {}),
        },
        "sequence": {
            "name": project_name,
            "width": width,
            "height": height,
            "fps": fps_label(fps),
            "sample_rate": sample_rate,
            "ticks_per_second": FILMCRAFT_TICKS_PER_SECOND,
            "duration_frames": duration_frames,
            "duration_seconds": str(frames_to_seconds(duration_frames, fps)),
        },
        "media": list(media.values()),
        "steps": steps,
        "required": {"tools": used_tools, "commands": used_commands},
        "expected": {
            "duration_frames": duration_frames,
            "clips": counts,
            "narration_segments": len(narration),
            "soundcraft_mix": bool(mix),
            "music": bool(music),
            "sfx": len(sfx),
            "captions": bool(caption_path),
            "has_audio": export["audio"],
            "spot_frames": spots,
        },
        "project_path": project_path,
        "export": export,
        "gates": [
            "pre_export_media",
            "export_result",
            "file",
            "probe",
            "reopen",
            "spot_frames",
            "freshness",
        ],
        "notes": notes
        + ["FilmCraft does not create folders: the planner creates native/ and renders/ first."],
        "unapplied": unapplied,
    }
    plan["plan_id"] = _sha({k: v for k, v in plan.items() if k != "created_at"})[:16]
    return plan


# --------------------------------------------------------------------------- verification


def ffprobe(path: str | Path) -> dict[str, Any]:
    exe = shutil.which("ffprobe")
    if not exe:
        raise RuntimeError("ffprobe is required for export verification")
    out = subprocess.run(
        [exe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {out.stderr.strip()[:300]}")
    return json.loads(out.stdout)


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _gate(name: str, ok: bool | None, detail: str, **facts: Any) -> dict[str, Any]:
    return {
        "gate": name,
        "status": "passed" if ok else ("pending" if ok is None else "failed"),
        "detail": detail,
        **facts,
    }


def _offline(result: Any) -> list | None:
    """offlineMedia from an export result in any of its documented shapes; None when absent."""
    if not isinstance(result, dict):
        return None
    if "offlineMedia" in result:
        return result["offlineMedia"]
    for key in ("result", "job"):
        if isinstance(result.get(key), dict) and "offlineMedia" in result[key]:
            return result[key]["offlineMedia"]
    return None


def verify_export(
    plan: dict[str, Any], receipts: dict[str, Any], *, probe: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Judge an export against its plan. A completed job or a non-empty file is never enough.

    ``receipts`` (verbatim native results the host recorded):
      pre_export_missing   - media.findMissing result before export
      export_result        - file.exportMedia result (wait: true) or the finished jobs.list entry
      reopen_sequence      - sequence_inspect after file.open of the saved project
      reopen_missing       - media.findMissing after reopening
      spot_frames          - [{seconds, ok}] render_frame receipts (visual judgment stays with the host)
      project_sha256       - optional; hash of the saved project the export was made from
    """
    seq = plan["sequence"]
    fps = parse_fps(seq["fps"])
    expected_frames = int(seq["duration_frames"])
    gates: list[dict[str, Any]] = []

    pre = receipts.get("pre_export_missing")
    pre_list = (
        pre
        if isinstance(pre, list)
        else (pre or {}).get("missing")
        if isinstance(pre, dict)
        else None
    )
    gates.append(
        _gate(
            "pre_export_media",
            None if pre is None else not pre_list,
            "media.findMissing before export" + ("" if pre is not None else ": receipt missing"),
            missing=pre_list,
        )
    )

    result = receipts.get("export_result")
    offline = _offline(result)
    is_error = isinstance(result, dict) and (result.get("isError") or result.get("error"))
    ok_export = None if result is None else (not is_error and offline == [])
    detail = (
        "export receipt missing"
        if result is None
        else "export reported an error"
        if is_error
        else "offlineMedia absent from the export result: cannot prove media was present"
        if offline is None
        else f"{len(offline)} item(s) rendered as MEDIA NOT FOUND placeholders"
        if offline
        else "offlineMedia == []"
    )
    warnings = (result or {}).get("warnings") if isinstance(result, dict) else None
    gates.append(
        _gate(
            "export_result",
            ok_export,
            detail,
            offline_media=offline,
            warnings=warnings,
            encoder=(result or {}).get("encoder") if isinstance(result, dict) else None,
        )
    )

    out_path = Path(plan["export"]["path"])
    exists = out_path.is_file() and out_path.stat().st_size > 0
    digest = file_sha256(out_path) if exists else None
    gates.append(
        _gate(
            "file",
            exists,
            "export file exists and is non-empty" if exists else f"{out_path} missing or empty",
            path=str(out_path),
            sha256=digest,
            bytes=out_path.stat().st_size if exists else 0,
        )
    )

    facts: dict[str, Any] = {}
    if exists:
        try:
            probe = probe or ffprobe(out_path)
            vs = [s for s in probe.get("streams", []) if s.get("codec_type") == "video"]
            aus = [s for s in probe.get("streams", []) if s.get("codec_type") == "audio"]
            v = vs[0] if vs else {}
            rate = (
                Fraction(v["avg_frame_rate"])
                if v.get("avg_frame_rate") not in (None, "0/0")
                else None
            )
            duration = exact(probe.get("format", {}).get("duration") or v.get("duration") or 0)
            frames = (
                int(v["nb_frames"])
                if str(v.get("nb_frames", "")).isdigit()
                else seconds_to_frames(duration, fps)
            )
            facts = {
                "width": v.get("width"),
                "height": v.get("height"),
                "fps": str(rate) if rate else None,
                "frames": frames,
                "duration_seconds": float(duration),
                "video_codec": v.get("codec_name"),
                "audio_streams": len(aus),
                "sample_rate": int(aus[0]["sample_rate"])
                if aus and aus[0].get("sample_rate")
                else None,
                "channels": aus[0].get("channels") if aus else None,
            }
            problems = []
            if not vs:
                problems.append("no video stream")
            if (v.get("width"), v.get("height")) != (seq["width"], seq["height"]):
                problems.append(
                    f"resolution {v.get('width')}x{v.get('height')} != {seq['width']}x{seq['height']}"
                )
            if rate is not None and abs(rate - fps) > Fraction(1, 1000):
                problems.append(f"frame rate {rate} != {seq['fps']}")
            if abs(frames - expected_frames) > 1:
                problems.append(f"{frames} frames != planned {expected_frames} (±1)")
            if plan["expected"].get("has_audio") and not aus:
                problems.append("planned audio is missing")
            if aus and facts["sample_rate"] and facts["sample_rate"] != seq["sample_rate"]:
                problems.append(f"sample rate {facts['sample_rate']} != {seq['sample_rate']}")
            gates.append(
                _gate(
                    "probe",
                    not problems,
                    "; ".join(problems) or "format, timing and streams match the plan",
                    **facts,
                )
            )
        except Exception as exc:  # noqa: BLE001 - a probe failure is a failed gate, not a crash
            gates.append(_gate("probe", False, f"probe failed: {exc}"))
    else:
        gates.append(_gate("probe", False, "nothing to probe"))

    reopen = receipts.get("reopen_sequence")
    if reopen is None:
        gates.append(_gate("reopen", None, "saved project not reopened yet"))
    else:
        dur = (reopen or {}).get("durationFrames")
        missing = receipts.get("reopen_missing")
        miss_list = (
            missing
            if isinstance(missing, list)
            else (missing or {}).get("missing")
            if isinstance(missing, dict)
            else None
        )
        problems = []
        if dur is None or abs(int(dur) - expected_frames) > 1:
            problems.append(f"reopened durationFrames {dur} != planned {expected_frames}")
        if missing is None:
            problems.append("media.findMissing after reopen not recorded")
        elif miss_list:
            problems.append(f"{len(miss_list)} media item(s) missing after reopen")
        gates.append(
            _gate(
                "reopen", not problems, "; ".join(problems) or "reopened project matches the plan"
            )
        )

    spots = receipts.get("spot_frames")
    gates.append(
        _gate(
            "spot_frames",
            None if not spots else all(s.get("ok") for s in spots),
            "frames rendered for visual review; quality judgment stays with the host/user"
            if spots
            else "no spot frames recorded",
        )
    )

    proj = Path(plan["project_path"])
    fresh_ok = None
    detail = "project hash not supplied"
    if receipts.get("project_sha256") and proj.is_file():
        fresh_ok = file_sha256(proj) == receipts["project_sha256"]
        detail = (
            "export made from the current saved project"
            if fresh_ok
            else "project changed since export: export is stale"
        )
    gates.append(_gate("freshness", fresh_ok, detail, project_path=str(proj)))

    failed = [g["gate"] for g in gates if g["status"] == "failed"]
    pending = [g["gate"] for g in gates if g["status"] == "pending"]
    status = "failed" if failed else ("incomplete" if pending else "verified")
    return {
        "version": "1.0",
        "kind": "native_export_verification",
        "plan_id": plan.get("plan_id"),
        "status": status,
        "failed_gates": failed,
        "pending_gates": pending,
        "gates": gates,
        "output": {"path": str(out_path), "sha256": digest, **facts},
        "native_project": {
            "path": str(proj),
            "sha256": file_sha256(proj) if proj.is_file() else None,
        },
        "verified_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "notice": "Deterministic gates only. A verified status is not a quality approval.",
    }
