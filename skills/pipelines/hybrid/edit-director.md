# Edit Director - Hybrid Pipeline

## When To Use

This stage creates the layered edit logic for a source-led video with support elements. The order matters: anchor cut first, support layers second.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/edit_decisions.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]` | Source/support assets and timeline intent |
| Playbook | Active style playbook | Typography and motion consistency |

## Native Edit Shape

`edit_decisions` is what `video_compose` `plan` turns into FilmCraft calls:

- `render_runtime: "native"`, `renderer_family`, `composition_mode` and `metadata.delivery_promise` carried unchanged from the brief; also copy the brief's runtime into `metadata.proposal_render_runtime` so the runtime-swap check runs. A changed choice is a logged, approved decision.
- `cuts[]` — the anchor cut on V1 (`layer: "primary"`): `source` (asset id), `in_seconds`, `out_seconds`, optional `speed`, `transform`, `transition_in` / `transition_out` (`cut`, `fade`, `dissolve`; anything else is looked up live at compose and blocked if FilmCraft has no match). A title card is a cut with `title` {text, size, font}.
- `overlays[]` — support layers on V2: `asset_id` (an image or video file — PNG, not SVG), `start_seconds`, `end_seconds`, `position`, `opacity`, `animation`.
- `audio` — `narration.segments[]`, `music` {asset_id, volume, fade_in_seconds, fade_out_seconds, ducking}, `sfx[]`. `subtitles` {enabled, source (the `subtitle_gen` SRT/VTT), style `"burn"` or `"sidecar"`}.
- **Source audio rule:** `audio.source_audio` (`auto` default) keeps a picture clip's own audio under music and sfx, and mutes it when narration segments or a SoundCraft mix replace it; set `keep` or `mute` to override. When source speech must play under narration, deliver it inside a SoundCraft mix (`audio_mix_owner: soundcraft`) and say so in `metadata.audio_notes`.
- One edit per output variant, each with its own media profile in `metadata.profile`.

## Process

### 1. Lock The Anchor Cut First

The viewer should understand the story before support overlays are added. If the anchor cut is weak, support layers will not save it.

### 2. Add Support In Priority Order

Typical order:

1. subtitles,
2. speaker or context labels,
3. diagrams or stat cards,
4. optional inserts,
5. CTA elements.

### 3. Protect Readability

Never stack too many support layers in one moment. If subtitles, labels, charts, and overlays collide, simplify.

### 4. Use Metadata For Layering Logic

Recommended metadata keys:

- `anchor_cut_notes`
- `layer_order`
- `overlay_windows`
- `variant_edit_rules`

### 5. Quality Gate

- the anchor cut works on its own,
- support layers clarify instead of distract,
- mobile readability survives,
- variants remain consistent.

## Common Pitfalls

- Trying to fix a weak cut with extra graphics.
- Letting support layers compete with the source.
- Building each platform variant as a separate editorial philosophy.
