# Compose Director — Talking Head Pipeline

## When to Use

You have approved edit decisions and an asset manifest. Your job is to turn them into an editable FilmCraft timeline and a verified export: the cut list with its jump cuts and punch-ins, the reframe for the target platform, B-roll and overlays, captions, the speech and music mix at the loudness target, and the final file for the target profile. Then review it and submit the render report.

Python plans and judges; you (the host) execute through your own direct FilmCraft connection. Read `skills/native/filmcraft-composition.md` (the loop) and `skills/native/cross-app-handoff.md` (files between apps) first.

## Runtime (HARD RULE)

- `edit_decisions.render_runtime` must be `"native"`, carried unchanged from the idea stage. FilmCraft owns the timeline and the export; there is no second runtime to choose.
- Any other value — `native` is the only value the schema accepts. Stop and surface it; never route silently.
- `renderer_family` (`presenter`) and `composition_mode` come from the idea stage unchanged; `plan` blocks when `renderer_family` is missing.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json`, `src/storytold_video/schemas/artifacts/final_review.schema.json` | Artifact validation |
| Prior artifacts | Edit decisions, Asset manifest, Scene plan (optional) | Plan inputs |
| Tools | `video_compose` (`preflight`, `plan`, `verify`), `visual_qa`, `audio_probe`, `audio_energy`, `face_tracker` | Planning, verification, reframe data |
| Native apps | FilmCraft (required); SoundCraft (when it owns the mix or cleans speech); EffectCraft (keyed or animated plates) — the stage's `native_apps` in the manifest | Timeline, export, plates |
| Media profiles | `src/storytold_video/native/media_profiles.py` | Sequence size, fps |

## Native routes

Every job is either a decision in `edit_decisions`, a file made by a native app before planning, or a FilmCraft call in the plan. Status from `docs/CAPABILITY_MATRIX.md`: "live-verified" ids were confirmed on FilmCraft 0.20.1; "card-documented" ids must be confirmed in the live `command_list` at preflight.

| Job | Native route | Status |
|-----|--------------|--------|
| Silence removal, jump cuts | Cut list in `edit_decisions` (transcript gaps; SoundCraft `edit.strip_silence_preview` spans) placed with FilmCraft `timeline.place` (exact `sourceIn` + duration) | placement live-verified; strip-silence card-documented |
| Speed change, fast-forward through pauses | `cuts[].speed` → `clip.speedDuration` | live-verified |
| Reframe to 9:16 / 1:1, punch-ins | Sequence at the target size (`profile`) + motion `effects.setParam`; face-follow keyframes from `face_tracker` with `effects.addKeyframe` | `effects.addKeyframe` card-documented |
| Captions | `subtitle_gen` SRT in programme time → `captions.import`, burned on export (`burnCaptions`) or sidecar | live-verified (burn not yet exercised end to end) |
| Word-by-word animated captions | **Blocked natively.** Accept FilmCraft caption styling, or author caption plates in EffectCraft/AniCraft and place them on V2 | blocked |
| Green / blue screen | EffectCraft Keylight (or `bg_remove` mattes) → keyed speaker on V2 over a background on V1 | keying card-documented; layering live-verified |
| Speech cleanup | SoundCraft `audiosuite.process` | card-documented |
| Music, ducking, levels | FilmCraft `clip.audioGain`, `sequence.applyAudioTransition`, `essentialSound.generateDucking`; or a SoundCraft `bounce_mix` (normalize, reports LUFS and true peak) with `audio_mix_owner: soundcraft` | FilmCraft live-verified; SoundCraft card-documented |
| Colour, skin | FilmCraft `effects.list` → `effects.apply` / `effects.setParam` (colour, blur, sharpen effects read live); `lumetri.exportCube` saves the grade; restoration stays local `face_restore` | card-documented |
| Eye retouch | **Blocked natively.** The user supplies retouched plates | blocked |
| B-roll inserts, lower thirds, stat cards | Files placed on V2 (`timeline.place`) + `effects.setParam` position/opacity | live-verified |
| End card | `title` cut → `graphics.newText`; a standalone 1080×1920 card is its own `file.newSequence` | live-verified |
| File size, codec | `export_overrides` on `file.exportMedia` (`crf`, `format`, …) | live-verified |

FFmpeg/ffprobe stay inspection-only (`audio_probe`, `visual_qa`, `audio_energy`, `frame_sampler`). They never cut, mix, burn captions or encode the deliverable.

## Process

### Step 0: Pre-compose checks

Fix problems here, where they are cheap, not after an export.

1. **Captions match the cut.** `subtitles.source` must be the programme-time SRT the edit stage generated after the cut list was final, with the approved corrections (proper nouns, brand and product names, jargon, numbers split by ASR such as "4 -5" → "4-5"). Words with ASR probability < 0.7 were reviewed by the user. If the SRT is in source time or predates the last cut change, send it back to edit.
2. **Dead air.** Sum the remaining gaps > 0.5 s in programme time (from the remapped transcript). More than 5 s in total: send back to edit with the spans.
3. **Plates exist.** Every file the edit references (keyed speaker, background, overlays, B-roll, speech spans or SoundCraft mix) is on disk and registered with its SHA-256 in `src/storytold_video/state/production_state.py`.
4. **Audio route is decided** (Step 2).
5. Delivery promise and slideshow risk are checked by `plan` itself; it blocks instead of degrading.

### Step 1: Make the plates FilmCraft cannot make (only what the edit needs)

Each step writes a file that the edit references; register it before planning.

- **Keyed speaker (green/blue screen):** EffectCraft composition on the footage with the Keylight effect (`set_property`; sample the screen colour, then spill suppression and edge softness), rendered with `renderQueue.*` to a format that keeps alpha (read the options live). When the screen is uneven or the key chatters, local `bg_remove` (`u2net_human_seg`) gives per-frame mattes instead. Look at three frames with motion (hair, hands, fast gestures) before accepting. The background is an EffectCraft animated loop (atelier) or a supplied plate; a flat solid colour reads cheap.
- **Speech cleanup:** SoundCraft `audiosuite.process` (noise reduction, EQ, gentle compression; read the processors live). Keep it subtle: over-processing sounds underwater or pumps.
- **Face restoration** (soft webcam footage): local `face_restore` (`model_download` approval if its weights are not cached). Compare before and after; skip it if skin turns plastic.
- **Eye retouch:** blocked natively. Do not fake it with a global brightness lift; ask for retouched plates or drop it.
- **Animated caption plates** (atelier only): EffectCraft or AniCraft renders with alpha, timed to the programme-time word list.

### Step 2: Choose the audio route

`audio.source_audio` decides the footage's own audio on V1: `auto` (default) keeps it unless the edit has narration segments or a SoundCraft mix, which replace it; `keep` and `mute` force either way. Music and sound effects alone never mute the speaker.

- **A. Speech only, FilmCraft (default):** no `audio` block. Each V1 cut carries its own speech, and `speed` moves audio with picture. Right for jump-cut social edits without music.
- **B. Speech + music in FilmCraft:** keep the footage audio (`source_audio` `auto` or `keep`) and add `audio.music` (`volume` around 0.15–0.20, fades, `ducking`), which becomes `clip.audioGain`, `sequence.applyAudioTransition` and `essentialSound.generateDucking`. Cleaned speech instead of the camera track: bounce one file per kept span from the SoundCraft source session (`bounce_mix` with `start`/`end`, `assets/audio/speech/<cut_id>.wav`) and list them as `audio.narration.segments[]` at each cut's programme start (the footage audio is then muted; not with `speed` ≠ 1, since the span files are 1×).
- **C. SoundCraft owns the mix** (`audio_mix_owner: "soundcraft"`): the same span files are imported at their programme times (`import_audio` with `at`), music on its own track (`mix.volume`), music only under the sections that want it, then `bounce_mix` with `normalize`, which reports LUFS and true peak. `audio_probe` must show the programme length. Pass the file as `audio_mix_path`. Use it when the loudness target must be measured.

Targets: speech -16 LUFS integrated (-14 LUFS is fine for Shorts/Reels/TikTok), true peak at or below -1 dBTP, music bed around 0.15–0.20 volume under speech with ducking on.

### Step 3: Plan

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<id>",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "asset_manifest": "projects/<id>/artifacts/asset_manifest.json", "profile": "instagram_reels",
    "inventory": "projects/<id>/state/capability_inventory.json"})
```

