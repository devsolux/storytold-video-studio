# FilmCraft composition (storytold-video)

Hand-written storytold-video skill (not generated). Read with `skills/native/apps/filmcraft.md` (the
adopted app card), `skills/native/safety.md` and `skills/native/cross-app-handoff.md`.

FilmCraft owns the editable timeline and the final export. You (the host) drive it through your own
direct FilmCraft connection; Python plans the calls and judges the receipts. Nothing here is a
second orchestrator.

## Before planning

1. `native_app_status` / `video_compose` `preflight`: FilmCraft must be eligible (direct registration,
   reviewed binary, connected in this session). If SoundCraft will own the mix, it must be eligible too.
2. Record the live `command_list` of FilmCraft in the capability inventory (`native_commands`).
3. Media must be files on disk. Generated or downloaded assets get registered in
   `src/storytold_video/state/production_state.py` with their SHA-256 before they are placed.

## Plan, execute, verify

1. `video_compose` `plan` with the approved `edit_decisions` (`render_runtime: native`), the asset
   manifest and `sequence` (or a media `profile`). It writes `renders/native_composition_plan.json`
   and creates `native/` and `renders/` (FilmCraft does not create folders). Blockers come back
   instead of a degraded plan: fix the edit, not the gate.
2. `video_compose` `preflight` with `plan` and a fresh inventory: every `required.commands` entry must
   be in the live list. A command missing there is a blocker, never a guess.
3. Execute `steps` in order:
   - `media_import` once; bind `$media` refs (m1, m2, …) to the returned item ids **in path order**;
   - `command_run` each step; bind `$clip` refs to the clip ids `timeline.place` returns;
   - steps with `resolve` need a live lookup first (`sequence_inspect` for motion parameter names —
     on 0.20.1 the `motion` effect has `position`, `scale`, `rotation`, `anchor`; `effects.list` for a
     non-dissolve transition). If nothing matches, stop and report; do not substitute;
   - after `file.newSequence`, `sequence_inspect` must show the planned size and `frame_rate`;
   - record every result verbatim (start/finish attempts in production state; one owner per task).
4. `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true`.
5. `file.open` the saved project → `sequence_inspect` (durationFrames; record the whole result:
   per-track clip counts, when it has them, are compared with the plan) → `media.findMissing`.
6. `render_frame` at **every** one of the plan's `spot_frames` and look at them; record one
   `{frame or seconds, ok}` receipt per planned frame (a missing one leaves the gate pending).
7. `video_compose` `verify` with `receipts` = {pre_export_missing, export_result, reopen_sequence,
   reopen_missing, spot_frames, project_sha256}. Only `verified` may be reported as a finished export,
   and even then it is not a quality approval: anything else returns `success: false` and writes no
   `render_report` (the verification file still lists the failed and pending gates).

## What the planner applies, reports or refuses

- Applied: cuts on V1 (exact frames, `sourceIn`, speed), title cards (`cuts[].title`), dissolves and
  named transitions (resolved live), static `transform` scale/position (motion effect) and `crop`
  (a crop effect found with `effects.list`), animation keyframes, overlays on V2, narration, music
  (`start_seconds`, `source_in_seconds`, `end_seconds`, volume, fades, ducking), sfx, captions.
- Source audio: `audio.source_audio` `auto` keeps the footage audio under music/sfx and mutes it under
  narration segments or a SoundCraft mix; `keep`/`mute` override. Kept footage audio stays on A1
  (`audioTrack: "A1"`) and the mix, narration, music and sfx go on A2 and below, so nothing
  overwrites it.
- Reported in the plan's `unapplied` (and in `warnings`/the render report): caption styling FilmCraft
  does not take (font, colours, position, word-by-word/karaoke), `backgroundColor` on picture cuts,
  ducking thresholds, a music bed shorter than the programme. Show these to the user; they are not
  silently dropped.
- Refused (blockers): non-primary `layer` cuts (use `overlays[]`), `music.loop`, source ranges longer
  than the file, any `render_runtime` other than `native`.

What each capability uses beyond FilmCraft, and what has no native route yet (with the alternative),
is in `docs/CAPABILITY_MATRIX.md`.

## Failure semantics

- `offlineMedia` non-empty in the export result = MEDIA NOT FOUND placeholders were rendered: failed.
- A lost connection or timeout during export = `unknown`: reconcile from the file on disk and its hash
  or `jobs.list`; cancel with `jobs.cancel` if it is still running and the user wants to stop.
- Do not assume a batch of edits is atomic: after any failure, `sequence_inspect` and re-plan from what
  is actually on the timeline.
- Never call `tts.downloadVoices` or `transcript.downloadModel` without a `native_download` approval.

## Evidence

First live end-to-end run: FilmCraft 0.20.1 (verified by binary hash; older than the 0.21.1 pin),
2026-12-16 — `docs/evidence/native-e2e-20261216/` (plan, verbatim receipts, verification, render
report, final review). It also produced two planner fixes: folder creation, and blocking source ranges
longer than the media (FilmCraft pads instead of failing).
