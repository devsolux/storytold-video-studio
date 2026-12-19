# Edit Director - Cinematic Pipeline

## When To Use

This stage turns the beat map into a paced cinematic timeline. Rhythm and restraint matter more than effect count.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/edit_decisions.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]` | Assets, hero frames, beat map |
| Playbook | Active style playbook | Typography and transition consistency |

## Process

### 1. Cut By Emotion First

Cuts should follow:

- emotional emphasis,
- reveal timing,
- musical turns,
- visual contrast.

Do not optimize only for information density.

### 2. Protect Strong Moments

If a look, line, or gesture is doing the work, let it live. Do not over-cover it with extra inserts.

### 3. Use Sound To Push The Edit

Ambience, impacts, dropouts, and music changes should help create momentum between scenes.

There is no automatic beat sync. Cut to the music with the `audio_energy` sections the asset stage stored: put reveals and hard cuts on energy rises, let holds breathe through the drops, and write the chosen times into the cuts.

### 4. Use Metadata For Timing Logic

Recommended metadata keys:

- `beat_timing`
- `audio_turns`
- `title_card_windows`
- `reframe_notes`
- `grade_profile` (the look compose applies across the timeline)

### 5. Write The Native Edit

`edit_decisions` is what `video_compose` `plan` turns into FilmCraft calls (`src/storytold_video/schemas/artifacts/edit_decisions.schema.json`):

- Carry unchanged from the proposal: `render_runtime: "native"`, `renderer_family`, `composition_mode`, and `metadata.delivery_promise`. `native` is the only `render_runtime` value the schema accepts.
- `cuts[]` on V1 (`layer: "primary"`), back to back: `source` = the asset's file path (the promise gate counts motion by file extension; an asset id without one reads as a still), `in_seconds` / `out_seconds` inside the file's real length, `speed` for slow motion (constant per cut, FilmCraft `clip.speedDuration`; a ramp is built from short segments), `transform.animation` only where the scene plan asks for a push-in (it becomes FilmCraft motion keyframes).
- Transitions: `cut`, `dissolve` / `cross_dissolve`, or a named one such as a dip to black — matched live with `effects.list` at compose and blocked if FilmCraft has none.
- Title cards: templated as FilmCraft `graphics.newText` title cuts (`source: "title"` with `title` text, size, font); atelier as the rendered EffectCraft title movie placed as a cut, or as an `overlays[]` entry over footage.
- `overlays[]` (`asset_id`, `start_seconds`, `end_seconds`, `position`, `opacity`, `animation`) all go on V2 and must not overlap in time.
- `audio.music` (`volume`, fades, `ducking` under dialogue), `audio.narration.segments[]`, `audio.sfx[]` for impacts; a SoundCraft-owned mix is built from these same values.
- `subtitles` from an SRT/VTT written by `subtitle_gen` (`style: "burn"` or `"sidecar"`).

### 6. Quality Gate

- the emotional arc is intact,
- reveals land clearly,
- title cards are sparse and timed with intent,
- strong moments are not buried under coverage,
- the locked runtime, renderer family, composition mode and delivery promise are carried unchanged.

## Remake Mode (only with a `remake_plan`)

Applies only when the project has a `remake_plan` (`docs/REFERENCE_REMAKE.md`).

- Bind every required active moment to the edit with `bindings`: `picture` or `audio`
  with a `cut_id` (and `media_interval`, the span of the cut's source media that shows the
  moment), `title` with a title card's `cut_id`, `overlay` with its 1-based index in
  `overlays`, or `audio` with its 1-based `sfx` index. One moment may span several cuts.
- Source time, media trim points and output positions are three different clocks: a
  `media_interval` is in the source file's seconds, never in output time.
- The checkpoint writer resolves the bindings on a preview of the timeline and rejects a
  required moment that is unbound, trimmed away or out of order; `video_compose plan`
  refuses the same timeline before anything is exported.

## Common Pitfalls

- Overcutting emotional material.
- Using speed ramps or flashy transitions by default.
- Letting title cards replace editorial clarity.
