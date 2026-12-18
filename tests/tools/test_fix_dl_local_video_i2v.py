"""Local image_to_video must load an image-to-video checkpoint, or refuse.

``generate_local_video`` looked up ``hf_i2v_id``, a key no variant defines,
so image_to_video loaded the text-to-video checkpoint and its text-to-video
pipeline, then called it with ``image=``: many gigabytes of download for a
call that could only fail. No variant routed through it (CogVideoX, LTX,
HunyuanVideo) names an image-to-video checkpoint, so the call must fail
clearly before any model is loaded; a variant that does name one
(``hf_image_to_video_id`` plus its pipeline class) must load that.

torch and diffusers are stubbed; nothing is imported for real or downloaded.
"""

from __future__ import annotations

import sys
import types

import pytest

from storytold_video.tools.video import _shared


@pytest.fixture
def loads(monkeypatch):
    """Stub torch/diffusers and record every pipeline load."""
    torch_stub = types.ModuleType("torch")
    torch_stub.Generator = lambda device=None: types.SimpleNamespace(
        manual_seed=lambda seed: ("generator", seed)
    )
    diffusers_stub = types.ModuleType("diffusers")
    utils_stub = types.ModuleType("diffusers.utils")
    utils_stub.export_to_video = lambda frames, path, fps=None: open(path, "wb").write(b"mp4")
    diffusers_stub.utils = utils_stub
    monkeypatch.setitem(sys.modules, "torch", torch_stub)
    monkeypatch.setitem(sys.modules, "diffusers", diffusers_stub)
    monkeypatch.setitem(sys.modules, "diffusers.utils", utils_stub)

    calls: list[tuple[str, str]] = []
    seen_args: list[dict] = []

    def fake_pipeline(**kwargs):
        seen_args.append(kwargs)
        return types.SimpleNamespace(frames=[["frame"]])

    def fake_load(pipeline_class, model_id, enable_offload):
        calls.append((pipeline_class, model_id))
        return fake_pipeline

    monkeypatch.setattr(_shared, "load_diffusers_pipeline", fake_load)
    monkeypatch.setattr(_shared, "load_reference_image", lambda inputs, w, h: "IMAGE")
    monkeypatch.setattr(_shared, "probe_output", lambda path: {})
    return types.SimpleNamespace(calls=calls, args=seen_args)


@pytest.mark.parametrize(
    ("variants", "variant"),
    [
        (_shared.COGVIDEO_VARIANTS, "cogvideo-5b"),
        (_shared.LTX_LOCAL_VARIANTS, "ltx2-local"),
        (_shared.HUNYUAN_VARIANTS, "hunyuan-1.5"),
    ],
)
def test_i2v_without_an_image_to_video_checkpoint_fails_before_loading(
    loads, tmp_path, variants, variant
):
    assert variants[variant]["i2v"] is True  # the variant claims it

    result = _shared.generate_local_video(
        tool_name="t",
        variants=variants,
        default_variant=variant,
        inputs={
            "prompt": "x",
            "operation": "image_to_video",
            "model_variant": variant,
            "reference_image_path": "ref.png",
            "output_path": str(tmp_path / "out.mp4"),
        },
    )

    assert result.success is False
    assert "image_to_video" in result.error
    assert "checkpoint" in result.error
    assert loads.calls == []


def test_i2v_loads_the_declared_image_to_video_checkpoint(loads, tmp_path):
    variants = {
        "v": {
            **_shared.COGVIDEO_VARIANTS["cogvideo-5b"],
            "hf_image_to_video_id": "org/some-i2v-checkpoint",
            "image_to_video_pipeline_class": "SomeImageToVideoPipeline",
        }
    }

    result = _shared.generate_local_video(
        tool_name="t",
        variants=variants,
        default_variant="v",
        inputs={
            "prompt": "x",
            "operation": "image_to_video",
            "reference_image_path": "ref.png",
            "output_path": str(tmp_path / "out.mp4"),
        },
    )

    assert result.success is True, result.error
    assert loads.calls == [("SomeImageToVideoPipeline", "org/some-i2v-checkpoint")]
    assert loads.args[0]["image"] == "IMAGE"
    assert result.data["model_id"] == "org/some-i2v-checkpoint"


def test_text_to_video_still_loads_the_base_checkpoint(loads, tmp_path):
    meta = _shared.COGVIDEO_VARIANTS["cogvideo-5b"]

    result = _shared.generate_local_video(
        tool_name="t",
        variants=_shared.COGVIDEO_VARIANTS,
        default_variant="cogvideo-5b",
        inputs={"prompt": "x", "output_path": str(tmp_path / "out.mp4")},
    )

    assert result.success is True, result.error
    assert loads.calls == [(meta["pipeline_class"], meta["hf_id"])]
    assert "image" not in loads.args[0]
