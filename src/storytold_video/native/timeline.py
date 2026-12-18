"""Exact timeline arithmetic: rational frame rates, integer frames and native ticks.

Floating-point seconds drift over long timelines (a 30-minute film at 29.97 fps
accumulates visible error when each clip position is computed from float sums).
Every position here is an integer frame computed once from a rational rate, and
native positions are integer ticks derived from frames, so a timeline of any
length has zero accumulated drift.

FilmCraft's documented time base is 254,016,000,000 ticks per second, which is
divisible by every common rate including the NTSC 1000/1001 family, so a whole
frame is always a whole number of ticks. The rate itself must still be read from
the live sequence (``sequence_inspect``) before any conversion is trusted.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

FILMCRAFT_TICKS_PER_SECOND = 254_016_000_000

Number = int | float | str | Fraction | Decimal

_NTSC = {
    Fraction(2997, 100): Fraction(30000, 1001),
    Fraction(5994, 100): Fraction(60000, 1001),
    Fraction(23976, 1000): Fraction(24000, 1001),
    Fraction(11988, 100): Fraction(120000, 1001),
    Fraction(4795, 100): Fraction(48000, 1001),
}


def exact(value: Number) -> Fraction:
    """A number as an exact Fraction, reading floats through their shortest decimal repr."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, bool):
        raise TypeError("boolean is not a time value")
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError("time value must be finite")
        return Fraction(Decimal(repr(value)))
    try:
        if isinstance(value, str) and "/" in value:
            num, _, den = value.partition("/")
            return Fraction(int(num), int(den))
        return Fraction(Decimal(str(value)))
    except (ArithmeticError, ValueError):  # InvalidOperation, ZeroDivisionError, NaN/Infinity
        raise ValueError(f"not a finite number: {value!r}") from None


def parse_fps(value: Number) -> Fraction:
    """``30``, ``"30000/1001"``, ``29.97`` or ``23.976`` -> exact rate (NTSC decimals map to x/1001)."""
    fps = exact(value)
    fps = _NTSC.get(fps, fps)
    if fps <= 0 or fps > 1000:
        raise ValueError(f"unsupported frame rate {value!r}")
    return fps


def fps_label(fps: Fraction) -> str:
    return str(fps.numerator) if fps.denominator == 1 else f"{fps.numerator}/{fps.denominator}"


def seconds_to_frames(seconds: Number, fps: Fraction) -> int:
    """Nearest whole frame (half away from zero is irrelevant: ties round to even, deterministically)."""
    return round(exact(seconds) * fps)


def frames_to_seconds(frames: int, fps: Fraction) -> Fraction:
    return Fraction(frames) / fps


def frames_to_ticks(
    frames: int, fps: Fraction, ticks_per_second: int = FILMCRAFT_TICKS_PER_SECOND
) -> int:
    ticks = Fraction(frames * ticks_per_second) / fps
    if ticks.denominator != 1:
        raise ValueError(f"{fps_label(fps)} fps does not divide the native time base evenly")
    return ticks.numerator


def ticks_to_frames(
    ticks: int, fps: Fraction, ticks_per_second: int = FILMCRAFT_TICKS_PER_SECOND
) -> Fraction:
    return Fraction(ticks) * fps / ticks_per_second


def timecode(frames: int, fps: Fraction) -> str:
    """Non-drop-frame HH:MM:SS:FF on the nominal integer rate (display only)."""
    nominal = round(fps)
    hours, rem = divmod(frames, nominal * 3600)
    minutes, rem = divmod(rem, nominal * 60)
    seconds, ff = divmod(rem, nominal)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}:{ff:02d}"


def clip_count(
    total_seconds: Number,
    max_clip_seconds: Number,
    *,
    overlap_seconds: Number = 0,
    non_generated_seconds: Number = 0,
) -> int:
    """Minimum generated clips for a coverage, from the actual model limit and editorial structure.

    ``non_generated_seconds`` (titles, stills, stock, source footage) needs no clips;
    ``overlap_seconds`` is consumed between consecutive clips (handles for transitions).
    1,800 s with a 10 s limit and no overlap gives 180 - the floor for fully generated,
    non-overlapping coverage, not a plan.
    """
    total, limit = exact(total_seconds), exact(max_clip_seconds)
    overlap, other = exact(overlap_seconds), exact(non_generated_seconds)
    if limit <= 0 or overlap < 0 or overlap >= limit or other < 0:
        raise ValueError("invalid clip limits")
    need = total - other
    if need <= 0:
        return 0
    if need <= limit:
        return 1
    step = limit - overlap
    # first clip covers `limit`; each further clip adds `step`
    extra = need - limit
    n_extra = extra // step + (1 if extra % step else 0)
    return int(1 + n_extra)
