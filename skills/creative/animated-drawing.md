# Animated Drawing — animate a supplied drawing/photo with real mocap

> Command: `/animated-drawing` · **Raster path.** For a vector doodle drawn from scratch that draws
> itself and moves, use AniCraft (`skills/creative/animation-pipeline.md`, "Hand-Drawn Ink Doodle Style").
> Tool: Meta's open-source **AnimatedDrawings** (github.com/facebookresearch/AnimatedDrawings — code MIT,
> repo archived 2025). It is an **external local tool**, not a registered storytold-video tool.

**When to use:** the user *has* a drawing or photo of a **humanoid** character and wants **that image**
to move (dance / walk / jump / wave). Output = a raster **GIF (transparent) or MP4** of the original
drawing *warped* to the motion. It is an asset technique inside the `character-animation` (or
`animation`) pipeline; the finished video still goes through the pipeline's proposal, review and
FilmCraft compose.

**What it does:** auto-rigs the drawing (predicts a 16-joint skeleton), then retargets a BVH mocap
clip onto it via As-Rigid-As-Possible mesh warp of the flat texture. It only *moves an
already-complete drawing* — there is **no draw-on / self-sketching reveal** (that is AniCraft work).

## Approval Gate — before anything is installed

Nothing here runs until the user explicitly approves it at proposal, naming what will happen:
cloning the repository, installing Python 3.8 and its packages, and — for new drawings — pulling the
TorchServe container and its ~670 MB of model files. Record the approval in `src/storytold_video/state/production_state.py`
(a `model_download` approval for the weights). If the user declines, offer AniCraft (vector
re-drawing and bone animation) instead.

## Choose a character source — ASK FIRST (never silently reuse a bundled char)

The tool animates *whatever image you give it*, and it needs a **drawn humanoid** (head, 2 arms,
2 legs, limbs separated, plain light background). Present these options and pick one (default to
*generate* when the user has nothing) — this is also what stops every video looking like the same mascot:

1. **User uploads a drawing** — their own humanoid doodle. Best result; it's their character.
2. **User uploads a photo / any image** — first **doodle-ify it** with an edit: `image_selector`
   with `generation_mode: "edit"` ranks local edit-capable tools (e.g. `qwen_image_21`); if none fits
   it returns a `host_mcp` route — then an admitted server with host MCP capability `image_edit`,
   which sends the user's photo off the machine and needs an `external_asset_transfer` approval.
   Prompt: "turn this into a simple child's crayon doodle of a humanoid, full body, plain white
   background". (The hand-drawn look comes from this step; a raw photo warps badly.)
3. **Generate a fresh character** (recommended default) — `image_selector` ranks the local image
   tools (`local_diffusion`, `qwen_image_21`, `comfyui_image`); otherwise host MCP
   `image_generation` (announce server, model and cost; `paid_mcp` approval when paid): *"a child's
   crayon drawing of a character, full body, front-facing, A-pose with arms and legs separated,
   plain white background, no shadow, no text."* Unique every video.
4. **Grab a stock character** — `pixabay_image` (`image_type: "illustration"`) / `pexels_image`,
   filtered to a *drawn humanoid on a plain background*. Hit-or-miss (most stock is photos) — prefer #3.

Bundled example characters are **demo-only** — do not ship them as the user's character. Options 1-4
all need the **auto-rig service** (mode B below); if it isn't up, say so.

## Two run modes (only after approval)

**A · Bundled character + preset motion — turnkey, no Docker (verified on Windows):**
```bash
git clone --depth 1 https://github.com/facebookresearch/AnimatedDrawings.git && cd AnimatedDrawings
# the repo pins Python 3.8 + old wheels; get 3.8 via uv:
uv python install 3.8 && uv venv --python 3.8 .venv
uv pip install --python .venv -e .
uv pip install --python .venv "setuptools<81"      # repo imports pkg_resources but doesn't declare it
.venv/Scripts/python -c "from animated_drawings import render; render.start('./examples/config/mvc/export_gif_example.yaml')"
```
~10-12 s/clip on CPU, no GPU/Docker/model download. Useful to test motions, never for the deliverable.