Use the brief's platform for `profile` (`youtube_landscape`, `youtube_shorts`, `instagram_reels`, `instagram_feed`, `tiktok`, `linkedin`, …). For route C add `"audio_mix_owner": "soundcraft"` and `"audio_mix_path"`. The result is `renders/native_composition_plan.json`: ordered FilmCraft calls with integer-frame timing, `$media`/`$clip` refs, the commands it needs and spot frames. Blockers (missing media, a source range longer than the file, an unsupported transition, a delivery-promise violation, slideshow risk "fail", no `renderer_family`) come back instead of a degraded plan: fix the edit, not the gate.

### Step 4: Preflight

```python
video_compose.execute({"operation": "preflight", "plan": "projects/<id>/renders/native_composition_plan.json",
    "inventory": "projects/<id>/state/capability_inventory.json"})
```

Refresh the inventory first (it goes stale after 2 hours). FilmCraft must be eligible and every required command must be in its live `command_list`; SoundCraft too for route C. A card-documented id missing from the live list is a blocker, never a guess. A fix (register, launch) is a proposal the user approves.

### Step 5: Execute the plan through FilmCraft (host)

Follow the plan's steps in order and record each result verbatim; track every call as an attempt in `src/storytold_video/state/production_state.py`. An interrupted call is `unknown` until reconciled from evidence (`sequence_inspect`, the file and its hash, `jobs.list`).

