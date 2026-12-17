# Compose Director - Animation Pipeline

## When To Use

Assemble and export the animation with an emphasis on text sharpness, timing integrity, and consistent output cadence. FilmCraft owns the editable timeline and the final export; every motion plate, vector animation, still and audio file was made upstream and arrives here as a finished file. This stage plans the FilmCraft calls, has the host execute them, verifies the export from evidence, and performs the post-render self-review.

## Runtime Routing (MANDATORY first step)

Read `edit_decisions.render_runtime`. It was locked at proposal and MUST NOT be changed silently.

- **`render_runtime: "native"`** — the only runtime. Follow the loop below and `skills/native/filmcraft-composition.md`.
- **Any other value** — `native` is the only value the schema accepts. Stop and surface it; never route silently.
- **FilmCraft not eligible** — do NOT improvise another assembly path. Surface the blocker per `docs/AGENT_GUIDE.md` → "Escalate Blockers Explicitly" with the fix `native_app_status` proposes, and wait.

`final_review.checks.promise_preservation.render_runtime_used` must equal the runtime that actually ran (`native`). Pass `proposal_packet` to `verify` so a runtime swap between proposal and edit is detected instead of skipped.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json`, `final_review.schema.json` | Artifact validation |
| Prior artifacts | `edit_decisions`, `asset_manifest`, `scene_plan`, `proposal_packet` | Timing plan, files, scene intent, locked promise |
| Tools | `video_compose` (`preflight`, `plan`, `verify`) | Native plan and verification |
| Tools | `frame_sampler`, `visual_qa`, `audio_probe` | Self-review evidence (inspection only) |
| Native | FilmCraft (SoundCraft too when `audio_mix_owner: soundcraft`) | Timeline and export, executed by the host |
| Skill | `skills/native/filmcraft-composition.md`, `skills/native/apps/filmcraft.md` | The compose loop and the app card |
| Playbook | Active style playbook | Render consistency |

## Process

### 1. Confirm Every Input Is a Finished, Verified File

FilmCraft never opens another app's document. Before planning, check that every cut, overlay and audio entry in `edit_decisions` points at a file under `projects/<id>/assets/` that is registered with its SHA-256 in `src/storytold_video/state/production_state.py`:

- EffectCraft motion plates and AniCraft animations are exported movie files (a PNG sequence from AniCraft is imported into EffectCraft with `file.import` `sequence: true` and rendered back to a movie). Their frame rate, duration and alpha expectations were verified when they were made.
- Charts, diagrams and code cards are VectorCraft SVG/PNG exports; graded stills are LightCraft exports.
- A SoundCraft mix, if it owns the mix, is one bounced file with its measured loudness.

A missing or unregistered file goes back to the asset director — never to a placeholder.

### 2. Plan

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<id>",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "asset_manifest": "projects/<id>/artifacts/asset_manifest.json", "profile": "youtube_landscape"})
```

Add `"scene_plan"` (the scenes array) so the slideshow-risk score uses the real scene intent, and `"audio_mix_owner": "soundcraft"` with `"audio_mix_path"` when SoundCraft owns the mix. `plan` runs the pre-compose creative gates — the delivery promise against the cut list, `renderer_family` present, slideshow risk — and returns blockers instead of a degraded plan: missing media, source ranges longer than the file, transitions FilmCraft has no match for. Fix the edit or the assets, not the gate. The result is `renders/native_composition_plan.json`: ordered FilmCraft calls with exact integer-frame timing.

### 3. Preflight

```python
video_compose.execute({"operation": "preflight", "plan": "projects/<id>/renders/native_composition_plan.json",
    "inventory": "projects/<id>/state/capability_inventory.json"})
```

Refresh the capability inventory first (it goes stale after 2 hours). FilmCraft must be eligible and every required command must be in its live `command_list`; a missing command is a blocker, never a guess.

### 4. Execute Through FilmCraft (host)

You are the single invocation owner of the FilmCraft connection. Execute the plan's steps in order, exactly as `skills/native/filmcraft-composition.md` describes:

