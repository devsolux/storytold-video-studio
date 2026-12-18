"""subtitle_gen writes well-formed cues whatever the transcript looks like.

A blank line inside a segment's text ended the SRT/VTT cue early; whitespace-only
or empty words became empty cues; out-of-order word times gave a cue that ends before
it starts; karaoke cues were numbered index*100+word, which collides once a cue has
100 words; and SRT karaoke put transcript text holding ``<`` next to its own ``<b>``
markup, so players read it as tags.
"""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from storytold_video.tools.subtitle.subtitle_gen import SubtitleGen

_SRT_TIME = re.compile(r"^\d\d:\d\d:\d\d,\d\d\d --> \d\d:\d\d:\d\d,\d\d\d$")
_VTT_TIME = re.compile(r"^\d\d:\d\d:\d\d\.\d\d\d --> \d\d:\d\d:\d\d\.\d\d\d$")


def _render(tmp_path, segments, fmt="srt", **extra):
    out = tmp_path / f"subs.{fmt}"
    result = SubtitleGen().execute(
        {"segments": segments, "format": fmt, "output_path": str(out), **extra}
    )
    assert result.success, result.error
    return out.read_text(encoding="utf-8"), result


def _srt_blocks(content):
    """(number, start, end, text) per cue; asserts every block is a well-formed cue."""
    blocks = []
    for block in content.strip("\n").split("\n\n"):
        lines = block.split("\n")
        assert len(lines) >= 3, f"malformed cue block: {block!r}"
        assert lines[0].isdigit(), f"cue number missing: {block!r}"
        assert _SRT_TIME.match(lines[1]), f"timing line missing: {block!r}"
        start, end = lines[1].split(" --> ")
        text = "\n".join(lines[2:])
        assert text.strip(), f"empty cue: {block!r}"
        blocks.append((int(lines[0]), start, end, text))
    return blocks


def _vtt_blocks(content):
    blocks = []
    for block in content.split("\n\n")[1:]:
        if not block.strip():
            continue
        lines = block.strip("\n").split("\n")
        assert _VTT_TIME.match(lines[0]), f"timing line missing: {block!r}"
        assert "\n".join(lines[1:]).strip(), f"empty cue: {block!r}"
        blocks.append(lines)
    return blocks


@pytest.mark.parametrize("fmt", ["srt", "vtt"])
def test_a_blank_line_inside_segment_text_stays_in_one_cue(tmp_path, fmt):
    segments = [
        {"text": "First line\n\n  \nsecond line", "start": 0, "end": 2},
        {"text": "Next", "start": 2, "end": 3},
    ]
    content, result = _render(tmp_path, segments, fmt, max_words_per_cue=1)

    blocks = _srt_blocks(content) if fmt == "srt" else _vtt_blocks(content)
    assert len(blocks) == result.data["cue_count"] == 2
    assert "First line\nsecond line" in content


@pytest.mark.parametrize("style", ["none", "word_by_word", "karaoke"])
def test_empty_and_whitespace_words_make_no_cues(tmp_path, style):
    words = [
        {"word": "Hi", "start": 0.0, "end": 0.4},
        {"word": "   ", "start": 0.4, "end": 0.5},
        {"word": "", "start": 0.5, "end": 0.6},
        {"word": "there", "start": 0.6, "end": 1.0},
    ]
    content, _ = _render(tmp_path, [{"words": words}], highlight_style=style, max_words_per_cue=1)

    blocks = _srt_blocks(content)
    assert all("<b></b>" not in text for *_, text in blocks)
    assert [text.replace("<b>", "").replace("</b>", "") for *_, text in blocks] == ["Hi", "there"]


def test_out_of_order_word_times_never_end_a_cue_before_it_starts(tmp_path):
    words = [
        {"word": "late", "start": 1.0, "end": 1.5},
        {"word": "early", "start": 0.2, "end": 0.4},
    ]
    content, _ = _render(tmp_path, [{"words": words}])

    for _, start, end, _ in _srt_blocks(content):
        assert end >= start


def test_karaoke_cues_are_numbered_sequentially(tmp_path):
    words = [{"word": f"w{i}", "start": i * 0.1, "end": i * 0.1 + 0.1} for i in range(230)]
    content, _ = _render(
        tmp_path,
        [{"words": words}],
        highlight_style="karaoke",
        max_words_per_cue=120,
        max_chars_per_line=10_000,
    )

    numbers = [number for number, *_ in _srt_blocks(content)]
    assert numbers == list(range(1, len(words) + 1))


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
@pytest.mark.parametrize("style", ["none", "karaoke"])
def test_srt_transcript_angle_brackets_are_not_read_as_tags(tmp_path, style):
    words = [
        {"word": "<i>quoted</i>", "start": 0.0, "end": 0.5},
        {"word": "2<3", "start": 0.5, "end": 0.8},
        {"word": "x>y", "start": 0.8, "end": 1.0},
    ]
    source = tmp_path / "captions.srt"
    result = SubtitleGen().execute(
        {
            "segments": [{"words": words}],
            "format": "srt",
            "highlight_style": style,
            "output_path": str(source),
        }
    )
    assert result.success, result.error

    rendered_path = tmp_path / "captions.ass"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(source), str(rendered_path)],
        check=True,
        capture_output=True,
        timeout=10,
    )
    dialogue = [
        line.replace("\u2060", "")
        for line in rendered_path.read_text(encoding="utf-8").splitlines()
        if line.startswith("Dialogue:")
    ]
    assert dialogue
    for line in dialogue:
        assert "{\\i1}" not in line  # the transcript's <i> is text, not italics
        text = re.sub(r"\{\\[^}]*\}", "", line)  # drop our own bold overrides
        assert "<i>quoted</i>" in text
        assert "2<3 x>y" in text
    if style == "karaoke":
        assert all("{\\b1}" in line for line in dialogue)  # our highlight still works


def test_a_lone_angle_bracket_is_left_as_written():
    gen = SubtitleGen()
    assert gen._srt_text("I <3 this") == "I <3 this"
    assert gen._srt_words([{"word": "I"}, {"word": "<3"}, {"word": "this"}]) == ["I", "<3", "this"]
