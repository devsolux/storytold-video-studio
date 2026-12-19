"""Remake timing: reference time -> output time, and moments -> resolved timeline spans.

Three clocks are kept apart and never mixed:

- **reference time**: the analysed reference, in frames of its *verified* constant rate
  or, for variable-rate media, in verified timestamps (seconds);
- **media time**: seconds inside a clip of the new piece (its trim points,
  ``edit_decisions.cuts[].in_seconds`` / ``out_seconds``);
- **timeline time**: integer frames of the output sequence (FilmCraft).

Every interval is half-open, ``[start, end)``: ``end`` is the first frame that is *not*
included, so ``end - 1`` is the last frame to inspect and two intervals that share a
boundary never overlap. Arithmetic is exact (``fractions.Fraction``, via
``storytold_video.native.timeline``); each boundary is rounded to a whole frame once and
reused, so neighbours that share a boundary always agree and a resumed run reproduces the
same frames.

The retained reference range maps onto the target range through ordered anchors with
piecewise-linear interpolation between them (the range ends are implicit anchors). The
mapping is the *intended* timing; the resolved spans come from the actual FilmCraft
placements (start, trim, speed, transitions) in the composition plan's ``timeline``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from storytold_video.native.timeline import exact, fps_label, parse_fps


class TimingError(ValueError):
    """An interval, anchor or rate that cannot be used as given."""


def canonical_sha256(data: Any) -> str:
    """SHA-256 of ``data`` as canonical JSON (sorted keys, no whitespace)."""
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def observation_fps(observations: dict[str, Any] | None) -> Fraction | None:
    """The reference rate, only when the analysis verified one constant rate."""
    timebase = (observations or {}).get("timebase") or {}
    if timebase.get("status") != "verified" or not timebase.get("fps"):
        return None
    return parse_fps(timebase["fps"])


def point_seconds(value: Any, unit: str, fps: Fraction | None) -> Fraction:
    """A reference point (frame or second) as exact seconds."""
    if unit == "frame":
        if fps is None:
            raise TimingError(
                "a frame position needs a verified reference frame rate; use seconds "
                "(verified timestamps) for variable-rate or unprobed media"
            )
        number = exact(value)
        if number.denominator != 1:
            raise TimingError(f"frame {value!r} is not a whole frame")
        return number / fps
    if unit == "second":
        return exact(value)
    raise TimingError(f"unknown unit {unit!r}")


def interval_seconds(interval: dict[str, Any], fps: Fraction | None) -> tuple[Fraction, Fraction]:
    """A half-open reference interval as exact seconds ``(start, end)``."""
    start = point_seconds(interval["start"], interval["unit"], fps)
    end = point_seconds(interval["end"], interval["unit"], fps)
    if end <= start:
        raise TimingError(
            f"interval [{interval['start']}, {interval['end']}) {interval['unit']}s is empty or reversed"
        )
    return start, end


@dataclass
class Mapping:
    """Piecewise-linear map from reference seconds to exact target frames."""

    source_start: Fraction
    source_end: Fraction
    target_fps: Fraction
    target_start: int
    target_end: int
    knots: list[tuple[Fraction, Fraction]]
    problems: list[dict[str, Any]] = field(default_factory=list)
    _rounded: dict[Fraction, int] = field(default_factory=dict, repr=False)

    def exact_frame(self, source_seconds: Fraction) -> Fraction:
        """The exact (unrounded) target frame of a reference time inside the range."""
        knots = self.knots
        if source_seconds <= knots[0][0]:
            return knots[0][1]
        for (s0, t0), (s1, t1) in zip(knots, knots[1:], strict=False):
            if source_seconds <= s1:
                return t0 + (source_seconds - s0) * (t1 - t0) / (s1 - s0)
        return knots[-1][1]

    def frame(self, source_seconds: Fraction) -> int:
        """The whole target frame of a boundary, rounded once and reused (ties to even)."""
        if source_seconds not in self._rounded:
            self._rounded[source_seconds] = round(self.exact_frame(source_seconds))
        return self._rounded[source_seconds]

    def map_interval(self, start: Fraction, end: Fraction) -> dict[str, Any]:
        """Map a half-open reference interval to target frames, flagging what cannot be kept."""
        row: dict[str, Any] = {"status": "ok", "notes": []}
        if end <= self.source_start or start >= self.source_end:
            row.update(status="out_of_range", start=None, end=None)
            row["notes"].append("outside the retained reference range")
            return row
        clamped_start, clamped_end = max(start, self.source_start), min(end, self.source_end)
        if (clamped_start, clamped_end) != (start, end):
            row["status"] = "partial"
            row["notes"].append("partly outside the retained reference range; only the inside maps")
        first, stop = self.frame(clamped_start), self.frame(clamped_end)
        row.update(
            start=first,
            end=stop,
            exact_start=str(self.exact_frame(clamped_start)),
            exact_end=str(self.exact_frame(clamped_end)),
        )
        if stop <= first:
            row["status"] = "collapsed"
            row["notes"].append(
                f"maps to no whole frame at {fps_label(self.target_fps)} fps "
                f"(exact [{float(self.exact_frame(clamped_start)):.3f}, "
                f"{float(self.exact_frame(clamped_end)):.3f}))"
            )
        return row

    def describe(self) -> dict[str, Any]:
        return {
            "source_seconds": [str(self.source_start), str(self.source_end)],
            "target": {
                "fps": fps_label(self.target_fps),
                "start_frame": self.target_start,
                "end_frame": self.target_end,
            },
            "knots": [[str(s), str(t)] for s, t in self.knots],
        }


def build_mapping(plan: dict[str, Any], observations: dict[str, Any] | None) -> Mapping:
    """The remake plan's anchors as a mapping; ``problems`` lists every anchor it rejected.

    An anchor outside the retained range, one that does not advance in reference time, or
    one whose target goes backwards (a reversed mapping) is rejected and reported; the
    mapping is still built from the remaining anchors so the other checks can run.
    """
    ref_fps = observation_fps(observations)
    target = plan["target"]
    target_fps = parse_fps(target["fps"])
    t_start, t_end = int(target["start_frame"]), int(target["end_frame"])
    if t_end <= t_start:
        raise TimingError("target end_frame must be after start_frame")
    s_start, s_end = interval_seconds(plan["reference"]["selected_range"], ref_fps)
    knots: list[tuple[Fraction, Fraction]] = [(s_start, Fraction(t_start))]
    problems: list[dict[str, Any]] = []
    anchors = sorted(
        plan.get("anchors") or [],
        key=lambda a: (exact(a["source"]["value"]), a["id"]),
    )
    for anchor in anchors:
        aid = anchor["id"]
        try:
            source = point_seconds(anchor["source"]["value"], anchor["source"]["unit"], ref_fps)
        except (TimingError, ValueError) as exc:
            problems.append({"code": "anchor_unit", "anchor_id": aid, "message": f"{aid}: {exc}"})
            continue
        target_frame = Fraction(int(anchor["target_frame"]))
        if not s_start < source < s_end:
            problems.append(
                {
                    "code": "anchor_out_of_range",
                    "anchor_id": aid,
                    "message": f"{aid}: reference point is not strictly inside the retained range",
                }
            )
            continue
        if not t_start <= target_frame <= t_end:
            problems.append(
                {
                    "code": "anchor_out_of_range",
                    "anchor_id": aid,
                    "message": f"{aid}: target frame {int(target_frame)} is outside [{t_start}, {t_end})",
                }
            )
            continue
        prev_s, prev_t = knots[-1]
        if source == prev_s:
            problems.append(
                {
                    "code": "anchor_duplicate",
                    "anchor_id": aid,
                    "message": f"{aid}: another anchor already pins this reference point",
                }
            )
            continue
        if target_frame < prev_t:
            problems.append(
                {
                    "code": "anchor_reversed",
                    "anchor_id": aid,
                    "message": f"{aid}: target frame {int(target_frame)} comes before the previous "
                    f"anchor's {float(prev_t):g}; the mapping would run backwards",
                }
            )
            continue
        knots.append((source, target_frame))
    knots.append((s_end, Fraction(t_end)))
    for (s0, t0), (s1, t1) in zip(knots, knots[1:], strict=False):
        if t1 == t0:
            problems.append(
                {
                    "code": "anchor_collapse",
                    "message": f"reference [{float(s0):.3f}, {float(s1):.3f}) s maps to no output "
                    "time: everything in it collapses",
                }
            )
    return Mapping(
        source_start=s_start,
        source_end=s_end,
        target_fps=target_fps,
        target_start=t_start,
        target_end=t_end,
        knots=knots,
        problems=problems,
    )


def map_events(
    mapping: Mapping, observations: dict[str, Any], event_ids: list[str]
) -> dict[str, dict[str, Any]]:
    """Map observed events by id; an unknown id or an unusable interval is reported, not guessed."""
    ref_fps = observation_fps(observations)
    events = {e.get("id"): e for e in observations.get("events") or [] if isinstance(e, dict)}
    out: dict[str, dict[str, Any]] = {}
    for eid in event_ids:
        event = events.get(eid)
        if event is None:
            out[eid] = {"status": "unknown_event", "start": None, "end": None, "notes": []}
            continue
        try:
            start, end = interval_seconds(event["interval"], ref_fps)
        except (TimingError, ValueError, KeyError) as exc:
            out[eid] = {"status": "invalid", "start": None, "end": None, "notes": [str(exc)]}
            continue
        out[eid] = mapping.map_interval(start, end)
    return out


# --------------------------------------------------------------------------- resolution


def timeline_sha256(timeline: dict[str, Any] | None) -> str | None:
    return canonical_sha256(timeline) if timeline else None


def _cut_rows(timeline: dict[str, Any]) -> list[dict[str, Any]]:
    return [c for c in timeline.get("cuts") or [] if isinstance(c, dict)]


def resolve_binding(
    binding: dict[str, Any], timeline: dict[str, Any], *, cache: dict | None = None
) -> dict[str, Any]:
    """One binding -> its span on the output timeline, from the actual FilmCraft placements.

    The span is half-open in timeline frames. ``visible_start``/``visible_end`` widen it
    where a centred transition shows the clip before its cut point or after its end.
    """
    cache = {} if cache is None else cache
    fps = parse_fps(timeline["fps"])
    cuts = _cut_rows(timeline)
    layer = binding.get("layer")
    row: dict[str, Any] = {"layer": layer, "status": "ok", "notes": []}

    if layer in ("picture", "title") or (layer == "audio" and binding.get("cut_id")):
        cid = binding.get("cut_id")
        index = next((i for i, c in enumerate(cuts) if c.get("id") == cid), None)
        if index is None:
            row.update(status="dangling", message=f"cut {cid!r} is not on the timeline")
            return row
        cut = cuts[index]
        row["cut_id"] = cid
        start, frames = int(cut["start"]), int(cut["frames"])
        first, stop = start, start + frames
        media = binding.get("media_interval")
        if media:
            if cut.get("kind") in ("image", "title"):
                row.update(
                    status="invalid",
                    message=f"cut {cid!r} is a {cut.get('kind')}: it has no media time to trim",
                )
                return row
            source_in, speed = Fraction(cut["source_in"]), Fraction(cut["speed"])
            media_out = source_in + Fraction(frames) / fps * speed
            m0, m1 = exact(media["start_seconds"]), exact(media["end_seconds"])
            if m1 <= m0:
                row.update(status="invalid", message="media_interval is empty or reversed")
                return row
            if m1 <= source_in or m0 >= media_out:
                row.update(
                    status="trimmed_away",
                    message=f"media [{float(m0):.3f}, {float(m1):.3f}) s is outside what cut {cid!r} "
                    f"uses ([{float(source_in):.3f}, {float(media_out):.3f}) s)",
                )
                return row
            if m0 < source_in or m1 > media_out:
                row["status"] = "partial"
                row["notes"].append(f"partly trimmed by cut {cid!r}; only the used part counts")

            def at(m: Fraction) -> int:
                key = (cid, m)
                if key not in cache:
                    cache[key] = start + round((m - source_in) / speed * fps)
                return cache[key]

            first = max(start, at(max(m0, source_in)))
            stop = min(start + frames, at(min(m1, media_out)))
            if stop <= first:
                row.update(status="collapsed", start=first, end=stop)
                row["notes"].append("shorter than one output frame after speed and trim")
                return row
        row.update(start=first, end=stop)
        lead = (cut.get("transition_in") or {}).get("frames") or 0
        nxt = cuts[index + 1] if index + 1 < len(cuts) else None
        tail_frames = ((nxt or {}).get("transition_in") or {}).get("frames") or 0
        row["visible_start"] = first - lead // 2 if lead and first == start else first
        row["visible_end"] = (
            stop + (tail_frames - tail_frames // 2)
            if tail_frames and stop == start + frames
            else stop
        )
        if row["visible_start"] != first or row["visible_end"] != stop:
            row["notes"].append("a centred transition shows part of it beyond its cut points")
        return row

    if layer == "overlay":
        index = binding.get("overlay")
        ov = next(
            (o for o in timeline.get("overlays") or [] if o.get("index") == index),
            None,
        )
        if ov is None:
            row.update(status="dangling", message=f"overlay {index} is not on the timeline")
            return row
        start = int(ov["start"])
        row.update(
            overlay=index,
            start=start,
            end=start + int(ov["frames"]),
            visible_start=start,
            visible_end=start + int(ov["frames"]),
        )
        return row

    if layer == "audio":
        index = binding.get("sfx")
        fx = next((s for s in timeline.get("sfx") or [] if s.get("index") == index), None)
        if fx is None:
            row.update(status="dangling", message=f"sfx {index} is not on the timeline")
            return row
        start = int(fx["start"])
        media = binding.get("media_interval")
        if media:
            length = exact(media["end_seconds"]) - exact(media["start_seconds"])
            stop = start + max(1, round(length * fps))
        else:
            stop = start + 1
            row["notes"].append("sound length unknown: onset only (give media_interval)")
        row.update(sfx=index, start=start, end=stop, visible_start=start, visible_end=stop)
        return row

    row.update(status="invalid", message=f"binding needs a cut_id, overlay or sfx for {layer!r}")
    return row


def resolve_moments(plan: dict[str, Any], timeline: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every moment's bindings resolved on the timeline, with the union span per moment."""
    cache: dict = {}
    out: dict[str, dict[str, Any]] = {}
    for moment in plan.get("moments") or []:
        spans = [resolve_binding(b, timeline, cache=cache) for b in moment.get("bindings") or []]
        good = [s for s in spans if s.get("start") is not None and s["status"] != "collapsed"]
        union = None
        if good:
            union = {
                "start": min(s["start"] for s in good),
                "end": max(s["end"] for s in good),
                "visible_start": min(s["visible_start"] for s in good),
                "visible_end": max(s["visible_end"] for s in good),
            }
        out[moment["id"]] = {"spans": spans, "span": union}
    return out


def cut_boundaries(timeline: dict[str, Any]) -> list[int]:
    """Timeline frames where one cut gives way to the next (the joins)."""
    cuts = _cut_rows(timeline)
    return [int(c["start"]) for c in cuts[1:]]


def seconds_label(frame: int, fps: Fraction) -> float:
    return float(Fraction(frame) / fps)
