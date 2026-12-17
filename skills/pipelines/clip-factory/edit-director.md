# Edit Director - Clip Factory Pipeline

## When To Use

This stage turns the approved clips into independent mini-edits. Each clip must work alone, but the collection should still feel like a coherent series.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/edit_decisions.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]` | Assets, layouts, transcripts |
| Playbook | Active style playbook | Transition and subtitle consistency |

## Native Edit Shape

Write one `edit_decisions.json` per job (clip × platform) in its own folder, `projects/<id>/outputs/<rank>-<clip_id>-<platform>/`; compose plans each one separately.

- `render_runtime: "native"`, `renderer_family`, `composition_mode` and `metadata.delivery_promise` carried unchanged from the brief; copy the brief's runtime into `metadata.proposal_render_runtime` so the runtime-swap check runs. `metadata.profile` names the platform profile (`youtube_shorts`, `tiktok`, `instagram_reels`, `instagram_feed`, `youtube_landscape`).
- `cuts[]` on V1: `source`, `in_seconds`, `out_seconds` from the source, optional `speed`; a hook or end card is a cut with `title` {text, size, font} (FilmCraft `graphics.newText`). A reframed cut carries a non-static `transform.animation` (e.g. `"face_follow"`) and `metadata.reframe` points at its face-track file.
- `overlays[]` on V2 for brand frame, watermark and lower third PNGs (`asset_id`, `start_seconds`, `end_seconds`, `position`, `opacity`).
- `subtitles` {enabled, source (the clip's SRT/VTT), style `"burn"`}. `audio.music` with `volume`, fades and `ducking` only if the music plan has one; a SoundCraft bounce or narration segments replace the source audio; music and sfx play over it (`audio.source_audio`: `auto` default, `keep`, `mute`).
- Transitions: `cut` by default; `fade` / `dissolve` where the template says so.

## Process

### 1. Build A Shared Edit Template

Lock the batch defaults first:

- subtitle style,
- hook timing,
- lower-third timing,
- watermark behavior,
- audio fade lengths.

Then apply per-clip overrides only where necessary.

### 2. Optimize The First 2-3 Seconds

For every clip:

- start on motion, face, or result,
- show hook text immediately if needed,
- let subtitles begin with the first spoken word,
- avoid intros that delay the point.

### 3. Keep Boundaries Clean

- no cuts mid-word,
- no trailing silence after the point lands,
- no "setup for setup's sake" before the hook,
- no outro cards unless they earn the time.

### 4. Use Metadata For Multi-Variant Detail

Recommended metadata keys:

- `batch_template`
- `clip_variants`
- `hook_windows`
- `cta_windows`

### 5. Quality Gate

- each clip is self-contained,
- the first seconds hook fast,
- overlay stack is readable on mobile,
- the batch retains consistent styling and fades.

## Common Pitfalls

- Building one highlight reel instead of independent clips.
- Letting branding delay the hook.
- Overcrowding the screen with hook text, subtitles, watermark, and lower third simultaneously.
- Applying inconsistent transition timing across the batch.
