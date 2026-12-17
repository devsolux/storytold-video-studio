# Edit Director - Animation Pipeline

## When To Use

This stage turns the scene plan into an animatic-grade edit plan: the `edit_decisions` that `video_compose` `plan` turns into exact FilmCraft calls. Timing is the product.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/edit_decisions.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]`, `proposal_packet` | Files, timing plan, beats, locked choices |
| Playbook | Active style playbook | Motion and typography rules |
| Skill | `skills/native/filmcraft-composition.md` | What the planner and FilmCraft do with each field |

## Process

### 1. Carry the Locked Choices Unchanged

Copy from `proposal_packet.production_plan`: `render_runtime: "native"`, `renderer_family` (normally `animation-first`), `composition_mode`, and `metadata.delivery_promise` (plus `metadata.profile` when the platform needs one). Changing any of them needs a new logged decision; `native` is the only `render_runtime` value the schema accepts.

### 2. Protect Hold Time

After key reveals, plan enough time for the viewer to process the frame. Do not stack every scene edge to edge with motion. In-scene holds and reveals live inside the EffectCraft/AniCraft plates: give each plate cut its full length (`out_seconds - in_seconds` covers the reveal and its hold) — trimming a plate cuts its hold.

### 3. Stagger Secondary Elements

Primary element first, supporting elements second. Inside a scene the stagger is keyed in the motion plate; across layers, stagger `overlays[]` start times (a label plate on V2 arriving after the main plate on V1). The edit decisions should reinforce hierarchy.

### 4. Keep Motion Meaningful

Motion should signal:

- emphasis,
- transition,
- transformation,
- contrast.

### 5. Write the Native Edit

- `cuts[]` on V1, in order: `source` (asset id), `in_seconds` / `out_seconds`, `speed`, `reason`. Stills from `image_animation` get `transform.animation` (`zoom-in`, `pan-left`, `ken-burns`, … from the scene plan) — FilmCraft applies it as motion keyframes.
- Transitions: `transition_in` / `transition_out` of `cut`, `fade` or `dissolve` (`transition_duration` in seconds). Any other name is looked up live with `effects.list` and blocks the plan if FilmCraft has no match — keep the transition family small anyway.
- Titles: a cut with `title` {text, size, font} (source `"title"`) becomes a FilmCraft `graphics.newText` card — the templated route. Bespoke title motion is an EffectCraft plate placed as a cut or overlay.
- `overlays[]` on V2: EffectCraft atmosphere and label plates, VectorCraft cards — `asset_id`, `start_seconds`, `end_seconds`, `position`, `opacity`, `animation`. Every overlay is a rendered file.
- `audio`: `narration.segments[]`, `music` {asset_id, volume, fade_in_seconds, fade_out_seconds, ducking}, `sfx[]`. When SoundCraft owns the mix, the compose stage places one bounced file instead.
- `subtitles` {enabled, source: an SRT/VTT from `subtitle_gen`, style: `burn` | `sidecar`} → FilmCraft `captions.import`. Animated word-by-word captions have no native equivalent: accept FilmCraft caption styling, or use caption plates authored in EffectCraft/AniCraft.

### 6. Use Metadata For Timing Detail

Recommended metadata keys:

- `hold_windows`
- `stagger_rules`
- `transition_map`
- `scene_timing_notes`

### 7. Quality Gate

- `render_runtime`, `renderer_family`, `composition_mode` and the delivery promise match the proposal,
- every cut and overlay names a registered file (or a title),
- key information has enough dwell time,
- movement clarifies hierarchy,
- transitions stay consistent,
- narration has ducking configured under music,
- the edit remains readable on the target platform.

## Common Pitfalls

- Overcrowding the timeline with continuous motion.
- Revealing all elements at once.
- Letting stylistic motion reduce readability.
- Trimming a motion plate shorter than its reveal and hold.
- Writing fields the edit schema does not define (custom per-scene composition entries, caption style props, component overlays): every visual arrives as a file, captions use FilmCraft's caption style or authored caption plates.
