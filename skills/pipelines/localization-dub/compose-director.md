# Compose Director - Localization Dub Pipeline

## When To Use

Assemble and export the localized outputs through FilmCraft. The quality bar is intelligibility, timing coherence, and clear version labeling across every language package.

## Runtime: Native Only

`edit_decisions.render_runtime` is `"native"` for every locale: FilmCraft owns each locale's editable timeline and export. Dubbed voices, lip-sync shots, caption files, replacement plates and mixes arrive as files.

- Any other value — `native` is the only value the schema accepts. Stop and surface it; never route silently.
- `renderer_family` and `composition_mode` come from the brief unchanged for every locale.
- Captions are imported files with FilmCraft's own styling; animated word-by-word captions are blocked natively.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json` | Artifact validation |
| Prior artifacts | per-locale `edit_decisions`, `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["idea"]["brief"]` | Locale-specific instructions and locked choices |
| Tools | `video_compose` (`preflight`, `plan`, `verify`), `audio_probe` | Planning, verification, audio inspection |
| Native apps | FilmCraft (required); SoundCraft (when `audio_mix_owner: soundcraft`) | Executed through the host's direct connections |
| Skill | `skills/native/filmcraft-composition.md` | The compose loop in full |
| Playbook | Active style playbook | Subtitle placement and output quality |

## Process

### 1. Render By Locale

Treat each target language and treatment as its own job: its own folder (`projects/<id>/outputs/<locale>-<mode>/` with its `edit_decisions.json`), `profile` and `export_name` carrying the ISO code (`es-MX-dub.mp4`). `plan` writes fixed file names under `project_dir` (the plan, then `native_export_verification.json`, `final_review.json`, `render_report.json`) and names the FilmCraft project after the folder; keep asset manifest paths absolute, since relative paths resolve against `project_dir`.

### 2. Run The Native Loop Per Locale

1. **Plan** — `video_compose` `plan` runs the creative gates (delivery promise, slideshow risk, a locked `renderer_family`) and writes `renders/native_composition_plan.json`: ordered FilmCraft calls at exact integer frames (source and lip-sync ranges on V1, replacement plates on V2, dub segments, bed or SoundCraft mix on A1–A3, the locale's caption file), `$media`/`$clip` refs, required commands, and blockers instead of a degraded plan (a dub segment longer than its file, a missing caption file). Fix the edit, not the gate.
2. **Preflight** — `video_compose` `preflight` with the plan and a fresh inventory: FilmCraft (and SoundCraft when it owns the mix) eligible with every required command in the live `command_list`.
3. **Execute** — the host runs the steps in order through its own FilmCraft connection: `media_import` (bind `$media` in path order), `command_run` for `file.newSequence`, `timeline.place`, `effects.setParam`, `graphics.newText`, `clip.audioGain`, `sequence.applyAudioTransition`, `essentialSound.generateDucking`, `captions.import` (bind `$clip`); `sequence_inspect` after the new sequence; then `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true` (the plan sets `burnCaptions`, or a caption sidecar for `style: "sidecar"`) → `file.open` + `sequence_inspect` + `media.findMissing` → `render_frame` at the `spot_frames`. Record every result verbatim in `renders/filmcraft_receipts.json` and each step as an attempt in `src/storytold_video/state/production_state.py`; an interrupted call is `unknown` until reconciled from the file, its hash or `jobs.list`.
4. **Verify** — `video_compose` `verify`: deterministic gates, `final_review.json`, `render_report.json`. A non-empty `offlineMedia` means the export **failed**, whatever the job status said. Only `verified` counts as finished.

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<id>/outputs/es-MX-dub",
    "edit_decisions": "projects/<id>/outputs/es-MX-dub/edit_decisions.json",
    "asset_manifest": "projects/<id>/artifacts/asset_manifest.json",
    "profile": "youtube_landscape", "export_name": "es-MX-dub.mp4"})
video_compose.execute({"operation": "preflight",
    "plan": "projects/<id>/outputs/es-MX-dub/renders/native_composition_plan.json",
    "inventory": "projects/<id>/state/capability_inventory.json"})
# the host executes the plan steps through FilmCraft and saves the receipts
video_compose.execute({"operation": "verify", "project_dir": "projects/<id>/outputs/es-MX-dub",
    "plan": "projects/<id>/outputs/es-MX-dub/renders/native_composition_plan.json",
    "receipts": "projects/<id>/outputs/es-MX-dub/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<id>/outputs/es-MX-dub/edit_decisions.json"})
```

### 3. Mix Each Locale

- The planner keeps the source clips' own audio only when the edit has no narration, music, sfx or SoundCraft mix. A dub therefore replaces the original track; whatever should stay underneath (M&E stem, or the original ducked for voice-over style) must be its own audio file in the edit.
- FilmCraft-owned: dub segments on one track, the bed with `clip.audioGain`, fades and `essentialSound.generateDucking`; listen to the ducking.
- SoundCraft-owned: dub and bed in one session, `audiosuite.process` where the voice needs it, `bounce_mix` with `normalize` to the same target for every locale (it reports LUFS and true peak); pass `audio_mix_owner: "soundcraft"` and `audio_mix_path` (asset id or absolute path) to `plan` and `preflight`.
- Subtitle-only deliverables keep the source audio: no narration, music or mix in that edit.

### 4. Expect Timing Adjustments

Allow for:

- subtitle reflow,
- dub-audio duration drift,
- longer CTA holds,
- optional trims or coverage sections.

### 5. Verify Every Locale

Beyond the `verify` gates, check:

- intelligibility (listen; `audio_probe` for level and length),
- subtitle fit and line length after translation,
- obvious sync drift, and lip-sync shots at their `render_frame` spot checks,
- version labeling.

Record important findings in:

- `render_report.verification_notes`
- `render_report.warnings`
- `render_report.metadata.locale_notes`

### 6. Quality Gate

- each locale output exists and `verify` returned `verified`,
- the dub and subtitle timing are acceptable,
- labels and filenames are unambiguous,
- warnings are preserved,
- the stage's `render_report` lists every verified export in `outputs[]`, with `metadata.locale_index` (locale, treatment, folder, export path, verification status).

## Common Pitfalls

- Rendering all locales as if they were timing-identical.
- Forgetting to re-check subtitle line length after translation.
- Naming outputs in ways that hide the locale or treatment mode.
- Expecting the original background audio to survive under a dub without supplying it as a file.
