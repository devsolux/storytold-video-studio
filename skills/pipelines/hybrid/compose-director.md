# Compose Director - Hybrid Pipeline

## When To Use

Assemble and export the hybrid project so source media, support graphics and audio stay coherent across every output. FilmCraft does the assembly; this stage plans it, has the host execute it, and verifies the export.

## Runtime: Native Only

`edit_decisions.render_runtime` is `"native"`: FilmCraft owns the editable timeline and the final export. Support visuals arrive as files from the asset stage (VectorCraft cards, EffectCraft plates, PhotoCraft/LightCraft stills, admitted host MCP or local generation, stock); nothing is rendered here by another engine.

- Any other value — `native` is the only value the schema accepts. Stop and surface it; never route silently.
- `renderer_family` and `composition_mode` come from the brief unchanged; changing either is a logged, approved decision, not a compose-time fix.
- Overlays must already be image or video files. A component overlay (chart, callout) that was never rendered to a file goes back to assets.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["edit"]["edit_decisions"]`, `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["idea"]["brief"]` | Edit logic, support files, locked choices |
| Tools | `video_compose` (`preflight`, `plan`, `verify`) | Planning and verification — it never renders |
| Native apps | FilmCraft (timeline and export, required); SoundCraft (only when `audio_mix_owner: soundcraft`) | Executed through the host's direct connections |
| Skill | `skills/native/filmcraft-composition.md` | The compose loop in full |
| Playbook | Active style playbook | Output consistency |

## Process

### 1. Plan — `video_compose` `plan`

`plan` runs the pre-compose creative gates (delivery promise, slideshow risk, a locked `renderer_family`) and writes `renders/native_composition_plan.json`: ordered FilmCraft calls with exact integer-frame timing (source on V1, support overlays on V2, narration/music/sfx on A1–A3 or one SoundCraft mix file, captions), `$media`/`$clip` refs and the commands it needs. It returns blockers instead of a degraded plan — missing media, a source range longer than its file, an unknown transition: fix the edit, not the gate.

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<id>",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "asset_manifest": "projects/<id>/artifacts/asset_manifest.json", "profile": "youtube_landscape"})
video_compose.execute({"operation": "preflight", "plan": "projects/<id>/renders/native_composition_plan.json",
    "inventory": "projects/<id>/state/capability_inventory.json"})
# the host executes the plan steps through FilmCraft and saves the receipts
video_compose.execute({"operation": "verify", "project_dir": "projects/<id>",
    "plan": "projects/<id>/renders/native_composition_plan.json",
    "receipts": "projects/<id>/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json"})
```

When SoundCraft owns the mix, pass `audio_mix_owner: "soundcraft"` and `audio_mix_path` (its verified bounce, as an asset id or an absolute path) to `plan` and `preflight`; FilmCraft then places that one file.

**One output, one loop.** Each variant (hero 16:9, vertical, square, chaptered) is its own edit, plan and export. `plan` writes fixed file names under `project_dir` (the plan, then `native_export_verification.json`, `final_review.json`, `render_report.json`) and names the FilmCraft project after that folder, so give every variant its own folder (`projects/<id>/outputs/<variant>/` with its own `edit_decisions.json`), its own `profile` and `export_name`. Keep media paths in the asset manifest absolute: relative paths resolve against `project_dir`.

### 2. Preflight — `video_compose` `preflight`

With the plan and a fresh capability inventory: FilmCraft eligible and connected, every `required.commands` id in its live `command_list` (SoundCraft too when it owns the mix). A missing command is a blocker, never a guess. A plan made against a different FilmCraft binary or command set is re-planned.

### 3. Execute — the host drives FilmCraft

You run the steps in order through your own direct FilmCraft connection; Python never calls it.

- `media_import` once, binding `$media` refs to the returned ids in path order; then `command_run` each step (`file.newSequence`, `timeline.place`, `clip.speedDuration`, `sequence.applyVideoTransition`, `effects.setParam`, `graphics.newText`, `clip.audioGain`, `sequence.applyAudioTransition`, `essentialSound.generateDucking`, `captions.import`), binding `$clip` refs to the returned clip ids.
- Steps marked `resolve` need a live lookup first: `sequence_inspect` for motion parameter names, `effects.list` for a transition other than a dissolve. No match: stop and report — never substitute.
- After `file.newSequence`, `sequence_inspect` must show the planned size and frame rate. Preview support layers with `render_frame` before export.
- `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true` → `file.open` + `sequence_inspect` + `media.findMissing` → `render_frame` at the plan's `spot_frames`. Look at the frames.
- Record every result verbatim in `renders/filmcraft_receipts.json` (`pre_export_missing`, `export_result`, `reopen_sequence`, `reopen_missing`, `spot_frames`, `project_sha256`) and track each step as an attempt in `src/storytold_video/state/production_state.py`. An interrupted call is `unknown` until reconciled from evidence (the file and its hash, `jobs.list`); after a failure, `sequence_inspect` and re-plan from what is really on the timeline.

### 4. Verify — `video_compose` `verify`

`verify` runs the deterministic gates (pre-export media, export result, file, probe, reopen, spot frames, freshness), then the post-render self-review (`final_review.json`) and the `render_report`. An export whose result lists `offlineMedia` (MEDIA NOT FOUND slates) **failed**, even if the job "succeeded"; a finished job or a non-empty file is never proof. Only `verified` is reported as a finished export, and it is not a quality approval — the review below still applies. The stage's `render_report` lists every variant's verified output.

### 5. Review Source And Support Balance

The final export should still look like a source-led video with support, not a collage of unrelated systems.

### 6. Check Variant Integrity

For each output, verify at its spot frames and around every overlay window:

- crop safety,
- text safety,
- subtitle legibility,
- audio consistency.

Support overlays are repositioned per variant in its edit; a 16:9 overlay squeezed into 9:16 is a defect.

### 7. Keep Audio Coherent

Source dialogue, narration, music and effects should feel like one mix. In FilmCraft: `clip.audioGain` levels, `sequence.applyAudioTransition` fades, `essentialSound.generateDucking` under speech — then listen. When loudness shifts between source and generated sections, let SoundCraft own the mix (`audiosuite.process`, `bounce_mix` with `normalize`, which reports LUFS and true peak). If the source needs a grade, find FilmCraft's colour effect with `effects.list` and apply it with `effects.apply` / `effects.setParam` (card-documented, needs live confirmation); grade stills in LightCraft to match.

### 8. Use Render Metadata

Recommended metadata keys:

- `variant_outputs` (per variant: folder, export path, verification status)
- `balance_checks`
- `subtitle_checks`
- `audio_notes`

## Common Pitfalls

- Good master cut, broken platform variants.
- Support graphics clipping in vertical exports.
- Audio loudness shifting between source and generated sections.
- Reporting an export as done before `verify` returns `verified`, or ignoring a non-empty `offlineMedia`.
