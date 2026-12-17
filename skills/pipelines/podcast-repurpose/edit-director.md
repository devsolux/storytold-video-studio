# Edit Director - Podcast Repurpose Pipeline

## When To Use

This stage creates the actual timeline logic for short clips and any optional full-episode companion asset. The audio remains the primary content.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/edit_decisions.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]` | Assets, layouts, transcript timing |
| Playbook | Active style playbook | Motion and subtitle rules |

## Native Edit Shape

Write one `edit_decisions.json` per deliverable in its own folder (`projects/<id>/outputs/<deliverable>/`); compose plans each one separately.

- `render_runtime: "native"`, `renderer_family`, `composition_mode` and `metadata.delivery_promise` carried unchanged from the brief; copy the brief's runtime into `metadata.proposal_render_runtime` so the runtime-swap check runs. `metadata.profile` names the platform profile.
- `cuts[]` on V1: source video ranges for video-podcast clips, or the audiogram card (an image asset) held for the clip's length; a chapter or quote card is a cut with `title` {text, size, font} (FilmCraft `graphics.newText`) or a VectorCraft PNG.
- `overlays[]` on V2: speaker labels, motion plates, logo (`asset_id`, `start_seconds`, `end_seconds`, `position`, `opacity`, `animation`).
- Audio: normally the clip's SoundCraft bounce (`audio_mix_owner: soundcraft` at compose). The planner keeps a picture clip's own audio only when the edit has no narration, music, sfx or mix, so never add music beside source speech outside the SoundCraft mix.
- `subtitles` {enabled, source (the clip's SRT/VTT), style `"burn"` for social, `"sidecar"` for the companion if captions ship separately}.

## Process

### 1. Build Clip Timelines Fast

For short-form clips:

- open on the hook,
- start captions immediately,
- make speaker attribution obvious,
- let the ending land cleanly.

### 2. Match The Edit To The Treatment

- source-video clips should emphasize speaker framing and reactions,
- audiogram clips should emphasize captions, speaker identity, and pacing,
- quote-led clips should preserve enough reading time after the line lands.

### 3. Keep Full-Episode Companion Simple

If producing one:

- use chapter cards,
- use limited recurring visual systems,
- do not force constant visual novelty if the assets are not there.

### 4. Use Metadata For Richer Timeline Notes

Recommended metadata keys:

- `clip_timelines`
- `quote_hold_times`
- `speaker_change_markers`
- `chapter_card_windows`

### 5. Quality Gate

- every short clip hooks quickly,
- captions and attribution are present,
- quote-led clips hold long enough to read,
- the long-form companion stays editorially honest and technically feasible.

## Common Pitfalls

- Building generic audiograms that ignore who is speaking.
- Ending quote clips as soon as the audio ends, before the text can be read.
- Turning a long-form companion into a weak imitation of a fully produced video podcast.
