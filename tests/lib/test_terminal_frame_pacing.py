"""Narration pacing must follow the terminal-scene frame cursor in
src/storytold_video/review/verify_scene_pacing.py (frame arithmetic for typed terminal scripts)."""

import math

import pytest

from storytold_video.review.verify_scene_pacing import assert_alignment, step_duration, trace


@pytest.mark.parametrize("fps", [24, 25, 30, 60])
def test_fractional_holds_are_rounded_to_frames(fps):
    step = {"kind": "out", "text": "ready", "holdSeconds": 0.15}
    assert step_duration(step, fps) == (max(2, math.ceil(0.08 * fps)) + math.ceil(0.15 * fps)) / fps


def test_fractional_pause_is_a_whole_frame():
    assert step_duration({"kind": "pause", "seconds": 0.01}, 30) == 1 / 30


def test_astral_command_uses_javascript_string_length():
    # JS text.length counts UTF-16 units: this command has 3, not 2.
    assert step_duration({"kind": "cmd", "text": "🌍!", "typeSpeed": 1, "holdSeconds": 0}, 30) == 3


def test_many_output_lines_do_not_accumulate_false_narration_alignment():
    steps = [{"kind": "out", "text": str(i)} for i in range(90)]
    # TerminalScene advances 8 frames per output at 30fps: final line at 712/30.
    assert trace(steps, quiet=True)[-1].video_time == 23.73
    assert_alignment(steps, 0, 24, [(712 / 30, "last line")], tolerance=0.05)
