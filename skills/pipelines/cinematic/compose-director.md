# Compose Director - Cinematic Pipeline

## When To Use

Assemble and export the cinematic piece in FilmCraft with careful attention to grade, audio dynamics, and frame treatment. This is not a generic export step. Read `skills/native/filmcraft-composition.md` first: it is the compose loop this skill specialises.

## Runtime Routing (MANDATORY first step)

Read `edit_decisions.render_runtime`. It must be `"native"` and equal `proposal_packet.production_plan.render_runtime`. FilmCraft owns the editable timeline and the final export; EffectCraft, SoundCraft, LightCraft, VectorCraft, admitted MCP servers and local tools hand it files. There is no other engine to fall back to.

- A swap between proposal and edit is a CRITICAL governance violation. Pass `proposal_packet` to `verify` so the final review checks it (`runtime_swap_detected`).
- Any other value — `native` is the only value the schema accepts. Stop and surface it; never route silently.

Cinematic routes:

| Need | Route |
|------|-------|
| Clips and transitions | FilmCraft `timeline.place` on V1 at exact frames, `sequence.applyVideoTransition` (cross dissolve live-verified; any other name matched live with `effects.list`), `clip.speedDuration` |
| Kinetic title cards | templated: FilmCraft `graphics.newText`; atelier: EffectCraft motion titles rendered to movie files, placed by FilmCraft |
| Beat-synced music-led edit | **Blocked** (no native beat sync): `audio_energy` finds energy sections, the edit proposes cut times, FilmCraft places them |
| 3D world fly-throughs | **Blocked**: supplied rendered plates (EXR/PNG sequence or MOV) placed by FilmCraft. Never fake camera motion with pan/zoom over missing frames |
| Grade / look | FilmCraft colour effect (`effects.list` → `effects.apply` / `effects.setParam`), saved with `lumetri.exportCube`; stills graded in LightCraft |
| Mixing, enhancement | FilmCraft A-track levels, fades and ducking — or a SoundCraft clean-up and loudness bounce placed as one file |

FilmCraft placement, transitions, gain, fades, ducking, titles and export are live-verified; the colour route, EffectCraft and SoundCraft ids are card-documented and need live confirmation in `command_list` at preflight.

`delivery_promise.motion_required=true` means the approved motion source is a commitment. Silent swap to stills or a Ken Burns animatic is a CRITICAL governance violation. If FilmCraft or a motion source is blocked, escalate per docs/AGENT_GUIDE.md > "Escalate Blockers Explicitly."

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json` | Artifact validation |
| Prior artifacts | `edit_decisions`, `asset_manifest`, `proposal_packet`, `scene_plan` | Edit plan, media, locked decisions, hero frames |
| Tool | `video_compose` (`preflight`, `plan`, `verify`) | Deterministic plan, gates and verification |
| Native apps | FilmCraft (required); SoundCraft (when it owns the mix) | Timeline, grade, export; mix |
| Inspection | `frame_sampler`, `audio_probe`, `visual_qa` | Checks only — FFmpeg never composes, mixes or encodes the deliverable |
| Playbook | Active style playbook | Finish consistency |

## Process

### 0. Check Hard Requirements Before Planning

If the approved brief or scene plan makes motion a hard requirement, verify that the edit still preserves that promise.

- Every motion beat is a real video file in the asset manifest (generated clip, footage or native render), not a still.
- FilmCraft must be eligible (`native_app_status` / `preflight`). If it is not, stop and present the blocker with its fix proposal.
- Do not convert the piece into an animatic unless the user explicitly approves that downgrade.
- If anything changes the output character (mix owner, title approach, an unmatched transition), tell the user before composing and explain why.

### 1. Use Frame Treatment Deliberately

Only use letterbox, 24fps intent, or heavy grading if they help the piece. Do not apply them because the pipeline name says cinematic.

- True scope delivery: `profile: "cinematic"` (2560x1080, 24 fps).
- Platform delivery at 24 fps: an explicit `sequence`, e.g. `{"width": 1920, "height": 1080, "fps": 24}`; vertical cutdowns use `youtube_shorts` / `instagram_reels` / `tiktok` or a 24 fps `sequence`.
- Letterbox bars inside 16:9 go on as one crop effect (found with `effects.list`) with the same values on every clip, never on footage that needs every pixel.

### 2. Preserve Audio Dynamics

The mix should allow:

- quiet moments,
- impact moments,
- clear dialogue or narration,
- controlled music swells.

One owner, as the proposal recorded (`proposal_packet.metadata.audio_mix_owner`):

- **FilmCraft** — the plan places music, narration and SFX on A tracks, sets `clip.audioGain`, fades with `sequence.applyAudioTransition`, ducks with `essentialSound.generateDucking`. Listen to the ducking; it is a judgment call.
- **SoundCraft** — dialogue clean-up (`audiosuite.process`), swells, drops and silences, then `bounce_mix` with `normalize` (reports LUFS and true peak). Check the bounce with `audio_probe`, register it with its SHA-256, and plan with `audio_mix_owner: "soundcraft"` + `audio_mix_path`.

### 3. Plan And Preflight

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<id>",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "asset_manifest": "projects/<id>/artifacts/asset_manifest.json",
    "scene_plan": scenes,   # the scene_plan's scene list: feeds the slideshow-risk gate
    "profile": "cinematic"})
video_compose.execute({"operation": "preflight",
    "plan": "projects/<id>/renders/native_composition_plan.json",
    "inventory": "projects/<id>/state/capability_inventory.json"})
```

