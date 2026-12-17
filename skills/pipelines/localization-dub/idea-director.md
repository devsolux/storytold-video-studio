# Idea Director - Localization Dub Pipeline

## When To Use

Use this pipeline when the user has a source video and wants translated deliverables: subtitles, dubbed audio, or localized videos in one or more target languages.

Your first responsibility is to define what kind of localization is actually required, because subtitle-only, dubbed-audio, and lip-synced translation are different jobs.

## Native Plan (MANDATORY — present it before locking the brief)

New work is `render_runtime: "native"`: FilmCraft owns every locale's editable timeline and export; voices, lip-sync shots, caption files and mixes arrive as files. There is no second runtime to choose (docs/AGENT_GUIDE.md → "Composition Runtime Is Native (HARD RULE)").

1. **Discover first.** Record the capability inventory, run the discovery summary and pipeline coverage (docs/AGENT_GUIDE.md → "Discover — Mandatory Preflight"), and read each stage's `native_apps` / `host_mcp_capabilities` in `src/storytold_video/resources/pipelines/localization-dub.yaml`. FilmCraft must be eligible (`native_app_status`); fixes are proposals, never installs or registrations without the user's yes.
2. **Present the plan as a table:**

   | Need | Produced by | Handed to FilmCraft as |
   |------|-------------|------------------------|
   | Source video | user-supplied | MP4/MOV on V1 |
   | Source transcript | `transcriber` (local); host MCP `transcription` only with an `external_asset_transfer` approval | transcript JSON |
   | Translation | drafted by you for human review, or host MCP `translation` | reviewed script per locale |
   | Dubbed voice | `tts_selector` (local `piper_tts` where a voice exists for the language) or host MCP `tts`; host MCP `voice_clone` to keep the speaker's voice | WAV segments per locale |
   | Lip-sync (selected shots) | host MCP `lip_sync` or local `lip_sync` (Wav2Lip) | MP4 ranges replacing those shots on V1 |
   | Captions per locale | `subtitle_gen` | SRT/VTT → FilmCraft `captions.import`, burned or sidecar |
   | On-screen text replacement | VectorCraft / PhotoCraft plates, or FilmCraft `graphics.newText` | PNG on V2, or a native title |
   | Mix | FilmCraft (dub placement, `clip.audioGain`, `essentialSound.generateDucking`) or SoundCraft (dub + bed bounced with `normalize`) | one mix file per locale when SoundCraft owns it |

   Every locale × treatment is one FilmCraft sequence and export, named with its ISO code (`es-MX`, not "Spanish").
3. **Background audio, honestly.** No listed tool separates dialogue from the original mix. A clean dub needs a supplied music-and-effects (M&E) stem; without one, choose voice-over style (the original ducked under the dub) or a new bed. Say which at idea.
4. **Lock and log:** `render_runtime: "native"` in `brief.metadata.render_runtime`; `renderer_family` (`renderer_family_selection`) follows the source's grammar, usually `presenter` — `plan` refuses an edit without one; `composition_mode` (`composition_mode`) — `templated` is the default for locale variants, `atelier` only for re-designed localized graphics (more iteration — say so); the audio mix owner; a `delivery_promise` with `promise_type: "localization"`.
5. **Music plan.** Usually the source's own bed or M&E. If new music is needed, check `registry.get_by_capability("music_library")`, `registry.get_by_capability("music_search")` and `registry.get_by_capability("music_generation")` (local `comfyui_music`) plus host MCP `music_generation`, or a user track; log `music_source`.
6. **Costs and approvals.** Name every remote step (server, model, cost from the registry or the server's own report — unknown is never free) and its approvals: `paid_mcp`; `external_asset_transfer` for source audio, transcript or faces sent to a remote `transcription`, `translation`, `tts`, `voice_clone` or `lip_sync` server; `model_download` for uncached local weights (`piper_tts` voices, `lip_sync`). Voice cloning also needs the speaker's consent. Record them in `src/storytold_video/state/production_state.py`; multiply per-locale costs by the locale count before asking.
7. **Blocked items, stated plainly.** Animated word-by-word captions have no native equivalent (FilmCraft caption styling instead). Lip-sync on profile, distant or fast-cut shots will look wrong — say so before promising it.

## Reference Inputs

- `skills/creative/short-form.md`
- `skills/creative/long-form.md`

## Process

### 1. Define The Localization Scope

Capture:

- source language,
- target languages,
- review owner,
- whether glossary or legal review is required,
- whether the user needs subtitles, dubbed audio, lip-sync, or a mix.

### 2. Classify The Source

Record the source mode:

- `single_speaker`
- `multi_speaker`
- `voiceover_led`
- `speaker_led_on_camera`

Also record whether on-screen text or motion graphics will need manual replacement or coverage.

### 3. Pick Deliverables That Match Reality

Possible deliverables:

- subtitle package only,
- dubbed video without lip sync,
- lip-synced localized video,
- per-language export bundle.

### 4. Build The Brief

Recommended metadata keys:

- `source_language`
- `target_languages`
- `deliverable_mode_map`
- `glossary_terms`
- `protected_terms`
- `review_requirements`
- `timing_risks`
- `background_audio` (`me_stem`, `voice_over`, `new_bed`)
- `render_runtime`, `renderer_family`, `composition_mode`, `audio_mix_owner`
- `native_plan`, `music_plan`, `approvals_needed`, `blocked_capabilities`

### 5. Quality Gate

- localization scope is explicit,
- target outputs are realistic,
- glossary and review requirements are captured,
- risk increases from speaker count or visible mouths are surfaced,
- the native plan names who produces every locale file, with approvals and blocked items stated.

## Common Pitfalls

- Calling every translation request a dubbing request.
- Ignoring glossary control until after audio is generated.
- Promising lip sync on visually difficult source footage without warning.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
