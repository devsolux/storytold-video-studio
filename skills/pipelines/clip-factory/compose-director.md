# Compose Director - Clip Factory Pipeline

## When To Use

Assemble and export each clip and platform variant independently through FilmCraft. The important behaviors here are consistency, batch resilience, and clear reporting of partial failures.

## Runtime: Native Only

`edit_decisions.render_runtime` is `"native"` for every clip: FilmCraft owns each clip's editable timeline and export; captions, cards, keyframe data and mixes arrive as files.

- Any other value — `native` is the only value the schema accepts. Stop and surface it; never route silently.
- `renderer_family` and `composition_mode` come from the brief unchanged for the whole batch.
- Animated word-by-word captions are blocked natively: FilmCraft imports and burns the caption file with its own styling. Caption plates authored in EffectCraft/AniCraft are the only alternative, and only if approved at idea.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json` | Artifact validation |
| Prior artifacts | per-job `edit_decisions`, `state.artifacts["assets"]["asset_manifest"]`, `state.artifacts["idea"]["brief"]` | Clip edits, assets, job list |
| Tools | `video_compose` (`preflight`, `plan`, `verify`), `face_tracker` data from assets | Planning, verification, reframe input |
| Native apps | FilmCraft (required); SoundCraft (when it owns the clip mixes) | Executed through the host's direct connections |
| Skill | `skills/native/filmcraft-composition.md` | The compose loop in full |
| Media profiles | `src/storytold_video/native/media_profiles.py` | Platform targets |

## Process

### 1. Treat Each Output As Its Own Job

One clip across three platforms is three jobs, each its own edit, plan, FilmCraft project and export. `plan` writes fixed file names under `project_dir` (the plan, then `native_export_verification.json`, `final_review.json`, `render_report.json`) and names the FilmCraft project after that folder, so every job gets its own folder — `projects/<id>/outputs/<rank>-<clip_id>-<platform>/` with its `edit_decisions.json` — its own `profile` and `export_name`. Keep media paths in the asset manifest absolute: relative paths resolve against `project_dir`.

### 2. Run The Native Loop Per Job

1. **Plan** — `video_compose` `plan` runs the creative gates (delivery promise, slideshow risk, a locked `renderer_family`) and writes the job's `renders/native_composition_plan.json`: ordered FilmCraft calls at exact integer frames, `$media`/`$clip` refs, required commands, and blockers instead of a degraded plan (a clip range longer than the source, missing caption file). Fix the edit, not the gate.
2. **Preflight** — `video_compose` `preflight` with the plan and a fresh inventory: FilmCraft eligible and every required command in its live `command_list` (SoundCraft too when it owns the mix). Re-plan if FilmCraft changed since planning.
3. **Execute** — the host runs the steps in order through its own FilmCraft connection: `media_import` (bind `$media` in path order), `command_run` for `file.newSequence`, `timeline.place`, `effects.setParam`, `graphics.newText`, `clip.audioGain`, `captions.import` (bind `$clip`); `sequence_inspect` after the new sequence; then `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true` → `file.open` + `sequence_inspect` + `media.findMissing` → `render_frame` at the `spot_frames`. Record every result verbatim in the job's `renders/filmcraft_receipts.json` and each step as an attempt in `src/storytold_video/state/production_state.py`; an interrupted call is `unknown` until reconciled from the file, its hash or `jobs.list`.
4. **Verify** — `video_compose` `verify`: deterministic gates, `final_review.json`, `render_report.json`. A non-empty `offlineMedia` means the export **failed**, whatever the job status said. Only `verified` counts as finished.

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<id>/outputs/01-hook-tiktok",
    "edit_decisions": "projects/<id>/outputs/01-hook-tiktok/edit_decisions.json",
    "asset_manifest": "projects/<id>/artifacts/asset_manifest.json",
    "profile": "tiktok", "export_name": "01-hook-tiktok.mp4"})
video_compose.execute({"operation": "preflight",
    "plan": "projects/<id>/outputs/01-hook-tiktok/renders/native_composition_plan.json",
    "inventory": "projects/<id>/state/capability_inventory.json"})
# the host executes the plan steps through FilmCraft and saves the receipts
video_compose.execute({"operation": "verify", "project_dir": "projects/<id>/outputs/01-hook-tiktok",
    "plan": "projects/<id>/outputs/01-hook-tiktok/renders/native_composition_plan.json",
    "receipts": "projects/<id>/outputs/01-hook-tiktok/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<id>/outputs/01-hook-tiktok/edit_decisions.json"})
```

### 3. Reframe With Face Tracking

For a 9:16 or 1:1 job the profile makes the sequence the target size and the source sits on V1. The cut carries a non-static `transform.animation` (for example `"face_follow"`) so `plan` emits a motion keyframe step with a `resolve`:

- read the motion effect's parameter names and ranges for that clip with `sequence_inspect` (never guess a name);
- convert the job's `face_tracker` output (normalized `bbox` 0–1 at source `timestamp_seconds`) to clip time (minus the cut's `in_seconds`, divided by its speed) and to position/scale values on the sequence's frame grid, smoothed — hold the frame while the face moves a little, ease when it moves a lot;
- write them with `effects.setParam` keyframes or `effects.addKeyframe` (card-documented, needs live confirmation; it toggles — `{added: false}` means it removed an existing keyframe);
- record each call verbatim and look at `render_frame` at several keyframe times before export.

If tracking loses the subject or the vertical crop cuts off what matters, stop the job and take the scene plan's safer aspect ratio — do not ship a broken vertical.

### 4. Reuse What Can Be Shared

- one batch caption style (FilmCraft caption styling, the same for every job),
- one hook-title spec (`graphics.newText` font and size from the batch template),
- shared overlay files (brand frame, watermark, lower third PNGs),
- one loudness target: SoundCraft bounces with `normalize` per clip (it reports LUFS and true peak) or matched `clip.audioGain` levels,
- shared grading if the source needs it (FilmCraft colour effect from `effects.list`, card-documented, needs live confirmation).

The planner keeps the source clip's own audio only when the edit has no narration, music, sfx or SoundCraft mix; a cleaned SoundCraft bounce replaces it.

### 5. Batch Order And Approvals

- Run the hero clip first, end to end, and show it; the batch waits for the user's approval of that export.
- Jobs run one after another over the host's single FilmCraft connection; say how many remain.
- A paid or consequential step that was not in the approved plan needs its own approval before it runs.

### 6. Fail Softly

If one job fails (`plan` blockers, a missing command, a failed `verify` gate):

- log it in `failed_jobs` with the gate or blocker,
- continue the rest of the batch,
- never report a failed or `unknown` job as delivered.

### 7. Verify Every Output

Per job, beyond the `verify` gates:

- correct duration and aspect ratio for its platform,
- no black opening frame (spot frame 0),
- hook appears on time,
- captions render where the safe zone says,
- audio is present and consistent with the rest of the batch.

### 8. Use Render Report Metadata

The stage's `render_report` lists every verified export in `outputs[]`. Recommended metadata keys:

- `job_index` (per job: folder, profile, export path, verification status, render_report path)
- `failed_jobs`
- `shared_intermediates`
- `platform_groupings`

## Common Pitfalls

- Starting the batch before the hero clip's export is approved.
- Treating a failed clip as a reason to stop the batch.
- Letting one platform variant quietly use the wrong framing or caption zone.
- Planning several jobs into the same folder, so each plan overwrites the last.
