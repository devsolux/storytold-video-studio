"""Captions on the native timeline.

FilmCraft imports the caption file (captions.import) and burns or sidecars it with
its own caption style. Styling FilmCraft cannot express is reported as not applied,
never dropped silently, and the edit schema has no free-form styling object.
"""

from __future__ import annotations

import jsonschema
import pytest

from storytold_video.native.filmcraft import build_plan
from storytold_video.schemas.artifacts import validate_artifact


def _edit(tmp_path, subtitles: dict) -> dict:
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"v")
    return {
        "version": "1.0",
        "render_runtime": "native",
        "renderer_family": "explainer-data",
        "cuts": [{"id": "c1", "source": str(clip), "in_seconds": 0, "out_seconds": 1}],
        "subtitles": subtitles,
    }


def _plan(tmp_path, edit):
    return build_plan(
        edit,
        {"version": "1.0", "assets": []},
        project_dir=tmp_path,
        sequence={"width": 1280, "height": 720, "fps": 24},
        media_durations={edit["cuts"][0]["source"]: 1.0},
    )


def _captions(tmp_path):
    path = tmp_path / "captions.srt"
    path.write_text("1\n00:00:00,000 --> 00:00:01,000\nhello\n", encoding="utf-8")
    return str(path)


def test_schema_has_no_free_form_caption_styling(tmp_path):
    validate_artifact("edit_decisions", _edit(tmp_path, {"enabled": True, "style": "burn"}))
    with pytest.raises(jsonschema.ValidationError):
        validate_artifact(
            "edit_decisions", _edit(tmp_path, {"enabled": True, "caption_props": {"fontSize": 59}})
        )


def test_plan_imports_and_burns_captions(tmp_path):
    plan = _plan(tmp_path, _edit(tmp_path, {"enabled": True, "source": _captions(tmp_path)}))
    assert "captions.import" in plan["required"]["commands"]
    assert plan["expected"]["captions"] is True
    assert plan["unapplied"] == []


def test_styling_filmcraft_cannot_express_is_reported(tmp_path):
    edit = _edit(
        tmp_path,
        {
            "enabled": True,
            "source": _captions(tmp_path),
            "style": "word-by-word",
            "font": "Inter",
            "font_size": 48,
        },
    )
    plan = _plan(tmp_path, edit)
    assert "captions.import" in plan["required"]["commands"]
    [note] = [
        u for u in plan["unapplied"] if u.startswith("captions use FilmCraft's caption style")
    ]
    assert "style word-by-word" in note and "font" in note and "font_size" in note
