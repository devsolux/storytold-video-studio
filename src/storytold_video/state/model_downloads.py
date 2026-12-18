"""Local model downloads happen only in an authorized Execute step.

Local inference tools may fetch weights on first use (Hugging Face Hub, GitHub
release files, rembg's ONNX models). Startup, discovery, preflight, planning and
tests never download: tool imports, ``get_status`` and ``get_info`` load nothing.
This module adds the missing Execute gate. Before such a tool runs, it works out
which weights the call would load and checks the existing caches on disk (no
network). Anything not cached needs the user's explicit approval for that tool,
recorded as a ``model_download`` approval in the project's production state, or
for an ad-hoc call outside a project, ``allow_model_download: true`` passed by the
host after the user said yes.

No new environment variable or download configuration is introduced: the cache
locations are the ones each library already uses (``HF_HUB_CACHE``/``HF_HOME``,
``U2NET_HOME``, the realesrgan/gfpgan/facexlib package ``weights`` folders), and
the existing ``STORYTOLD_LOCAL_ENABLED``/``STORYTOLD_LOCAL_MODEL`` keep their
meaning. Native app downloads (FilmCraft ``tts.downloadVoices``,
``transcript.downloadModel``) are separate and need their own approval; see
``lib.native.filmcraft.AUTHORIZATION_REQUIRED_COMMANDS``.
"""

from __future__ import annotations

import importlib.util
import json
import os
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

Need = dict[str, Any]  # {"kind": "hf"|"file", "id": str, "cached": bool, "where": str}


def hf_cache_dir() -> Path:
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"])
    if os.environ.get("HF_HOME"):
        return Path(os.environ["HF_HOME"]) / "hub"
    base = (
        Path(os.environ["XDG_CACHE_HOME"])
        if os.environ.get("XDG_CACHE_HOME")
        else Path.home() / ".cache"
    )
    return base / "huggingface" / "hub"


# Files that hold model weights in a Hugging Face snapshot (CTranslate2's model.bin included).
WEIGHT_SUFFIXES = frozenset(
    {".safetensors", ".bin", ".pt", ".pth", ".ckpt", ".onnx", ".gguf", ".msgpack", ".h5"}
)


def _snapshot_has_weights(snapshot: Path) -> bool:
    """True when the snapshot holds weights and every one of them is on disk.

    The hub links each snapshot file to a blob only once that blob is complete,
    so an interrupted first run leaves config files (and perhaps a dangling
    link) but no readable weights: that is not cached. A sharded checkpoint's
    index must have every shard it lists.
    """
    try:
        files = [p for p in snapshot.rglob("*") if p.is_symlink() or p.is_file()]
        weights = [p for p in files if p.suffix in WEIGHT_SUFFIXES]
        if not weights or not all(p.is_file() for p in weights):
            return False
        for index in (p for p in files if p.name.endswith(".index.json")):
            shards = set(
                json.loads(index.read_text(encoding="utf-8")).get("weight_map", {}).values()
            )
            if not all((index.parent / shard).is_file() for shard in shards):
                return False
    except (OSError, ValueError, AttributeError):
        return False
    return True


def hf_need(repo_id: str) -> Need:
    if Path(repo_id).expanduser().is_dir():  # a local model folder never downloads
        return {"kind": "local_dir", "id": repo_id, "cached": True, "where": repo_id}
    folder = hf_cache_dir() / ("models--" + repo_id.replace("/", "--"))
    snapshots = folder / "snapshots"
    cached = snapshots.is_dir() and any(
        _snapshot_has_weights(s) for s in snapshots.iterdir() if s.is_dir()
    )
    return {"kind": "hf", "id": repo_id, "cached": cached, "where": str(folder)}


def _package_weights(package: str) -> list[Path]:
    spec = importlib.util.find_spec(package) if importlib.util.find_spec is not None else None
    if not spec or not spec.origin:
        return []
    root = Path(spec.origin).parent
    return [root / "weights", root.parent / "gfpgan" / "weights", root.parent / "weights"]


def file_need(filename: str, packages: Iterable[str]) -> Need:
    dirs = [d for p in packages for d in _package_weights(p)]
    hit = next((d / filename for d in dirs if (d / filename).is_file()), None)
    return {
        "kind": "file",
        "id": filename,
        "cached": hit is not None,
        "where": str(hit or (dirs[0] if dirs else f"<{'/'.join(packages)} weights folder>")),
    }


def u2net_need(model: str) -> Need:
    home = Path(os.environ.get("U2NET_HOME") or Path.home() / ".u2net")
    path = home / f"{model}.onnx"
    return {"kind": "file", "id": f"rembg {model}", "cached": path.is_file(), "where": str(path)}


