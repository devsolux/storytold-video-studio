# Live native end-to-end evidence (2026-12-16)

A minimal editable timeline built and exported through the host's direct FilmCraft connection
(FilmCraft 0.20.1, identified by binary SHA-256 against the Storytold-reviewed releases; older than the
v1.6.13 pin of 0.21.1). Test media: a 320x180 24 fps test pattern, a still card and a 3 s 48 kHz tone,
generated locally with ffmpeg. No paid service or model was used.

| File | What it is |
|---|---|
| [EDIT_DECISIONS.json](EDIT_DECISIONS.json) | Edit given to `video_compose plan` |
| [NATIVE_COMPOSITION_PLAN.json](NATIVE_COMPOSITION_PLAN.json) | Deterministic plan with exact ticks and ordered FilmCraft calls |
| [RECEIPTS.json](RECEIPTS.json) | Verbatim FilmCraft results. Export reported `offlineMedia: []` and 84 frames. Reopening reported `durationFrames: 84` and no missing media. |
| [NATIVE_EXPORT_VERIFICATION.json](NATIVE_EXPORT_VERIFICATION.json) | `video_compose verify` on the receipts and the real export. All gates passed. |
| [RENDER_REPORT.json](RENDER_REPORT.json), [FINAL_REVIEW.json](FINAL_REVIEW.json) | Artifacts written by `verify` |
| [NEGATIVE_OFFLINE_MEDIA_VERIFICATION.json](NEGATIVE_OFFLINE_MEDIA_VERIFICATION.json) | Synthetic check that adds one offline-media placeholder to the recorded receipts. The `export_result` gate failed. |

Calls made, in order: `media_import`, `file.newSequence`, `timeline.place` x3, `sequence.applyVideoTransition`
(cross_dissolve, 12 frames), `sequence_inspect`, `file.saveAs`, `media.findMissing`, `file.exportMedia`
(`wait: true`), `file.open`, `doc_inspect`, `media.findMissing`, `render_frame`.

The plan as recorded here predates the source-range check: its narration span (3.5 s) is longer than the
3.0 s tone, which FilmCraft accepted by padding. Re-planning the archived edit with the current
planner returns `source_range`. The archived JSON retains the paths recorded during the run,
including the session scratch paths where FilmCraft saved the export and project.
