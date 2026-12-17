# Apple Silicon (MPS) Support

storytold-video supports Apple Silicon Macs (M1/M2/M3/M4/M5) via PyTorch's
Metal Performance Shaders (MPS) backend. Local GPU tools — video generation,
upscaling, and face restoration — automatically detect and use MPS when
available.

## Requirements

- macOS 15 (Sequoia) or later for MPS with the project's PyTorch release.
- Apple Silicon Mac (M-series chip)
- Python 3.11+

## Quick Setup

```bash
# Enable local generation
export STORYTOLD_LOCAL_ENABLED=true

make install-gpu
```

If `make` created the default environment, run `source .venv/bin/activate`
before the verification below. For optional upscaling and face restoration,
run `python -m pip install realesrgan gfpgan` in that same environment. The
default macOS arm64 PyTorch wheel includes MPS support.
[Optional extras](../README.md#optional-extras)

## How It Works

The `get_torch_device()` helper in `src/storytold_video/tools/video/_shared.py` detects the best
available device:

1. **CUDA** (NVIDIA GPU) — used when available; fastest for diffusion models
2. **MPS** (Apple Silicon Metal) — used on M-series Macs; good performance
3. **CPU** — fallback, always available but significantly slower

Device selection is automatic. All local GPU tools (`upscale`, `face_restore`,
`ltx_video_local`, `wan_video`, etc.) route through this helper.

## Known Limitations

- **VRAM**: Apple Silicon uses unified memory. Models that require >16 GB VRAM
  may not fit on 16 GB Macs. Check the tool's `resource_profile.vram_mb`.
- The shared Diffusers loader uses `float16` on MPS and `float32` on CPU.
  It converts `float64` parameters and buffers before moving them to MPS.
- The shared loader enables model CPU offload on CUDA. It places the pipeline
  directly on MPS when MPS is selected.
- **Half-precision in Real-ESRGAN**: fp16 can produce NaN artifacts on MPS, so
  upscaling automatically uses fp32 on non-CUDA devices.

## Verifying MPS Is Active

```python
from storytold_video.tools.video._shared import get_torch_device
print(get_torch_device())  # Should print "mps" on Apple Silicon
```

If this prints `"cpu"` on an Apple Silicon Mac, verify:
- macOS version is 15.0+
- PyTorch is installed (`make install-gpu`)
- You're running native ARM Python (not Rosetta x86)
