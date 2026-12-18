"""Shared helpers for the local video generation tools (Wan, HunyuanVideo, LTX local, CogVideoX)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from storytold_video.tools.base_tool import ToolResult, ToolStatus

# Wan variants.  ``spatial_alignment`` is the VAE spatial compression times the
# transformer patch size — the TI2V line's 16x VAE plus 2x patching means 720p
# is 1280x704, while the 8x-VAE lines take a true 1280x720.
# Wan variants.  ``operations`` is the authoritative capability list — the engine
# refuses anything absent from it rather than loading a checkpoint that cannot
# do the job.  ``params_b`` is the transformer size used to auto-pick precision.
WAN_VARIANTS = {
    "wan2.2-ti2v-5b": {
        "name": "Wan 2.2 TI2V (5B)",
        "hf_id": "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
        "pipeline_class": "WanPipeline",
        "params_b": 5.0,
        "vram_mb": 12000,
        "quality": "high",
        "speed": "medium",
        "operations": [
            "text_to_video",
            "image_to_video",
            "video_to_video",
            "first_last_frame",
            "text_to_image",
        ],
        "t2v": True,
        "i2v": True,
        "license": "Apache-2.0",
        # The TI2V line's 720p geometry is 1280x704, not 1280x720: its VAE
        # compresses 16x spatially and the transformer patches 2x on top, so
        # both dimensions must be multiples of 32 — and 720 is not.
        "default_width": 1280,
        "default_height": 704,
        "default_num_frames": 121,
        "default_steps": 50,
        "default_guidance": 5.0,
        "spatial_alignment": 32,
        "temporal_scale": 4,
        "fps": 24,
    },
    "wan2.2-t2v-a14b": {
        "name": "Wan 2.2 T2V MoE (A14B)",
        "hf_id": "Wan-AI/Wan2.2-T2V-A14B-Diffusers",
        "pipeline_class": "WanPipeline",
        "params_b": 28.0,  # two 14B experts, both resident
        "vram_mb": 40000,
        "quality": "highest",
        "speed": "slow",
        "operations": ["text_to_video", "text_to_image"],
        "t2v": True,
        "i2v": False,
        "license": "Apache-2.0",
        "default_width": 1280,
        "default_height": 720,
        "default_num_frames": 81,
        "default_steps": 40,
        "default_guidance": 4.0,
        "spatial_alignment": 16,
        "temporal_scale": 4,
        "fps": 16,
    },
    "wan2.2-i2v-a14b": {
        "name": "Wan 2.2 I2V MoE (A14B)",
        "hf_id": "Wan-AI/Wan2.2-I2V-A14B-Diffusers",
        "pipeline_class": "WanImageToVideoPipeline",
        "params_b": 28.0,
        "vram_mb": 40000,
        "quality": "highest",
        "speed": "slow",
        "operations": ["image_to_video", "first_last_frame"],
        "t2v": False,
        "i2v": True,
        "license": "Apache-2.0",
        "default_width": 1280,
        "default_height": 720,
        "default_num_frames": 81,
        "default_steps": 40,
        "default_guidance": 3.5,
        "spatial_alignment": 16,
        "temporal_scale": 4,
        "fps": 16,
    },
    "wan2.1-1.3b": {
        "name": "Wan 2.1 T2V (1.3B)",
        "hf_id": "Wan-AI/Wan2.1-T2V-1.3B-Diffusers",
        "pipeline_class": "WanPipeline",
        "params_b": 1.3,
        "vram_mb": 8000,
        "quality": "medium",
        "speed": "fast",
        # Wan 2.1 never shipped a 1.3B image-to-video checkpoint; the only I2V
        # weights in that generation are 14B.  Claiming i2v here silently pulled
        # a 14B model onto an 8GB budget.
        "operations": ["text_to_video", "video_to_video", "text_to_image"],
        "t2v": True,
        "i2v": False,
        "license": "Apache-2.0",
        "default_width": 832,
        "default_height": 480,
        "default_num_frames": 81,
        "default_steps": 50,
        "default_guidance": 5.0,
        "spatial_alignment": 16,
        "temporal_scale": 4,
        "fps": 16,
    },
    "wan2.1-14b": {
        "name": "Wan 2.1 (14B)",
        "hf_id": "Wan-AI/Wan2.1-T2V-14B-Diffusers",
        "hf_image_to_video_id": "Wan-AI/Wan2.1-I2V-14B-480P-Diffusers",
        "hf_first_last_frame_id": "Wan-AI/Wan2.1-FLF2V-14B-720P-diffusers",
        "pipeline_class": "WanPipeline",
        "params_b": 14.0,
        "vram_mb": 24000,
        "quality": "highest",
        "speed": "slow",
        "operations": [
            "text_to_video",
            "image_to_video",
            "video_to_video",
            "first_last_frame",
            "text_to_image",
        ],
        "t2v": True,
        "i2v": True,
        "license": "Apache-2.0",
        "default_width": 1280,
        "default_height": 720,
        "default_num_frames": 81,
        "default_steps": 50,
        "default_guidance": 5.0,
        "spatial_alignment": 16,
        "temporal_scale": 4,
        "fps": 16,
    },
}

HUNYUAN_VARIANTS = {
    "hunyuan-1.5": {
        "name": "HunyuanVideo 1.5",
        "hf_id": "tencent/HunyuanVideo-1.5",
        "pipeline_class": "HunyuanVideoPipeline",
        "vram_mb": 14000,
        "quality": "high",
        "speed": "medium",
        "t2v": True,
        "i2v": True,
        "license": "Apache-2.0",
        "default_width": 848,
        "default_height": 480,
        "default_num_frames": 121,
        "fps": 24,
    },
}

LTX_LOCAL_VARIANTS = {
    "ltx2-local": {
        "name": "LTX-2 (Local)",
        "hf_id": "Lightricks/LTX-2",
        "pipeline_class": "LTXPipeline",
        "vram_mb": 12000,
        "quality": "high",
        "speed": "medium",
        "t2v": True,
        "i2v": True,
        "license": "LTX-2-Community",
        "default_width": 768,
        "default_height": 512,
        "default_num_frames": 121,
        "fps": 30,
    },
}

COGVIDEO_VARIANTS = {
    "cogvideo-5b": {
        "name": "CogVideoX 1.5 (5B)",
        "hf_id": "THUDM/CogVideoX-5b",
        "pipeline_class": "CogVideoXPipeline",
        "vram_mb": 12000,
        "quality": "medium",
        "speed": "medium",
        "t2v": True,
        "i2v": True,
        "license": "Apache-2.0",
        "default_width": 720,
        "default_height": 480,
        "default_num_frames": 49,
        "fps": 8,
    },
    "cogvideo-2b": {
        "name": "CogVideoX (2B)",
        "hf_id": "THUDM/CogVideoX-2b",
        "pipeline_class": "CogVideoXPipeline",
        "vram_mb": 6000,
        "quality": "medium",
        "speed": "fast",
        "t2v": True,
        "i2v": False,
        "license": "Apache-2.0",
        "default_width": 720,
        "default_height": 480,
        "default_num_frames": 49,
        "fps": 8,
    },
}

LTX2_FRAME_COUNTS = {
    "1s": 25,
    "2s": 49,
    "3s": 73,
    "4s": 97,
    "5s": 121,
    "6.7s": 161,
    "8s": 193,
}


def get_torch_device() -> str:
    """Return best available torch device: cuda > mps (Apple Silicon Metal) > cpu.

    Priority order:
      1. cuda  — NVIDIA GPU (fastest for most diffusion models)
      2. mps   — Apple Silicon Metal (M1/M2/M3/M4/M5, macOS >= 15 with PyTorch 2.15)
      3. cpu   — fallback, always available but slow

    MPS detection is guarded for torch builds that lack ``torch.backends.mps``
    (e.g. older pip wheels or Linux builds).  We check both build-time support
    (``is_built()``) and runtime availability (``is_available()``).
    """
    try:
        import torch as _torch  # noqa: PLC0415
    except ImportError:
        return "cpu"
    if _torch.cuda.is_available():
        return "cuda"
    # Guard: torch.backends.mps may not exist on older/non-macOS builds
    try:
        mps_backend = getattr(_torch, "backends", None)
        mps_backend = getattr(mps_backend, "mps", None) if mps_backend else None
        if mps_backend is not None:
            # Check build-time support first, then runtime availability
            is_built = getattr(mps_backend, "is_built", lambda: True)()
            is_available = getattr(mps_backend, "is_available", lambda: False)()
            if is_built and is_available:
                return "mps"
    except Exception:
        pass
    return "cpu"


def local_generation_enabled() -> bool:
    return os.environ.get("STORYTOLD_LOCAL_ENABLED", "").lower() in {"true", "1", "yes"}


def local_generation_status() -> ToolStatus:
    if not local_generation_enabled():
        return ToolStatus.UNAVAILABLE
    try:
        import diffusers  # noqa: F401
        import torch  # noqa: F401
    except ImportError:
        return ToolStatus.UNAVAILABLE
    return ToolStatus.AVAILABLE


def local_install_instructions() -> str:
    return (
        "Enable local video generation and install the GPU extra (matched PyTorch set,\n"
        "Diffusers, Transformers, Accelerate):\n"
        "  export STORYTOLD_LOCAL_ENABLED=true\n"
        '  make install-gpu   # or: pip install -e ".[gpu]"\n'
        "\n"
        "GPU support — pick what matches your hardware:\n"
        "  NVIDIA CUDA    — Linux PyPI wheels use CUDA 13.2 (driver 580+); Windows or CUDA 13.4:\n"
        "                   add --extra-index-url https://download.pytorch.org/whl/cu132 (or cu134)\n"
        "  Apple Silicon (MPS, macOS >= 15) — works out of the box; no extra build\n"
        "  CPU fallback   — slow but functional; --extra-index-url https://download.pytorch.org/whl/cpu\n"
        "\n"
        "VRAM profile: see the selected tool's resource_profile for minimum VRAM."
    )


def estimate_local_runtime(speed: str) -> float:
    return {"fast": 120.0, "medium": 240.0, "slow": 600.0}.get(speed, 240.0)


def _place_diffusers_pipeline(pipeline, device: str, torch_mod):
    """MPS rejects float64, so cast those tensors to float32 first."""
    if device == "mps":
        float64 = torch_mod.float64
        float32 = torch_mod.float32
        for component in pipeline.components.values():
            if not isinstance(component, torch_mod.nn.Module):
                continue
            for module in component.modules():
                for _name, param in list(module.named_parameters(recurse=False)):
                    if param.dtype == float64:
                        param.data = param.data.to(dtype=float32)
                for name, buf in list(module.named_buffers(recurse=False)):
                    if buf.dtype != float64:
                        continue
                    nonpersistent = module._non_persistent_buffers_set
                    module.register_buffer(
                        name,
                        buf.to(dtype=float32),
                        persistent=name not in nonpersistent,
                    )
    return pipeline.to(device)


def load_diffusers_pipeline(pipeline_class: str, model_id: str, enable_offload: bool):
    import diffusers
    import torch

    pipeline_map = {
        "WanPipeline": "WanPipeline",
        "HunyuanVideoPipeline": "HunyuanVideoPipeline",
        "LTXPipeline": "LTXPipeline",
        "CogVideoXPipeline": "CogVideoXPipeline",
    }
    pipeline_name = pipeline_map.get(pipeline_class, pipeline_class)
    pipeline_class_obj = getattr(diffusers, pipeline_name)

    device = get_torch_device()
    # bfloat16 is only reliable on CUDA; MPS uses float16 for inference,
    # CPU must use float32 (float16 is emulated and unreliable on CPU)
    if device == "cuda" and torch.cuda.is_bf16_supported():
        dtype = torch.bfloat16
    elif device == "cpu":
        dtype = torch.float32
    else:
        dtype = torch.float16

    pipeline = pipeline_class_obj.from_pretrained(model_id, dtype=dtype)

    if enable_offload:
        if device == "cuda":
            pipeline.enable_model_cpu_offload()
        else:
            # enable_model_cpu_offload() is CUDA-only; fall back to direct device placement
            pipeline = _place_diffusers_pipeline(pipeline, device, torch)
    else:
        pipeline = _place_diffusers_pipeline(pipeline, device, torch)

    if hasattr(pipeline, "enable_attention_slicing"):
        pipeline.enable_attention_slicing()

    if hasattr(pipeline, "vae") and pipeline.vae is not None:
        if hasattr(pipeline.vae, "enable_tiling"):
            pipeline.vae.enable_tiling()
        if hasattr(pipeline.vae, "enable_slicing"):
            pipeline.vae.enable_slicing()
    return pipeline


def load_reference_image(inputs: dict[str, Any], width: int, height: int):
    from io import BytesIO

    import requests
    from PIL import Image

    ref_path = inputs.get("reference_image_path")
    ref_url = inputs.get("reference_image_url")

    if ref_path:
        image = Image.open(ref_path).convert("RGB")
    elif ref_url:
        response = requests.get(ref_url, timeout=60)
        response.raise_for_status()
        image = Image.open(BytesIO(response.content)).convert("RGB")
    else:
        return ToolResult(
            success=False,
            error="image_to_video requires reference_image_url or reference_image_path",
        )

    return image.resize((width, height), Image.LANCZOS)


def generate_local_video(
    *,
    tool_name: str,
    variants: dict[str, dict[str, Any]],
    default_variant: str,
    inputs: dict[str, Any],
) -> ToolResult:
    variant = inputs.get("model_variant", default_variant)
    if variant not in variants:
        return ToolResult(
            success=False,
            error=f"Unknown model_variant: {variant}. Available: {', '.join(sorted(variants))}",
        )

    meta = variants[variant]
    prompt = inputs["prompt"]
    operation = inputs.get("operation", "text_to_video")
    seed = inputs.get("seed")
    enable_offload = inputs.get("enable_model_offload", True)

    if operation == "image_to_video" and not meta.get("i2v"):
        return ToolResult(
            success=False,
            error=f"{meta['name']} does not support image_to_video.",
        )

    model_id = meta["hf_id"]
    pipeline_class = meta["pipeline_class"]
    if operation == "image_to_video":
        # The text-to-video checkpoint and pipeline cannot take an image, so
        # image_to_video needs its own (``hf_image_to_video_id``, the key
        # model_downloads resolves, plus the pipeline class that loads it).
        # Refuse before importing or downloading anything without them.
        model_id = meta.get("hf_image_to_video_id") or meta.get("hf_i2v_id")
        pipeline_class = meta.get("image_to_video_pipeline_class")
        if not model_id or not pipeline_class:
            return ToolResult(
                success=False,
                error=(
                    f"{meta['name']} has no image-to-video checkpoint configured, so "
                    "image_to_video cannot run locally with it. Use text_to_video, or "
                    "another tool for image_to_video."
                ),
            )

    import torch
    from diffusers.utils import export_to_video

    width = inputs.get("width", meta["default_width"])
    height = inputs.get("height", meta["default_height"])
    num_frames = inputs.get("num_frames", meta["default_num_frames"])
    fps = meta["fps"]
    pipeline = load_diffusers_pipeline(pipeline_class, model_id, enable_offload)

    generation_args: dict[str, Any] = {
        "prompt": prompt,
        "num_frames": num_frames,
        "width": width,
        "height": height,
        "num_inference_steps": inputs.get("num_inference_steps", 30),
    }
    if seed is not None:
        generation_args["generator"] = torch.Generator(device="cpu").manual_seed(seed)
    if operation == "image_to_video":
        image = load_reference_image(inputs, width, height)
        if isinstance(image, ToolResult):
            return image
        generation_args["image"] = image
    if meta["pipeline_class"] == "CogVideoXPipeline":
        generation_args["negative_prompt"] = (
            "worst quality, low quality, blurry, distorted, watermark"
        )

    output = pipeline(**generation_args)
    frames = output.frames[0] if hasattr(output, "frames") else output.images

    output_path = Path(inputs.get("output_path", f"{tool_name}_{variant}.mp4"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    export_to_video(frames, str(output_path), fps=fps)

    return ToolResult(
        success=True,
        data={
            "provider": tool_name,
            "model_variant": variant,
            "provider_name": meta["name"],
            "mode": "local",
            "prompt": prompt,
            "model_id": model_id,
            "width": width,
            "height": height,
            "num_frames": num_frames,
            "fps": fps,
            "duration_seconds": round(num_frames / fps, 2),
            "operation": operation,
            "output": str(output_path),
            "format": "mp4",
            "license": meta["license"],
            **probe_output(output_path),
        },
        artifacts=[str(output_path)],
        seed=seed,
        model=model_id,
    )


def probe_output(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {"file_size_bytes": path.stat().st_size}
    if not shutil.which("ffprobe"):
        return info

    import json

    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0:
            probe = json.loads(proc.stdout)
            fmt = probe.get("format", {})
            info["duration_seconds"] = float(fmt.get("duration", 0))
            info["file_size_mb"] = round(path.stat().st_size / (1024 * 1024), 2)
            for stream in probe.get("streams", []):
                if stream.get("codec_type") == "video":
                    info["video_width"] = int(stream.get("width", 0))
                    info["video_height"] = int(stream.get("height", 0))
                    info["video_codec"] = stream.get("codec_name", "")
                    fps = _parse_frame_rate(stream.get("avg_frame_rate")) or _parse_frame_rate(
                        stream.get("r_frame_rate")
                    )
                    if fps:
                        info["video_fps"] = fps
                    if str(stream.get("nb_frames", "")).isdigit():
                        info["video_num_frames"] = int(stream["nb_frames"])
                    break
    except Exception:
        pass
    return info


def _parse_frame_rate(value: Any) -> float | None:
    """Parse an ffprobe rate such as ``24/1`` or ``24000/1001``."""
    try:
        num, _, den = str(value).partition("/")
        rate = float(num) / float(den or 1)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return round(rate, 3) if rate > 0 else None
