"""Asset-cache keys cover every input that changes the generated file.

piper_tts left out sentence_silence, comfyui_music left out the sampler settings and
the custom workflow, and face_restore left out bg_upsampler, so with the asset cache
on a rerun with a different setting restored the first call's file.
"""

from __future__ import annotations

import pytest

from storytold_video.tools.audio.comfyui_music import ComfyUIMusic
from storytold_video.tools.audio.piper_tts import PiperTTS
from storytold_video.tools.enhancement.face_restore import FaceRestore

CASES = [
    (PiperTTS, {"text": "Hello there.", "output_path": "out.wav"}, "sentence_silence", 0.8),
    (ComfyUIMusic, {"prompt": "calm piano", "seed": 7, "output_path": "m.mp3"}, "steps", 30),
    (ComfyUIMusic, {"prompt": "calm piano", "seed": 7, "output_path": "m.mp3"}, "cfg", 7.5),
    (
        ComfyUIMusic,
        {"prompt": "calm piano", "seed": 7, "output_path": "m.mp3"},
        "lyrics_strength",
        0.5,
    ),
    (
        ComfyUIMusic,
        {"prompt": "calm piano", "seed": 7, "output_path": "m.mp3"},
        "workflow_json",
        '{"1": {"class_type": "Other"}}',
    ),
    (
        ComfyUIMusic,
        {"prompt": "calm piano", "seed": 7, "output_path": "m.mp3"},
        "workflow_path",
        "workflows/other.json",
    ),
    (
        ComfyUIMusic,
        {"prompt": "calm piano", "seed": 7, "output_path": "m.mp3", "workflow_json": "{}"},
        "output_node",
        "12",
    ),
    (FaceRestore, {"input_path": "face.png", "output_path": "r.png"}, "bg_upsampler", True),
]


@pytest.mark.parametrize(
    ("cls", "base", "field", "value"),
    CASES,
    ids=[f"{cls.name}-{field}" for cls, _, field, _ in CASES],
)
def test_the_setting_changes_the_cache_key(cls, base, field, value):
    tool = cls()
    assert tool.cache_key(base) != tool.cache_key({**base, field: value})
