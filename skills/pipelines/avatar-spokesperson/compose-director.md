# Compose Director - Avatar Spokesperson Pipeline

## When To Use

Assemble and export the final spokesperson outputs. The bar is simple: the presenter must look stable, speech must be clear, and subtitles or support cards must not crowd the frame.

Python plans and judges; you (the host) execute through your own direct FilmCraft connection. Read `skills/native/filmcraft-composition.md` (the loop) first.

## Runtime (HARD RULE)

- `edit_decisions.render_runtime` must be `"native"`, carried unchanged from the idea stage. FilmCraft owns the timeline and the export; there is no second runtime to choose.
- Any other value — `native` is the only value the schema accepts. Stop and surface it; never route silently.
- The runtime-swap check in `verify` reads `edit_decisions.metadata.proposal_render_runtime` (`"native"`, written by the edit stage); this pipeline has no proposal packet.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["edit"]["edit_decisions"]`, `state.artifacts["assets"]["asset_manifest"]` | What to assemble |
| Tools | `video_compose` (`preflight`, `plan`, `verify`), `visual_qa`, `audio_probe`, `face_tracker` | Plan, verification, variant reframes |
| Native apps | FilmCraft (required); SoundCraft (when it owns the mix); EffectCraft (keyed presenter) — the stage's `native_apps` in the manifest | Timeline, export, plates |
| Playbook | Active style playbook | Typography and layout rules |

Audio and joins are native: mixing and ducking are FilmCraft `clip.audioGain` + `essentialSound.generateDucking` (or a SoundCraft `bounce_mix`, `audio_mix_owner: soundcraft`); narration cleanup is SoundCraft `audiosuite.process`; joining scenes is FilmCraft `timeline.place` + `sequence.applyVideoTransition`. FFmpeg is for inspection only.

## Process

### 1. Check the inputs before planning

- **Presenter motion is real.** Every presenter cut is a video file (an avatar render, a lip-synced plate or recorded footage), not a still with a zoom. The delivery promise (`avatar_presenter`) blocks still-led cuts in `plan`.
- **Mouth and audio line up.** `audio_probe` the presenter render and the narration it was driven by: their durations must match within a frame. A render that is shorter or longer drifts; regenerate it rather than stretching it.
- **Keyed presenter** (transparent-avatar layout): the matte exists as a file (EffectCraft Keylight render with alpha, or `bg_remove` mattes), checked on frames with head turns and hands.
- Every file is registered with its SHA-256 in `src/storytold_video/state/production_state.py`.

### 2. Plan The Hero Cut First

Prefer one strong master before derivatives. The hero edit carries the presenter on V1 (or the background on V1 and the keyed presenter on V2), subtitles, lower thirds and CTA cards on V2 or as a `title` cut, and the narration.

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<id>",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "asset_manifest": "projects/<id>/artifacts/asset_manifest.json", "profile": "youtube_landscape",
    "export_name": "hero.mp4", "inventory": "projects/<id>/state/capability_inventory.json"})
video_compose.execute({"operation": "preflight", "plan": "projects/<id>/renders/native_composition_plan.json",
    "inventory": "projects/<id>/state/capability_inventory.json"})
```

`plan` writes `renders/native_composition_plan.json` (ordered FilmCraft calls, exact integer-frame timing, `$media`/`$clip` refs, required commands) or returns blockers: missing media, a range longer than the file, an unsupported transition, a delivery-promise violation. Fix the edit, not the gate. `preflight` needs FilmCraft eligible and every required command in the live `command_list` (SoundCraft too when it owns the mix); refresh the inventory first.

Audio: when the edit lists narration segments or a SoundCraft mix, the planner places the presenter video with `audio: false` and uses those files instead (`audio.source_audio: auto`). That is usually what you want (the original narration is cleaner than an avatar render's re-encoded audio), as long as both start at frame 0 of their cut. For a recorded presenter whose speech lives in the footage, add only music/sfx (the footage audio stays) or follow the audio routes of `skills/pipelines/talking-head/compose-director.md` (Step 2); `source_audio: keep` or `mute` overrides the default.

### 3. Execute Through FilmCraft (host)

Run the plan's steps in order and record each result verbatim; track every call as an attempt in `src/storytold_video/state/production_state.py` (an interrupted call is `unknown` until reconciled from evidence). Motion and opacity parameter names are read live with `sequence_inspect`. Then `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true` (`offlineMedia` must be `[]`) → `file.open` + `sequence_inspect` + `media.findMissing` → `render_frame` at the spot frames.

### 4. Keep The Frame Clean

Subtitle and CTA placement matter more here than flashy transitions. Leave the face and mouth region unobstructed: captions sit below the chin, lower thirds stay clear of the caption band, CTA cards do not cover the presenter while they speak. Check it on `render_frame`; if FilmCraft's caption options cannot place them clear of the mouth (read them live), report it.

### 5. Verify And Review Every Output

```python
video_compose.execute({"operation": "verify", "project_dir": "projects/<id>",
    "plan": "projects/<id>/renders/native_composition_plan.json",
    "receipts": "projects/<id>/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "narration_transcript_path": "projects/<id>/renders/hero_transcript.json",
    "script_text": "<the approved spoken copy>"})
```

The transcript is `transcriber` run on the export (it writes `hero_transcript.json` into its `output_dir`); the final review compares it with the script, which catches dropped words and mispronounced names. Offline media is FAILED even when the export job "succeeded". Only `verified` is a finished export, and it is not a quality approval.

Then look and listen. If the avatar path used lip sync or an audio-driven talking head, check:

- mouth timing at the start, middle and end (drift shows up late on long sections),
- face artifacts (teeth, blurred mouth, warping at the jaw or hairline, frozen eyes),
- audio clarity and level (speech around -16 LUFS, music well under it).

```
visual_qa.execute({
    "operation": "review",
    "input_path": "<project>/renders/hero.mp4",
    "timestamps": [1.0, 8.0, 20.0, 40.0],
})
```

### 6. Variants Late

Vertical or square cutdowns are separate plans with their own `profile` (`instagram_reels`, `tiktok`, `instagram_feed`) and export name, made only after the hero is approved. Reframe with `face_tracker` data and FilmCraft motion keyframes (each variant cut carries `transform.animation` `"reframe"` or `"face_follow"`, otherwise the plan places it untouched); re-check that the presenter, captions and CTA all survive the crop.

### 7. Record Findings

Record important findings in:

- `render_report.verification_notes`
- `render_report.warnings`
- `render_report.metadata.variant_notes`

### 8. Quality Gate

- `verify` says `verified` for every output,
- speech is clear,
- subtitles stay readable and off the mouth,
- the presenter remains visually stable, with no drift.

## Common Pitfalls

- Letting subtitles cover the chin or mouth area.
- Shipping a long lip-sync render without spot-checking drift.
- Making derivative crops that cut off the presenter or CTA.
- Treating a finished export job as proof without `verify`.