WHISPER = {
    "large-v3": "Systran/faster-whisper-large-v3",
    "large-v2": "Systran/faster-whisper-large-v2",
    "distil-large-v3": "Systran/faster-distil-whisper-large-v3",
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
}
VIDEO_UNDERSTAND = {
    "clip": "openai/clip-vit-base-patch32",
    "blip2": "Salesforce/blip2-opt-2.7b",
    "llava": "llava-hf/llava-1.5-7b-hf",
}
CLIP = "openai/clip-vit-base-patch32"


def _video_variant(variants_name: str, default: str) -> Callable[[dict[str, Any]], list[Need]]:
    def resolve(inputs: dict[str, Any]) -> list[Need]:
        from storytold_video.tools.video import _shared

        variants = getattr(_shared, variants_name)
        meta = variants.get(inputs.get("model_variant") or default) or variants[default]
        op = inputs.get("operation") or "text_to_video"
        i2v_repo = meta.get("hf_image_to_video_id") or meta.get("hf_i2v_id")
        if op == "image_to_video" and not i2v_repo and variants_name != "WAN_VARIANTS":
            # generate_local_video refuses image_to_video without its own checkpoint
            # before loading anything, so the call downloads nothing. (Wan's engine
            # runs image_to_video on hf_id, e.g. the TI2V checkpoints.)
            return []
        repo = meta.get(f"hf_{op}_id") or (i2v_repo if op == "image_to_video" else None)
        return [hf_need(repo or meta["hf_id"])]

    return resolve


def _transcriber(inputs: dict[str, Any]) -> list[Need]:
    size = inputs.get("model_size", "base")
    needs = [
        hf_need(
            size
            if "/" in size or Path(size).expanduser().is_dir()
            else WHISPER.get(size, f"Systran/faster-whisper-{size}")
        )
    ]
    if inputs.get("diarize"):
        needs.append(hf_need("pyannote/speaker-diarization-3.1"))
        needs.append(
            {
                "kind": "unknown",
                "id": "whisperx alignment model for the detected language",
                "cached": False,
                "where": "decided by whisperx at run time",
            }
        )
    return needs


def _local_diffusion(inputs: dict[str, Any]) -> list[Need]:
    from storytold_video.tools.graphics.local_diffusion import DEFAULT_MODEL

    return [hf_need(inputs.get("model") or DEFAULT_MODEL)]


def _upscale(inputs: dict[str, Any]) -> list[Need]:
    name = inputs.get("model") or inputs.get("model_name") or "RealESRGAN_x4plus"
    needs = [file_need(f"{name}.pth", ["realesrgan"])]
    if inputs.get("face_enhance"):
        needs.append(file_need("GFPGANv1.3.pth", ["gfpgan"]))
    return needs


def _face_restore(inputs: dict[str, Any]) -> list[Need]:
    needs = [
        file_need("GFPGANv1.3.pth", ["gfpgan"]),
        file_need("detection_Resnet50_Final.pth", ["facexlib"]),
        file_need("parsing_parsenet.pth", ["facexlib"]),
    ]
    if inputs.get("background_enhance") or inputs.get("bg_upsampler"):
        needs.append(file_need("RealESRGAN_x2plus.pth", ["realesrgan"]))
    return needs


def _repo_file(root: Path | None, rel: str, label: str) -> Need:
    path = (root / rel) if root else None
    return {
        "kind": "file",
        "id": f"{label} {Path(rel).name}",
        "cached": bool(path and path.is_file()),
        "where": str(path) if path else f"<{label} folder>/{rel}",
    }


def _talking_head(inputs: dict[str, Any]) -> list[Need]:
    """SadTalker runs from its own checkout; its face preprocessing (facexlib) fetches these
    weights into ``gfpgan/weights`` on first use when they are missing."""
    if inputs.get("model", "sadtalker") != "sadtalker":
        return []
    root = Path(os.environ["SADTALKER_PATH"]) if os.environ.get("SADTALKER_PATH") else None
    needs = [
        _repo_file(root, "gfpgan/weights/detection_Resnet50_Final.pth", "SadTalker"),
        _repo_file(root, "gfpgan/weights/alignment_WFLW_4HG.pth", "SadTalker"),
    ]
    ckpt = root / "checkpoints" if root else None
    needs.append(
        {
            "kind": "file",
            "id": "SadTalker checkpoints",
            "where": str(ckpt or "<SadTalker>/checkpoints"),
            "cached": bool(ckpt and ckpt.is_dir() and any(ckpt.iterdir())),
        }
    )
    return needs


