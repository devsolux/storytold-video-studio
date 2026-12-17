---
name: native-filmcraft
description: Use before calling `video_compose` in storytold-video. Points to the native FilmCraft composition loop (plan -> preflight -> host executes FilmCraft -> verify) and the adopted FilmCraft app card. FilmCraft owns the editable timeline and the final export; render_runtime is always "native".
---

# Native FilmCraft composition (Layer 3 pointer)

This pack is a pointer, not a second copy of the contract. Read these files, in this order, before
calling `video_compose`:

1. [`skills/native/filmcraft-composition.md`](../../../skills/native/filmcraft-composition.md) — the
   storytold-video loop: `video_compose` `plan` writes `renders/native_composition_plan.json`,
   `preflight` checks every required command against the live FilmCraft `command_list`, the host
   executes the steps through its own FilmCraft connection and records every result verbatim, and
   `verify` judges the receipts. Only `verified` may be reported as a finished export.
2. [`skills/native/apps/filmcraft.md`](../../../skills/native/apps/filmcraft.md) — the generated
   FilmCraft app card (command ids, parameters, ticks, known limits). Never edit it; when the live
   `command_list` disagrees with the card, the live list wins.
3. [`skills/native/safety.md`](../../../skills/native/safety.md) and
   [`skills/native/cross-app-handoff.md`](../../../skills/native/cross-app-handoff.md) — file
   handoff between apps (SoundCraft mix bounce, EffectCraft/VectorCraft/AniCraft renders) and the
   safety rules that apply to every native app.

## Rules that are easy to miss

- `edit_decisions.render_runtime` must be `"native"`, the only value the schema accepts.
  `video_compose` has exactly three operations: `preflight`, `plan` and `verify`.
- `renderer_family` is required by `plan`; the delivery promise and slideshow-risk checks run there.
  A blocker is fixed in the edit, never bypassed with a degraded plan.
- Media must be files on disk, registered with their SHA-256 before placement. FilmCraft does not
  create folders; `plan` creates `native/` and `renders/`.
- `offlineMedia` in the export result, or a non-empty `media.findMissing`, is a failed export.
- FFmpeg/ffprobe are for inspection and verification only, never composition.
