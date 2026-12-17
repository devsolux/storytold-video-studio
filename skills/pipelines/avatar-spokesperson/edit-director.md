# Edit Director - Avatar Spokesperson Pipeline

## When To Use

Turn the planned presenter scenes and produced assets into a coherent spokesperson timeline, written as `edit_decisions` that FilmCraft realises at compose. The quality bar is steady delivery, readable support layers, and a clear CTA landing.

## Process

### 1. Carry The Locked Decisions

Write `version: "1.0"`, `render_runtime: "native"`, `renderer_family: "presenter"` and `composition_mode` exactly as the idea stage locked them, plus `metadata.proposal_render_runtime: "native"` (read by the runtime-swap check at compose), `metadata.delivery_promise` (`avatar_presenter`, motion required) and `metadata.profile` for the hero format.

### 2. Cut The Presenter Track First

Assemble the core spokesperson performance before adding support layers. If the presenter cut is weak, extra graphics will not rescue it.

Each presenter scene is a `cuts[]` entry on V1: `{id, source, in_seconds, out_seconds, layer: "primary", transition_in, reason}`. Use the presenter file path as `source`: the delivery-promise gate recognises real motion by its video extension. For a keyed presenter, the background plate is the V1 cut and the keyed presenter goes on V2 as a full-frame overlay; that background must be a moving plate (an EffectCraft loop or footage), because the gate counts only V1 cuts and blocks a still-led edit.

### 3. Add Support Layers Sparingly

Use overlays only where they help:

- short proof points,
- product names,
- pricing or feature cards,
- CTA reinforcement,
- subtitles.

Lower thirds and cards are files on V2: `overlays[]` `{asset_id, start_seconds, end_seconds, position: {x, y, width, height}, opacity, animation}`. A full-frame CTA end card is a `title` cut (FilmCraft `graphics.newText`) or a VectorCraft card cut. Captions: `subtitles: {enabled: true, source: <subtitle_gen SRT>, style: "burn"}` (or `"sidecar"`); FilmCraft styles them, animated word-by-word captions are blocked natively.

### 4. Respect Spoken Rhythm

Keep pauses where they help emphasis. Do not trim so tightly that the avatar feels rushed or robotic. Cut between sentences, never mid-word: an avatar's mouth shape at a cut point is more visible than a real presenter's. Transitions are `cut` or a short `cross_dissolve` at section changes.

### 5. Audio

Narration is `audio.narration.segments[]` `{asset_id, start_seconds, end_seconds}`, aligned to frame 0 of the presenter cut it drives (any offset shows as lip-sync drift). Music, if approved, is `audio.music` `{asset_id, volume, fade_in_seconds, fade_out_seconds, ducking: true}` at a quiet bed level. When SoundCraft owns the mix, compose passes its bounced file instead.

### 6. Plan Deliverables Clearly

Recommended metadata keys:

- `hero_cut_order`
- `cta_frame_range`
- `overlay_timing_map`
- `variant_decisions` (profile per variant, made after the hero is approved)

### 7. Quality Gate

- locked fields (`render_runtime`, `renderer_family`, `composition_mode`, delivery promise) are carried unchanged,
- the presenter remains the anchor,
- overlays are timed cleanly,
- scene transitions are calm and intentional,
- the CTA lands once and clearly.

## Common Pitfalls

- Overcutting to simulate energy.
- Letting captions, side panels, and lower thirds compete for the same area.
- Ending without a clean CTA hold.
- Offsetting narration from the presenter render it was lip-synced to.