def _lip_sync(inputs: dict[str, Any]) -> list[Need]:
    """Wav2Lip's face detector downloads ``s3fd.pth`` when it is not in its folder."""
    root = Path(os.environ["WAV2LIP_PATH"]) if os.environ.get("WAV2LIP_PATH") else None
    return [_repo_file(root, "face_detection/detection/sfd/s3fd.pth", "Wav2Lip")]


RESOLVERS: dict[str, Callable[[dict[str, Any]], list[Need]]] = {
    "talking_head": _talking_head,
    "lip_sync": _lip_sync,
    "local_diffusion": _local_diffusion,
    "transcriber": _transcriber,
    "video_understand": lambda i: [
        hf_need(VIDEO_UNDERSTAND.get(i.get("model", "clip"), VIDEO_UNDERSTAND["clip"]))
    ],
    "clip_search": lambda i: [hf_need(CLIP)],
    "corpus_builder": lambda i: [hf_need(CLIP)],
    "upscale": _upscale,
    "face_restore": _face_restore,
    "bg_remove": lambda i: [u2net_need(i.get("model", "u2net"))],
    "wan_video": _video_variant("WAN_VARIANTS", "wan2.2-ti2v-5b"),
    "hunyuan_video": _video_variant("HUNYUAN_VARIANTS", "hunyuan-1.5"),
    "ltx_video_local": _video_variant("LTX_LOCAL_VARIANTS", "ltx2-local"),
    "cogvideo_video": _video_variant("COGVIDEO_VARIANTS", "cogvideo-5b"),
}


def required_downloads(tool_name: str, inputs: dict[str, Any]) -> list[Need]:
    """Weights this call would fetch because they are not cached. Never touches the network."""
    resolver = RESOLVERS.get(tool_name)
    if resolver is None or not isinstance(inputs, dict):
        return []
    try:
        needs = resolver(inputs)
    except Exception as exc:  # noqa: BLE001 - unknown means it may download
        needs = [
            {
                "kind": "unknown",
                "id": f"{tool_name} weights",
                "cached": False,
                "where": f"unresolved: {exc}",
            }
        ]
    return [n for n in needs if not n["cached"]]


def _project(inputs: dict[str, Any]) -> Path | None:
    """The project a call belongs to: explicit ``project_dir`` first, else a path under projects/."""
    if inputs.get("project_dir"):
        return Path(inputs["project_dir"])
    from storytold_video.events import infer_project_dir

    return infer_project_dir(inputs)


def authorized(tool_name: str, inputs: dict[str, Any]) -> tuple[bool, str]:
    """An approved ``model_download`` approval in the project state, or an explicit host flag outside projects."""
    project_dir = _project(inputs)
    approval_id = inputs.get("model_download_approval_id")
    if approval_id:
        if project_dir is None:
            return False, "approval id given but the call names no project"
        from storytold_video.state.production_state import ProductionState

        return ProductionState(project_dir).approval_covers(
            approval_id, "model_download", tool_name
        )
    if inputs.get("allow_model_download") is True:
        if project_dir is not None:
            return (
                False,
                "inside a project, record the user's approval (model_download_approval_id)",
            )
        return True, "explicit host flag for an ad-hoc call"
    return False, "no model_download approval"


def gate(tool_name: str, inputs: dict[str, Any], tool: Any = None) -> dict[str, Any] | None:
    """None when the call may run; otherwise the structured authorization request.

    A tool whose dependencies are missing cannot download anything; it is let through so
    it reports its own install instructions.
    """
    if tool_name not in RESOLVERS:
        return None
    if tool is not None:
        try:
            from storytold_video.tools.base_tool import ToolStatus

            if tool.get_status() == ToolStatus.UNAVAILABLE:
                return None
        except Exception:  # noqa: BLE001 - unknown status keeps the gate closed
            pass
    missing = required_downloads(tool_name, inputs)
    if not missing:
        return None
    ok, why = authorized(tool_name, inputs)
    if ok:
        return None
    return {
        "code": "model_download_authorization_required",
        "tool": tool_name,
        "downloads": missing,
        "reason": why,
        "message": (
            f"{tool_name} would download {', '.join(n['id'] for n in missing)}, which is not cached. "
            "Ask the user; if they approve, record a model_download approval for this tool and pass "
            "its id as model_download_approval_id. Nothing was downloaded."
        ),
    }


def download_notes(tools: dict[str, Any]) -> list[dict[str, Any]]:
    """For discovery: which registered local tools may download weights on first use (static, no cache scan)."""
    return [
        {
            "tool": name,
            "note": "may download model weights on first Execute; needs the user's approval when not cached",
        }
        for name in sorted(RESOLVERS)
        if name in tools
    ]