- `media_import` once, bind `$media` refs in path order; `command_run` each step (`file.newSequence`, `timeline.place`, `sequence.applyVideoTransition`, `graphics.newText`, `clip.audioGain`, `essentialSound.generateDucking`, `captions.import`, `effects.setParam` …), binding `$clip` refs from what `timeline.place` returns.
- Steps marked `resolve` need a live lookup first: `sequence_inspect` for motion parameter names (the camera moves on stills), `effects.list` for a non-dissolve transition. No match → stop and report; do not substitute.
- After `file.newSequence`, `sequence_inspect` must show the planned size and frame rate.
- Record every result verbatim; start and finish each attempt in `src/storytold_video/state/production_state.py`. An interrupted call is `unknown` until reconciled from evidence.
- Preview with `render_frame` before export. Then `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true` → `file.open` the saved project → `sequence_inspect` → `media.findMissing` → `render_frame` at the plan's `spot_frames`.

### 5. Verify

```python
video_compose.execute({"operation": "verify", "project_dir": "projects/<id>",
    "plan": "projects/<id>/renders/native_composition_plan.json",
    "receipts": "projects/<id>/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "proposal_packet": "projects/<id>/artifacts/proposal_packet.json"})
```

`verify` runs the deterministic gates, then the post-render self-review (`final_review`) and writes `render_report`. An export whose result lists `offlineMedia` **failed**, even though the job "succeeded" — MEDIA NOT FOUND slates were rendered. A finished job or a non-empty file is never proof. Only `verified` is reported as a finished export, and even then it is not a quality approval — step 7 is.

### 6. Preserve Motion Timing and Sharpness

Animation often fails on export through soft text, muddy thin lines, cramped mobile framing, or squeezed holds:

- Motion plates should already be at the sequence size and frame rate. Scaling a plate up in FilmCraft softens type and lines — re-render it at size in EffectCraft/AniCraft instead.
- In-scene stagger and holds live inside the motion files; the edit must place each plate for its full length. If `plan` shows a cut shorter than its plate's reveal, fix the edit.
- Keep export quality high enough for flat colour and thin strokes (`export_overrides` such as `crf`); compression banding in gradients and smeared line art are re-export causes.

### 7. Post-Render Self-Review (MANDATORY)

Look at the `render_frame` spot frames, and sample one frame from the middle of each scene of the exported file:

```python
frame_sampler.execute({"input_path": "projects/<id>/renders/final.mp4", "strategy": "timestamps",
    "timestamps": [2.5, 7.5, 12.5, 17.5], "output_dir": "projects/<id>/renders/review_frames"})
```

**Check each frame for:**
- [ ] Stills, plates and vector animation are visible (no black or empty frames, no MEDIA NOT FOUND slate)
- [ ] Atmosphere plates (particles, mist, light) are visible where planned
- [ ] Camera motion is evident on stills (framing differs from a static frame)
- [ ] Titles and overlays appear at the right moments with clean, sharp text
- [ ] Diagram lines and chart labels are crisp; mathematical notation is correct
- [ ] Color palette and typography hierarchy are consistent across scenes

**Also check the file** with `visual_qa` (`operation: "probe"` with `expected` width, height, duration and `has_audio`; `operation: "audio_levels"` at narration and music moments):
- Duration within ±5% of target?
- Resolution and frame rate match the profile?
- Audio stream present, narration audible over music?

**If issues are found:** identify the cause (a plate exported wrong, timing in the edit, a placement step) and fix it at that stage before presenting to the user.

### 8. Render Metadata

`render_report` comes from `verify`; add to its metadata where useful:

- `render_fps`
- `sharpness_checks`
- `safe_zone_checks`
- `variant_outputs`

## Common Pitfalls

- **Treating a finished export job as success** — check `offlineMedia`, `media.findMissing` and the reopened sequence; `verify` decides.
- **Handing FilmCraft a native document** — FilmCraft imports media files, never `.anicraft` or EffectCraft projects.
- **Guessing command ids or parameter names** — read them live (`command_list`, `sequence_inspect`, `effects.list`).
- **Assuming a batch of edits is atomic** — after any failure, `sequence_inspect` and re-plan from what is actually on the timeline.
- Soft or aliased text after export; compression choices that damage diagrams.
- Scene cadence changing between the planned frames and the export.
- **Not looking at frames** — a rendered video is not "done" until frames are visually inspected. Black frames, missing plates or invisible stills are not always obvious from file size alone.
- **Using FFmpeg to assemble, overlay, mix or re-encode** — it is for inspection only here.
