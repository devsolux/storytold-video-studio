# Edit Director - Localization Dub Pipeline

## When To Use

Translate the scene plan and localized asset kit into concrete timeline decisions for each language output. The goal is to preserve the source structure where possible without pretending all languages land on the same timing.

## Native Edit Shape

Write one `edit_decisions.json` per locale and treatment in its own folder (`projects/<id>/outputs/<locale>-<mode>/`); compose plans each one separately.

- `render_runtime: "native"`, `renderer_family`, `composition_mode` and `metadata.delivery_promise` carried unchanged from the brief; copy the brief's runtime into `metadata.proposal_render_runtime` so the runtime-swap check runs. Record `metadata.locale` and `metadata.profile`.
- `cuts[]` on V1 mirror the source; a lip-synced shot is its own cut whose `source` is the lip-sync MP4 for that range.
- `audio.narration.segments[]` are the dub segments (`asset_id`, `start_seconds`, `end_seconds` — never longer than the file). The bed (M&E stem or the original for voice-over style) goes in `audio.music` with `volume` and `ducking`. The planner drops the source clips' own audio whenever narration, music, sfx or a mix is present.
- `subtitles` {enabled, source (the locale's SRT/VTT), style `"burn"` or `"sidecar"`}.
- `overlays[]` on V2 for replacement-text plates; `title` cuts for native replacement title cards.
- A subtitle-only deliverable has no narration, music or mix, so the source audio stays.

## Process

### 1. Preserve Structure By Default

Keep the original scene order and major timing unless the translated audio clearly requires extension, compression, or coverage.

### 2. Apply The Chosen Dub Mode

Per deliverable, decide where to:

- keep original picture with new subtitles,
- replace only the audio,
- use lip-sync output,
- cover mismatch with graphics or B-roll.

### 3. Keep Language Variants Organized

Separate timeline decisions by locale so versioning stays clear all the way into compose and publish.

### 4. Use Metadata For Variant Control

Recommended metadata keys:

- `locale_timeline_map`
- `timing_adjustments`
- `coverage_sections`
- `subtitle_strategy_by_locale`

### 5. Quality Gate

- language variants are explicit,
- timing changes are recorded,
- coverage decisions are deliberate,
- the original structure is only changed where necessary.

## Common Pitfalls

- Forcing every language to match source timing exactly.
- Mixing locale-specific notes into one ambiguous edit list.
- Hiding sections where the dub treatment is visually weak.
