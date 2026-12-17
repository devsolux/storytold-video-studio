---
name: minimax-h3
description: |
  Prompt MiniMax H3 (Hailuo 3.0) video, run locally with open weights in ComfyUI (`comfyui_video`, `model_family: "minimax_h3_local"`) or reached through an admitted host MCP video_generation server that offers the model. Use for 4-15 second 2K clips, first/last-frame animation, and image/video/audio reference-conditioned video.
---

# MiniMax H3

MiniMax H3 is the Hailuo 3.0 family. The first-party model identifier is
`MiniMax-H3`; hosted services may list the family under their own identifiers.
Use the identifier the admitted server lists, and never substitute one
service's identifier into another.

## Choose a route

| Route | Call | Execution |
|-------|------|-----------|
| ComfyUI open weights | `comfyui_video`, `model_family: "minimax_h3_local"` | Local GPU with the official workflow and model stack |
| Host MCP | the admitted server's `video_generation` / `image_to_video` tool | Remote; follows the user's policy (`no_paid`, `local_only`, `no_external_asset_transfer`, `fully_offline`) and needs the matching approval. Unknown cost is not free |

For local ComfyUI, export the official workflow in API format and pass
`workflow_json` or `workflow_path` plus `output_node`. The tool reports the
required diffusion model, Qwen3-VL text encoder, video VAE, and audio VAE; it
does not silently download large weights. Uncached weights are fetched only
after the user approves the `model_download`.

## Operations and prompting

- Text-to-video: concrete ratio; do not use `adaptive` without visual input.
- Image-to-video: provide a first frame.
- First/last-frame: provide both images and describe the motion between them.
- Reference-to-video: images, videos, and audio can be combined. Audio needs at
  least one visual reference.

Write prompts as subject + action + camera path + environment + lighting +
audio intent. MiniMax responds well to explicit camera direction. Keep the
requested motion achievable within 4–15 seconds and inspect native audio as
carefully as the image track.

## Route differences

The model supports 4–15 second clips up to 2K. A hosted server may expose a
narrower range of durations and resolutions; read what the admitted server
lists before planning shot lengths. Only the open-weight ComfyUI route is
local/offline once all models are installed.
