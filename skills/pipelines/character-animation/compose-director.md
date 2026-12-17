# Compose Director - Character Animation Pipeline

## Goal

Animate the approved character shots, assemble and export them, and prove both were reviewed.

## Runtime Routing

First read `edit_decisions.render_runtime`. It must be `"native"` and match the runtime locked in
proposal: AniCraft (or EffectCraft) renders the character shots to files, FilmCraft owns the
timeline and the final export.

- Any other value — `native` is the only value the schema accepts. Stop and surface it; never
  route silently.
- AniCraft (and EffectCraft) not eligible, or a needed command missing from its live list: stop and
  surface the blocker with the `native_app_status` fix. Do not fall back to stills or a slideshow.

## 1. Animate the Shots (AniCraft)

Read `skills/native/apps/anicraft.md` and the Layer 3 skills `character-rigging`,
`svg-character-animation`, `pose-library-design`.

1. Start with `anicraft_document`; open the project's saved `.anicraft` (from the sample or assets
   stage) or `file.new` at the sequence size and frame rate. Stage the character parts inside the
   app's read root and `file.import` them.
2. Build the rig from `rig_plan`: one layer or symbol per part, pivots where the plan puts
   them, layer order, bones where the plan uses them. Read the bone, tween, ease, camera and
   library command ids live with `anicraft_commands` — never guess.
3. Key the poses from `pose_library` at the times in `action_timeline`; add tweens and ease curves
   for anticipation, action, hold and settle; key mouth shapes from the dialogue timing; add camera
   moves from the scene plan.
4. Look at the frames that matter with `anicraft_render` (key poses, contact points, holds). Use
   EffectCraft (`render_frame` with `times` for a contact sheet) the same way for effects plates.
5. Save the `.anicraft`, then export one movie per scene at the sequence size and frame rate with
   `file.export_video` — after the user approved its ffmpeg child process. Without that approval,
   `file.export_png_sequence` into a new folder, import it into EffectCraft with `sequence: true`,
   and render a movie with `renderQueue.*`.
6. Verify each export: reopen the `.anicraft` and compare `anicraft_document` (stage size, fps,
   layer and keyframe counts); check frame count, dimensions, frame rate and duration of the file
   and sample frames with `frame_sampler`. A result with `"left_out": true` or a `warning` drew a
   frame only in part — not a deliverable.
7. Copy the shots into `projects/<project-name>/assets/characters/<character-id>/renders/`,
   register each with its SHA-256 in `src/storytold_video/state/production_state.py`, and add them to the asset manifest
   under the asset ids the edit decisions name.

## 2. Character QA

Run `character_animation_reviewer` with the rig plan, pose library and action timeline, and
`preview_path` set to the exported shot (or the folder of review stills). `review_level` is
`static` (schemas and assets only), `preview` (rendered stills) or `final`. Its `preview_checked`
flag records the visual check of the rendered stills: set it true only after you actually looked at
the AniCraft/EffectCraft rendered stills; set `frame_samples_checked` after inspecting
`frame_sampler` frames of the exported file. `preview` needs `preview_checked`; `final` needs both.
Use `review_level: "final"` before delivery.

```python
character_animation_reviewer.execute({"rig_plan": rig_plan, "pose_library": pose_library,
    "action_timeline": action_timeline,
    "preview_path": "projects/<project-name>/assets/characters/hero/renders/s01.mp4",
    "review_level": "final", "preview_checked": True, "frame_samples_checked": True,
    "output_path": "projects/<project-name>/artifacts/character_qa_report.json"})
```

Check across the sampled frames: characters visible and on model, parts attached at their pivots
(no gaps or flipped limbs), poses readable, motion present (frames differ where action is timed),
holds held, mouth shapes changing with dialogue.

## 3. Assemble and Export (FilmCraft)

Follow the loop in `skills/native/filmcraft-composition.md`:

1. `video_compose` `plan` with the approved `edit_decisions`, the updated asset manifest and the
   media `profile` (add the scenes array as `scene_plan` for the slideshow-risk gate). Blockers —
   missing media, ranges longer than a shot, unsupported transitions — come back instead of a
   degraded plan.
2. `video_compose` `preflight` with the plan and a fresh capability inventory: FilmCraft eligible,
   every required command in its live `command_list` (SoundCraft too when it owns the mix).
3. The host executes the steps through its own FilmCraft connection (`media_import`, `command_run`
   for `file.newSequence`, `timeline.place`, `sequence.applyVideoTransition`, `clip.audioGain`,
   `essentialSound.generateDucking`, `captions.import`, …), records every result verbatim, previews
   with `render_frame`, then `file.saveAs`, `media.findMissing` (must be empty), `file.exportMedia`
   with `wait: true`, and reopens with `file.open` + `sequence_inspect`. Track each attempt in
   `src/storytold_video/state/production_state.py`; an interrupted call is `unknown` until reconciled from evidence.
4. `video_compose` `verify` with the receipts and the proposal packet: deterministic gates, the
   post-render self-review (`final_review`) and `render_report`. An export listing `offlineMedia`
   failed, whatever the job says. Only `verified` is reported as a finished export.

The deliverable path is `projects/<project-name>/renders/final.mp4`.

## Quality Bar

Do not present the output as complete when `character_qa_report.status` is `revise` or `fail`,
or when `verify` did not return `verified`. If a stage could not be checked (for example no app
could render review stills), say so and report the reduced confidence.
