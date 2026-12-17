# Compose Director - Podcast Repurpose Pipeline

## When To Use

Assemble and export the podcast-derived outputs through FilmCraft with audio fidelity as the top priority. The visuals support the speech; they never compete with it.

## Runtime: Native Only

`edit_decisions.render_runtime` is `"native"`: FilmCraft owns each deliverable's editable timeline and export. The cleaned mix comes from SoundCraft, cards from VectorCraft, motion plates from EffectCraft, captions from `subtitle_gen` — all as files.

- Any other value — `native` is the only value the schema accepts. Stop and surface it; never route silently.
- `renderer_family` and `composition_mode` come from the brief unchanged.
- Animated word-by-word captions are blocked natively; FilmCraft burns the caption file with its own styling unless approved EffectCraft/AniCraft caption plates exist.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json` | Artifact validation |
| Prior artifacts | per-deliverable `edit_decisions`, `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["idea"]["brief"]` | Output plans, asset paths, locked choices |
| Tools | `video_compose` (`preflight`, `plan`, `verify`), `audio_probe` | Planning, verification, audio inspection |
| Native apps | FilmCraft (required); SoundCraft (when `audio_mix_owner: soundcraft`) | Executed through the host's direct connections |
| Skill | `skills/native/filmcraft-composition.md` | The compose loop in full |
| Playbook | Active style playbook | Brand consistency |

## Process

### 1. Render Highest-Value Outputs First

Priority order:

1. short highlight clips
2. quote-led clips
3. optional long-form companion video

This keeps the most publishable assets available first. Each deliverable is its own job: its own folder (`projects/<id>/outputs/<deliverable>/` with its `edit_decisions.json`), `profile` and `export_name`. `plan` writes fixed file names under `project_dir` (the plan, then `native_export_verification.json`, `final_review.json`, `render_report.json`) and names the FilmCraft project after the folder; keep asset manifest paths absolute, since relative paths resolve against `project_dir`.

### 2. Run The Native Loop Per Deliverable

1. **Plan** — `video_compose` `plan` runs the creative gates (delivery promise, slideshow risk, a locked `renderer_family`) and writes `renders/native_composition_plan.json`: ordered FilmCraft calls at exact integer frames (cards or source video on V1, plates and speaker labels on V2, the mix or narration/music on A1–A3, captions), `$media`/`$clip` refs, required commands, and blockers instead of a degraded plan. Fix the edit, not the gate. When SoundCraft owns the mix, pass `audio_mix_owner: "soundcraft"` and `audio_mix_path` (its verified bounce, as an asset id or an absolute path).
2. **Preflight** — `video_compose` `preflight` with the plan and a fresh inventory: FilmCraft, and SoundCraft when it owns the mix, eligible with every required command in the live `command_list`.
3. **Execute** — the host runs the steps in order through its own FilmCraft connection: `media_import` (bind `$media` in path order), `command_run` for `file.newSequence`, `timeline.place`, `effects.setParam`, `graphics.newText`, `clip.audioGain`, `sequence.applyAudioTransition`, `essentialSound.generateDucking`, `captions.import` (bind `$clip`); `sequence_inspect` after the new sequence and for any motion parameter a `resolve` step needs; then `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true` → `file.open` + `sequence_inspect` + `media.findMissing` → `render_frame` at the `spot_frames`. Record every result verbatim in `renders/filmcraft_receipts.json` and each step as an attempt in `src/storytold_video/state/production_state.py`; an interrupted call is `unknown` until reconciled from the file, its hash or `jobs.list`.
4. **Verify** — `video_compose` `verify`: deterministic gates, `final_review.json`, `render_report.json`. A non-empty `offlineMedia` means the export **failed**, whatever the job status said. Only `verified` counts as finished.

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<id>/outputs/clip-01-reels",
    "edit_decisions": "projects/<id>/outputs/clip-01-reels/edit_decisions.json",
    "asset_manifest": "projects/<id>/artifacts/asset_manifest.json", "profile": "instagram_reels",
    "audio_mix_owner": "soundcraft", "audio_mix_path": "clip-01-mix",
    "export_name": "clip-01-reels.mp4"})
video_compose.execute({"operation": "preflight",
    "plan": "projects/<id>/outputs/clip-01-reels/renders/native_composition_plan.json",
    "inventory": "projects/<id>/state/capability_inventory.json", "audio_mix_owner": "soundcraft"})
# the host executes the plan steps through FilmCraft and saves the receipts
video_compose.execute({"operation": "verify", "project_dir": "projects/<id>/outputs/clip-01-reels",
    "plan": "projects/<id>/outputs/clip-01-reels/renders/native_composition_plan.json",
    "receipts": "projects/<id>/outputs/clip-01-reels/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<id>/outputs/clip-01-reels/edit_decisions.json"})
```

### 3. Preserve Audio Quality

- SoundCraft owns cleanup and loudness: `audiosuite.process` for noise and clarity, `bounce_mix` with `normalize` to the episode's target (it reports LUFS and true peak). Bounce lossless (WAV/AIFF/FLAC) so FilmCraft's export is the only lossy encode.
- FilmCraft alone can only set levels (`clip.audioGain`), fades and ducking (`essentialSound.generateDucking`) — it does not clean speech.
- The planner keeps a picture clip's own audio only when the edit has no narration, music, sfx or SoundCraft mix. For a video podcast with music, the speech must be inside the SoundCraft mix.
- Use music sparingly and only when it does not compete; verify caption sync after export.
- An audio-only deliverable is the verified SoundCraft bounce (check it with `audio_probe` and listen), not a FilmCraft export: `verify` expects a video stream.

### 4. Respect Platform Shapes

- `9:16` for short-form social (`youtube_shorts`, `instagram_reels`, `tiktok`)
- `1:1` for quote-led or feed-safe clips (`instagram_feed`)
- `16:9` for the long-form YouTube companion (`youtube_landscape`)

### 5. Keep Audiogram Motion Honest

An audiogram is a still-led layout by design: a VectorCraft or PhotoCraft card on V1, speaker label and captions on top, and gentle motion — FilmCraft motion keyframes on the card, or an EffectCraft plate on V2. Only call it a waveform if the EffectCraft plate really follows the audio.

### 6. Verify Every Deliverable

Beyond the `verify` gates:

- correct duration,
- correct aspect ratio,
- readable captions,
- accurate speaker attribution,
- stable audio (bounce LUFS and true peak recorded; listen to the export),
- consistent brand treatment.

### 7. Use Render Report Metadata

The stage's `render_report` lists every verified export in `outputs[]`. Recommended metadata keys:

- `deliverable_groups` (per deliverable: folder, profile, export path, verification status)
- `audio_notes` (mix owner, loudness target, bounce reports)
- `subtitle_checks`
- `failed_outputs`

## Common Pitfalls

- Letting visual treatments degrade audio quality.
- Rendering the full companion first and delaying the clips that matter most.
- Forgetting that a simple, readable clip beats a technically elaborate but confusing one.
- Losing source speech because music was added without a SoundCraft mix.