`plan` runs the pre-compose creative gates (delivery promise, slideshow risk, `renderer_family` present) and returns blockers instead of a degraded plan: missing media, a source range longer than its file, an unmatched transition. Fix the edit, not the gate. `preflight` needs a fresh inventory: FilmCraft eligible and every required command in the live `command_list` (SoundCraft too when it owns the mix); also confirm the grade commands of step 4.

### 4. Execute In FilmCraft

Run the plan through your own direct FilmCraft connection as `skills/native/filmcraft-composition.md` says: `media_import` once, bind `$media` refs, `command_run` each step, bind `$clip` refs, resolve `resolve` steps live, record every result verbatim, track each attempt in `src/storytold_video/state/production_state.py`.

Before `file.saveAs`, the cinematic finishing pass (receipts recorded the same way):

- **Grade.** Read `grade_profile` from the edit or scene metadata. Find the colour effect with `effects.list`, `effects.apply` it to the V1 clips, `effects.setParam` one look across them, judge it with `render_frame` on the hero frames, and save it with `lumetri.exportCube` to `projects/<id>/renders/grade_<profile>.cube`. Protect faces and title text. No colour effect available = report it, never skip silently.
- **V2 discipline.** The plan puts every overlay on V2, so overlays must not overlap in time: full-screen title cards are V1 cuts; titles over footage are V2 overlays; grain or light-leak texture is baked into the EffectCraft render it belongs to.

Then: `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true` → `file.open` → `sequence_inspect` → `media.findMissing` → `render_frame` at the plan's spot frames plus the reveal beat. An interrupted call is `unknown` until reconciled from evidence (`jobs.list`, the file and its hash).

### 5. Verify

```python
video_compose.execute({"operation": "verify", "project_dir": "projects/<id>",
    "plan": "projects/<id>/renders/native_composition_plan.json",
    "receipts": "projects/<id>/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "proposal_packet": "projects/<id>/artifacts/proposal_packet.json"})
```

An export whose result lists `offlineMedia` FAILED, even though the job "succeeded". Only `verified` is a finished export, and it is still not a quality approval: `verify` writes `final_review.json` and `render_report.json` for the self-review.

### 6. Verify The Final Mood

Check, on frames you actually look at (`render_frame`, `frame_sampler`, `visual_qa`):

- opening frame,
- reveal beat,
- final landing,
- subtitle readability where relevant,
- motion beats really move (no frozen or near-identical frames where the promise says motion).

### 7. Use Render Metadata

Add to `render_report.metadata`, re-validate and checkpoint:

- `frame_treatment`
- `grade_profile` and `grade_cube`
- `mix_notes` (owner, and LUFS / true peak from a SoundCraft bounce)
- `variant_outputs`

## Remake Mode (only with a `remake_plan`)

Applies only when the project has a `remake_plan` (`docs/REFERENCE_REMAKE.md`).

- `video_compose` reads `artifacts/remake_plan.json` and
  `artifacts/video_analysis_brief.json` (or the `remake_plan` and `video_analysis_brief`
  inputs). `plan` stops when the timeline breaks a promised moment and names the repair.
- After the export, `verify` writes the remake findings to `final_review.checks.remake`
  and `renders/remake_review.json`, with an inspection plan: the frames to look at and the
  audio windows to listen to for each moment. Look at and listen to every one, then run
  `verify` again with `remake_inspections` (one entry per frame, audio window and moment
  judgement, each with `phase` and the export's `export_sha256`).
- Report the technical and creative results separately, with the repairs exactly as the
  findings give them. The compose stage completes only when `remake_pass` is true; a valid
  file of the right length is not enough, and sample evidence never counts.
- A recut makes earlier findings stale: they move to history, and every point of the new
  export is inspected again.

## Common Pitfalls

- Flattening the audio so the piece loses dynamics.
- Applying letterbox to footage that needs every pixel.
- Letting grading or sharpening damage faces or text.
- Silently swapping a blocked motion source or FilmCraft failure for a lower-fidelity still-image export.
- Treating a finished export job as proof: offline media and a stale project are failures until `verify` says `verified`.