- After `file.newSequence`, `sequence_inspect` must show the planned size and frame rate (1080×1920 for Reels/Shorts/TikTok).
- **Reframe and punch-ins** happen at the plan's motion steps. Read the parameter names live (`sequence_inspect`; on 0.20.1 the `motion` effect has `position`, `scale`, `rotation`, `anchor`). A speaker who barely moves (`animation: "reframe"`) gets the same position and scale at both keyframes the step sets. A moving speaker (`"face_follow"`) gets face-follow keyframes from `face_tracker` data: smooth it (moving average over about 3 s), keep at most one keyframe per 0.5–1 s, and only move when the face drifts more than about 5% of the frame. `effects.addKeyframe` toggles (`added: false` means it removed the keyframe that was there) and refuses values outside the parameter's range. Keep the eyes in the upper third with headroom; never crop the chin or forehead mid-sentence. Alternate 100% and 110–120% scale on consecutive jump cuts to hide the jump; on a 9:16 crop of 1080p footage stay at or below 1.1× extra, then check sharpness on `render_frame`.
- **Colour and skin** are not plan steps: if approved, add them after the V1 placements and before `file.saveAs`, as extra host edits recorded like the rest. Find the colour effect with `effects.list`, `effects.apply` it, then `effects.setParam`: exposure and white balance before any look, the same values on every clip from the same camera. Skin softening only where it shows, kept subtle. The face-follow keyframes above are extra edits of the same kind. Run `sequence_inspect` again afterwards.
- **Captions:** `captions.import` of the programme-time SRT. On a `render_frame` they sit in the lower third, below the chin and clear of the bottom band where platform UI sits on vertical feeds; never in the centre or upper half. If FilmCraft's caption options cannot place or size them readably (read them live), say so and offer caption plates (atelier) instead of shipping captions on the face.
- Then `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true` (`offlineMedia` must be `[]`) → `file.open` + `sequence_inspect` + `media.findMissing` → `render_frame` at the plan's spot frames. Look at them.

### Step 6: Verify

```python
video_compose.execute({"operation": "verify", "project_dir": "projects/<id>",
    "plan": "projects/<id>/renders/native_composition_plan.json",
    "receipts": "projects/<id>/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json"})
```

There is no proposal packet on this pipeline: the runtime-swap check reads `edit_decisions.metadata.proposal_render_runtime` (`"native"`, written by the edit stage). Receipts: `pre_export_missing`, `export_result`, `reopen_sequence`, `reopen_missing`, `spot_frames`, `project_sha256`. Offline media in the export is FAILED even if the job "succeeded"; a finished job or a non-empty file is never proof. Only `verified` may be reported as a finished export, and it is not a quality approval. `verify` writes `final_review.json` and `render_report.json`.

### Step 7: Post-render review

Look at frames from the export at the hook, a jump-cut cluster, every overlay and B-roll insert, a reframe move, and the end card:
```
visual_qa.execute({
    "operation": "review",
    "input_path": "<project>/renders/final.mp4",
    "timestamps": [1.0, 10.0, 25.0, 50.0, 100.0, 170.0],
})
```
Read each frame: captions at the bottom and off the face; face framed after the reframe; punch-ins sharp; overlays on time and inside the safe zone; no green fringe or matte chatter; end card readable.

Probe the file against the profile:
```
visual_qa.execute({
    "operation": "probe",
    "input_path": "<project>/renders/final.mp4",
    "expected": {"width": 1080, "height": 1920, "has_audio": True, "pixel_format": "yuv420p"},
})
```

And listen: speech must sit clearly above music.
```
visual_qa.execute({
    "operation": "audio_levels",
    "input_path": "<project>/renders/final.mp4",
    "timestamps": [5.0, 50.0, 170.0],
})
```
For route C the bounce reports measured loudness; for A and B, `audio_energy` on the export gives the loudness profile per second.

**File size targets:**

| Platform | Max Duration | Target Size |
|----------|-------------|-------------|
| Instagram Reels | 90s | < 50 MB |
| TikTok | 10 min | < 100 MB |
| YouTube Shorts | 60s | < 40 MB |
| YouTube | unlimited | < 25 MB/min |

Over target (a 66-second Reel at 76 MB is not acceptable; aim under 30 MB): re-run `plan` with `export_overrides` such as `{"crf": 26}` and export again through FilmCraft. Never re-encode the deliverable with FFmpeg.

### Step 8: Self-Evaluate

| Criterion | Question |
|-----------|----------|
| **Verification** | Is `verify` status `verified`, with no offline media and a reopened project matching the plan? |
| **Quality** | Are colour and skin corrections natural, not over-processed? |
| **Framing** | If reframed: is the face kept in frame and well placed? Nothing important cropped? Punch-ins sharp? |
| **Audio** | Is speech clear and at the loudness target? Music only where intended, ducked under speech? |
| **Subtitles** | Are captions at the bottom, readable, in sync (±0.3 s) and off the face? |
| **Cuts** | Do jump cuts land between words, with no clipped consonants or breaths cut mid-way? |
| **Transitions and cards** | Are transitions clean and the right type? Are end and showcase cards readable? |

### Step 9: Submit

Validate the render_report (written by `verify`) and the final review against their schemas and persist via checkpoint. Report the export path, the saved FilmCraft project, the verification status and anything blocked or skipped (eye retouch, animated captions) in plain words.
