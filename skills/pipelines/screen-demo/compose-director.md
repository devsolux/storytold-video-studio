# Compose Director - Screen Demo Pipeline

## When To Use

Assemble and export the final screen-demo outputs through FilmCraft. The quality bar is simple: the UI must be readable, the pacing must feel intentional, and the result must match the planned platform shapes.

## Runtime: Native Only

`edit_decisions.render_runtime` is `"native"`: FilmCraft owns the editable timeline and the final export. The recording, callout and mask plates, cards, narration, mix and caption files arrive as files.

- Any other value — `native` is the only value the schema accepts. Stop and surface it; never route silently.
- Synthetic terminal scenes and synthetic HTML UI scenes are **blocked**: no native app animates them. An edit with `terminal_scene` cuts goes back to the user — the replacement is a real terminal recording (`screen_recorder` / `cap_recorder`), re-cut at edit.
- `renderer_family` (`screen-demo`) and `composition_mode` come from the brief unchanged.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["edit"]["edit_decisions"]`, `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["idea"]["brief"]` | What to assemble, locked choices |
| Tools | `video_compose` (`preflight`, `plan`, `verify`), `frame_sampler`, `audio_probe` | Planning, verification, legibility and audio checks |
| Native apps | FilmCraft (required); SoundCraft (when `audio_mix_owner: soundcraft`) | Executed through the host's direct connections |
| Skill | `skills/native/filmcraft-composition.md` | The compose loop in full |
| Playbook | Active style playbook | Quality targets |

## Process

### 1. Plan — `video_compose` `plan`

`plan` runs the pre-compose creative gates (delivery promise, slideshow risk, a locked `renderer_family`) and writes `renders/native_composition_plan.json`: ordered FilmCraft calls at exact integer frames — the recording's trimmed ranges on V1 with `clip.speedDuration` for sped-up waits, zoom keyframe steps, callout and mask plates on V2, narration / mix on A1–A3, captions — with `$media`/`$clip` refs, the commands it needs, and blockers instead of a degraded plan. Fix the edit, not the gate.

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

For text-heavy captures pass a `sequence` at the capture size (or `youtube_4k`) instead of downscaling, and text-preserving `export_overrides` (for example a lower `crf`). Each extra aspect ratio is its own edit, plan and export in its own folder (`projects/<id>/outputs/<variant>/`): `plan` writes fixed file names under `project_dir` and names the FilmCraft project after it. Keep asset manifest paths absolute; relative paths resolve against `project_dir`.

### 2. Preflight — `video_compose` `preflight`

With the plan and a fresh capability inventory: FilmCraft eligible and connected, every `required.commands` id in its live `command_list` (SoundCraft too when it owns the mix). A missing command is a blocker, never a guess.

### 3. Execute — the host drives FilmCraft

You run the steps in order through your own direct FilmCraft connection:

- `media_import` once (bind `$media` in path order); `command_run` for `file.newSequence`, `timeline.place`, `clip.speedDuration`, `effects.setParam`, `graphics.newText`, `clip.audioGain`, `essentialSound.generateDucking`, `captions.import` (bind `$clip` to the returned clip ids); `sequence_inspect` after the new sequence must show the planned size and rate.
- **Zooms are motion keyframes.** At each `resolve` step read the motion effect's parameter names and ranges with `sequence_inspect`, then turn the scene plan's `crop_regions` into scale/position keyframes (`effects.setParam` keyframes, or `effects.addKeyframe` — card-documented, needs live confirmation; it toggles, so `{added: false}` means it removed one). Ease in before the action, hold during it, return wide between steps. Look at `render_frame` inside every zoom.
- `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true` → `file.open` + `sequence_inspect` + `media.findMissing` → `render_frame` at the plan's `spot_frames`.
- Record every result verbatim in `renders/filmcraft_receipts.json` (`pre_export_missing`, `export_result`, `reopen_sequence`, `reopen_missing`, `spot_frames`, `project_sha256`) and each step as an attempt in `src/storytold_video/state/production_state.py`. An interrupted call is `unknown` until reconciled from the file, its hash or `jobs.list`; after a failure, `sequence_inspect` and re-plan from what is really on the timeline.

### 4. Verify — `video_compose` `verify`

`verify` runs the deterministic gates (pre-export media, export result, file, probe, reopen, spot frames, freshness), then the post-render self-review (`final_review.json`) and the `render_report`. An export whose result lists `offlineMedia` (MEDIA NOT FOUND slates) **failed**, even if the job "succeeded". Only `verified` is reported as a finished export — and it is not a legibility approval; the checks below still apply.

### 5. Choose Output Shapes Pragmatically

| Platform | Aspect Ratio | Profile | Notes |
|----------|--------------|---------|-------|
| YouTube / docs | `16:9` | `youtube_landscape`, `youtube_4k`, or a `sequence` at the capture size | safest default for dense UI |
| LinkedIn / feed | `1:1` | `instagram_feed` (1080×1080) | good compromise when vertical is too tight |
| Shorts / Reels / TikTok | `9:16` | `youtube_shorts`, `instagram_reels`, `tiktok` | only if the crop plan is actually readable |

### 6. Author In The Right Order

The plan orders the FilmCraft calls; the edit should be authored in this order so each layer is judged on the one below it:

1. trims and speed changes (`cuts[]` ranges, `speed`),
2. crop and framing (zoom keyframes),
3. callouts and masks (V2 plates),
4. captions (`subtitles`, burned or sidecar),
5. audio (narration, SoundCraft-cleaned speech, gain, ducking),
6. export settings that preserve text.

### 7. Keep Audio Honest

- preserve original speech clarity; keyboard and room noise are cleaned in SoundCraft (`audiosuite.process`), not hidden under music,
- do not overcompress,
- mute or simplify useless sped-up noise,
- use music sparingly, if at all — and remember the planner drops the recording's own audio whenever the edit has narration, music, sfx or a SoundCraft mix, so recorded speech that must survive goes into that mix.

### 8. Check Every Output

**File checks** (from the `verify` gates):
- [ ] Export exists, probes as the planned resolution, frame rate and duration
- [ ] `offlineMedia` is empty and the reopened project matches the plan

**Visual spot checks** (`render_frame`, `frame_sampler` across zooms and mask windows):
- [ ] Text is sharp and readable at sampled frames
- [ ] Zoom moves are smooth enough to follow
- [ ] Callout overlays appear and disappear cleanly
- [ ] Masks fully cover sensitive data at every frame they are meant to
- [ ] No black frames or timing glitches
- [ ] Captions do not sit on top of critical UI

**Audio spot checks** (listen; `audio_probe`):
- [ ] Narration/voiceover is clear and consistent in volume
- [ ] Music, if used, is not competing with speech
- [ ] No obvious audio glitches at speed boundaries
- [ ] No clipping or distortion

Record important findings in:

- `render_report.verification_notes`
- `render_report.warnings`
- `render_report.metadata.variant_notes`

## Common Pitfalls

- Rendering `9:16` versions that are technically exported but practically unreadable.
- Downscaling a 4K capture or exporting text with generic low-bitrate social settings.
- Letting decorative backgrounds or padding reduce usable UI area too far.
- Faking a terminal or UI animation instead of recording the real thing.