**B · Auto-rig a NEW drawing — heavy (Docker + ~670 MB models, ~16 GB RAM):**
```bash
python image_to_animation.py drawing.png out_dir    # detect → segment → rig → retarget → render
```
Needs the repo's TorchServe container (`docker/`), which downloads `drawn_humanoid_detector.mar`
(311 MB) + `drawn_humanoid_pose_estimator.mar` (357 MB). Windows: run the rig stack only via that
container (OpenMMLab is Linux-only in practice).

## Input requirements (auto-rig)
One clearly-drawn **humanoid**, roughly T/A-pose (limbs separated, not overlapping), on a **plain
light background** (segmentation is threshold + floodfill), exactly one figure.

## Config the agent generates (all YAML)
`char_cfg.yaml` (+ `texture.png`, `mask.png`; auto-produced by `image_to_annotations.py`) · a
**motion** config (bvh + frames + groundplane) · a **retarget** config (BVH-joint → rig-joint; reuse
bundled `fair1_ppf` / `cmu1_pfp` unless the skeleton differs) · an **MVC** config
(`controller.MODE: video_render`, `OUTPUT_VIDEO_PATH`, optional `WINDOW_DIMENSIONS` / `CLEAR_COLOR` /
`BACKGROUND_IMAGE` / `CAMERA_POS`).

## Preset motions → retarget config (MUST match the BVH skeleton)
Each bundled BVH is a different skeleton family; using the wrong retarget config **crashes**
(`ValueError: 'RightArm' is not in list`). Pair them:

| Motion | BVH folder | retarget config |
|---|---|---|
| `dab`, `wave_hello`, `jumping`, `zombie` | `bvh/fair1/` | `fair1_ppf` |
| `jumping_jacks` | `bvh/cmu1/` | `cmu1_pfp` |
| `jesse_dance` | `bvh/rokoko/` | `mixamo_fff` |

Any other BVH → match its skeleton (or write a retarget config). **Cap long clips** with
`end_frame_idx` (`wave_hello` is 839 frames) or the render runs for minutes; ground-contact clips
(`dab`, `wave_hello`) render ~8x slower. Vary motions across beats — never loop one clip.

## Character variety — animate the USER's drawing
Bundled characters are **demo-only**. In real use the character is whatever the user **supplies** —
unique per video. For a "just make me a video" request with no drawing, **generate a fresh
character** (option 3) and **auto-rig it** (mode B). **Never reuse a bundled char across videos**,
or every output looks like the same mascot.

## Into the video (FilmCraft)
AnimatedDrawings only outputs the moving character. Background, balloons and music are assembled
in FilmCraft (`render_runtime: "native"`, compose loop in `skills/native/filmcraft-composition.md`):
- **Full-frame clip:** set `CLEAR_COLOR` (or `BACKGROUND_IMAGE`) to the final background in the MVC
  config, render MP4, and place it on V1.
- **Character over a separate background:** render with `view.CLEAR_COLOR: [0,0,0,0]` (transparent
  GIF), bring it into EffectCraft as footage and render a movie that keeps alpha, then place it on V2
  over the background on V1 — confirm at preflight that EffectCraft imports the GIF; otherwise render
  on a flat key colour and key it in EffectCraft (Keylight). Check the alpha with an independent
  reader before placing (ffprobe may report `yuv420p` for VP9 WebM even when alpha is intact).
- **Text and speech balloons:** VectorCraft balloon cards exported to PNG on V2, or FilmCraft
  `graphics.newText` titles.
- Register every output file with its SHA-256 in `src/storytold_video/state/production_state.py`.

## Output & honest limits
GIF (transparent) / MP4 (H.264, `avc1`), resolution from `WINDOW_DIMENSIONS` (examples 500x500).
**Raster only** (warps the drawing's pixels — zoom shows stretched texture), **humanoid-only**,
**no draw-on reveal**, **crude background**. A delightful "your doodle comes to life" novelty behind
an approval-gated external install. Not a general vector engine — for white-ink vector doodles that
draw themselves, use AniCraft.

Sample renders from the session eval: `.tmp/animated-drawings/out/` (`char3_dab.gif`, `char1_zombie.mp4`).
