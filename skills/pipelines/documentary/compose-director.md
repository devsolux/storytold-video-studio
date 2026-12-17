# Compose Director - Documentary Pipeline

## When To Use

The timeline exists. Every cut has an in/out, transitions are
chosen, the music bed is locked. You now assemble the piece in
FilmCraft and apply the register-smoothing pass (uniform framing +
one grade + one mix) that makes a mixed-era corpus feel like one film.

The output is a verified FilmCraft export, the saved FilmCraft project
it was made from, and the `render_report` + `final_review` artifacts.

Read `skills/native/filmcraft-composition.md` first: it is the compose
loop this skill specialises.

## Runtime Routing (HARD CONSTRAINT)

`render_runtime` is `"native"`. FilmCraft owns the editable timeline,
the grade and the final export. EffectCraft or VectorCraft render the
end-tag file, SoundCraft may own the mix (a bounced file), and FilmCraft
places those files. There is no second runtime and no engine fallback.

- `edit_decisions.render_runtime` must be `native` and match
  `brief.metadata.render_runtime` (this pipeline locks it at the idea
  stage; the edit copies it into `metadata.proposal_render_runtime` so
  the final review's runtime-swap check runs without a proposal packet).
  A mismatch is a CRITICAL governance violation: stop and surface it.
- Any other value — `native` is the only value the schema accepts.
  Stop and surface it; never route silently.
- Never rewrite `render_runtime` to get past a gate.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json` | Artifact validation |
| Prior artifact | `edit_decisions` | Cuts, transitions, music, end-tag offset, grade hint |
| Prior artifact | `asset_manifest` | File paths, durations, provenance |
| Prior artifact | `brief` | Target platform, music plan, end-tag plan, mix owner, composition mode |
| Tool | `video_compose` (`preflight`, `plan`, `verify`) | Deterministic plan and export gates |
| Native app (required) | FilmCraft | Timeline, framing, grade, export |
| Native app (optional) | SoundCraft | Mix owner when the edit has a silence window or L-cuts |
| Native app (optional) | EffectCraft (atelier) or VectorCraft (templated) | End-tag file |
| Inspection | `audio_probe`, `frame_sampler`, `visual_qa` | Checks of intermediates and the export |
| Skill | `skills/native/cross-app-handoff.md` | Files, not native ids, cross between apps |

Command status: the FilmCraft ids the plan emits (`timeline.place`, `sequence.applyVideoTransition`,
`clip.audioGain`, `sequence.applyAudioTransition`,
`essentialSound.generateDucking`, `file.exportMedia`, …) are
live-verified. The colour route (`effects.apply`, `lumetri.exportCube`),
EffectCraft and SoundCraft ids are card-documented and need live
confirmation in `command_list` at preflight.

## Mental Model

Most pipelines treat compose as a boring export step. For a
thematic documentary it is a creative step: the last pass where grade
and mix reconcile footage from radically different sources into one
piece.

Three things must happen here that cannot happen earlier:

1. **Uniform aspect and letterbox.** Pexels 1920x1080, Prelinger
   640x480 4:3, NASA 1280x720 all need to land on one canvas.
2. **Uniform color grade.** One look across the whole timeline is
   what makes the 1962 home movie sit next to the 2023 kitchen
   without jumping out.
3. **Audio mix.** Music level, silence window, L-cut ambient
   carries, final fade — done in one pass with the timeline in hand.

## Process

### 0. Hard Requirement Check

Read `brief` and `edit_decisions.metadata` for any hard requirements.
If the brief said "no narration" and a narration track somehow
appeared in the edit, STOP and ask. Do not compose over a contract
violation.

Confirm `edit_decisions.renderer_family` is `documentary` and
`composition_mode` matches the brief. FilmCraft must be eligible
(`native_app_status` / `video_compose` `preflight`). If it is not, stop
and present the blocker with its fix proposal (docs/AGENT_GUIDE.md → "Fix
Proposal Protocol"). There is nothing to fall back to, and this
pipeline is footage-led — there is no generated-stills fallback.

### 1. Resolve The Canvas

Read `brief.target_platform`. This pipeline runs at 24 fps; the
media profiles in `video_compose` are 30 fps (except `cinematic`,
2560x1080), so pass an explicit `sequence`:

| Target | `sequence` | Framing |
|--------|------------|---------|
| `social_short` (Instagram/TikTok) | `{"width": 1080, "height": 1920, "fps": 24}` | Center-crop 16:9 sources (scale up to fill, centred) |
| `youtube` / `generic` | `{"width": 1920, "height": 1080, "fps": 24}` | None; optionally 2.35:1 bars for cinematic feel |
| `linkedin` | `{"width": 1920, "height": 1080, "fps": 24}` | None |

The plan places every clip at its own size; framing is a finishing
pass in step 6. Do NOT upconvert 24 -> 30.

### 2. Render The End-Tag File

Read `brief.metadata.end_tag_plan` (`text`, `palette`,
`duration_seconds`, `mode`). FilmCraft places files, so the tag is made
as a file before planning, at the sequence size and frame rate:

| Mode | Atelier | Templated |
|------|---------|-----------|
| `overlay` (default) | EffectCraft comp: text layer, letter-spaced bold weight, underline that draws on, opacity keyframes for fade-in / hold / fade-out (`get_comp`, `set_property`, `add_keyframe`, `render_frame` to look, `renderQueue.*` to render a movie **with an alpha channel**) | VectorCraft `add_text` + `draw_path` underline + `set_paint`, `export` a transparent PNG; fades become opacity keyframes on the V2 clip in FilmCraft (parameter read live with `sequence_inspect`) |
| `concat` | Same EffectCraft comp on the palette's opaque background, rendered as a movie | VectorCraft card (text on the palette background) exported as PNG |

Default rhythm for a 5.5s tag: 1.0s fade-in, 3.0s hold, 1.5s fade-out
(scale to `duration_seconds`). Palettes: `cool_offwhite_on_black`,
`warm_ivory_on_black`.

Before planning, check the file: a frame mid-hold shows the text
(`frame_sampler`); duration, size and rate match; for overlay mode the
stream carries alpha (an ffprobe `pix_fmt` such as `yuva444p…` or an
RGBA PNG — inspection only). A tag without alpha covers the footage
with black. Save it under `projects/<name>/assets/graphics/`, register
it in the asset manifest as `asset_end_tag` and in
`src/storytold_video/state/production_state.py` with its SHA-256. The edit already points at
it: overlay mode as an `overlays[]` entry starting at
`edit_decisions.end_tag.offset_seconds` (FilmCraft V2), concat mode as
the final cut.

If the app the approved mode needs is not eligible, stop: offer its
fix proposal or the other mode's app (a `composition_mode` change —
ask, then log it).

**End-tag is MANDATORY.** The ONLY way to skip it is an explicit user
opt-out recorded as `end_tag_plan: null` with an
`end_tag_opt_out_reason`. A skipped tag on a plan that has one is a
contract violation. Stop and surface before finalizing.

### 3. Settle The Mix (Music Is MANDATORY)

The edit already decided volumes, fades, silence window and L-cuts.
Execute them faithfully with the owner the brief recorded
(`brief.metadata.audio_mix_owner`) — one owner, never both:

- **FilmCraft owns** (no silence window, no L-cuts): the plan places the
  bed on an A track trimmed to the programme, sets `clip.audioGain` from
  `edit_decisions.audio.music.volume` (default 0.7), fades with
  `sequence.applyAudioTransition`, and ducks with
  `essentialSound.generateDucking` only when approved narration exists
  (`ducking: false` is this pipeline's default).
- **SoundCraft owns** (any `metadata.silence_window` or
  `metadata.l_cuts`; the plan cannot automate gain or carry a clip's
  own ambience under the next shot): build a session from the edit —
  bed at the edit volume with its fades; silence window = bed down to
  silence for the window, ramp back up with a 0.2s hold-off; L-cut
  carries = the outgoing clip's ambience under the incoming shot for
  `carry_seconds` at 0.5-0.7, under the music. Use `import_audio`,
  `mix.volume` and the gain/fade/edit commands the live `command_list`
  offers; `bounce_mix` with `normalize` at the sequence sample rate
  (it reports LUFS and true peak). Check the bounce with `audio_probe`
  (duration = programme, the window is silent), register it with its
  SHA-256, then plan with `audio_mix_owner: "soundcraft"` and
  `audio_mix_path`. If SoundCraft cannot read a clip's container,
  report it and ask before dropping that L-cut; never improvise a
  converter.
- SoundCraft not eligible: blocker. Options: its fix proposal
  (recommended), or a FilmCraft mix without the window/L-cuts (a
  creative change — ask).
- No narration unless explicitly present in `edit_decisions.audio.narration`.

**Music is MANDATORY.** If the edit has no music entry, check the brief:

- `brief.metadata.music_plan.source == "none"` with an `opt_out_reason` →
  the user explicitly opted out. Compose silent and note it in
  `render_report.warnings`.
- Anything else → STOP. This is a contract violation. Surface it to
  the user before composing. A silent export on a music-mandatory brief
  is the loudest failure mode in this pipeline.

Do NOT add ambient noise "to fill the gap".

### 4. Plan

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<name>",
    "edit_decisions": "projects/<name>/artifacts/edit_decisions.json",
    "asset_manifest": "projects/<name>/artifacts/asset_manifest.json",
    "sequence": {"width": 1920, "height": 1080, "fps": 24},
    "audio_mix_owner": "soundcraft",   # omit both mix keys when FilmCraft owns the mix
    "audio_mix_path": "projects/<name>/assets/audio/documentary_mix.wav",
    "export_overrides": {"crf": 18}})
video_compose.execute({"operation": "preflight",
    "plan": "projects/<name>/renders/native_composition_plan.json",
    "inventory": "projects/<name>/state/capability_inventory.json"})
# host executes the plan steps through FilmCraft (step 6), saving receipts
video_compose.execute({"operation": "verify", "project_dir": "projects/<name>",
    "plan": "projects/<name>/renders/native_composition_plan.json",
    "receipts": "projects/<name>/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<name>/artifacts/edit_decisions.json"})
```

`plan` writes `renders/native_composition_plan.json`: ordered FilmCraft
calls at exact integer frames, `$media`/`$clip` refs and the commands
it needs. It also runs the pre-compose creative gates (delivery promise,
slideshow risk, `renderer_family` present). Blockers come back instead
of a degraded plan — missing media, a source range longer than its
file, an unmatched transition. Fix the edit, not the gate.

### 5. Preflight

Refresh the capability inventory (it goes stale after 2 hours) and run
`preflight` with the plan: FilmCraft eligible and every
`required.commands` entry in the live `command_list`; SoundCraft too
when it owns the mix. Also confirm the finishing commands of step 6
(`effects.list`, `effects.apply`, `effects.setParam`,
`lumetri.exportCube`). A missing command is a blocker, never a guess.

### 6. Execute In FilmCraft

Run the plan through your own direct FilmCraft connection exactly as
`skills/native/filmcraft-composition.md` says: `media_import` once,
bind `$media` refs, `command_run` each step, bind `$clip` refs, resolve
`resolve` steps live (an act-break `fade_to_black` resolves to the
installed dip-to-black transition from `effects.list`; no match = stop
and report, do not substitute a dissolve). Record every result
verbatim and track each attempt in `src/storytold_video/state/production_state.py`.

Then the documentary finishing passes, after the last placement step
and before `file.saveAs`, with receipts recorded the same way:

**a. Framing.** Per V1 clip, following the cut's `transform` (crop,
scale, position) from the edit, motion `effects.setParam` (on 0.20.1
the `motion` effect has `position`, `scale`, `rotation`, `anchor`; read
them with `sequence_inspect`). Fill and centre for `social_short`;
centre 4:3 archive with bars rather than upscaling it. 2.35:1 bars go
on as one crop effect (found with `effects.list`) with the same values
on every clip — not as a V2 matte: the plan puts every overlay,
including the end tag, on V2, and overlapping overlays overwrite each
other.

**b. One grade, not per clip.** Read
`edit_decisions.metadata.grade_profile`:

| Profile | Look | Suits |
|---------|------|-------|
| `warm_film_100` | vintage film warmth, slight lift | elegiac, dreamlike |
| `cool_archive_60` | cool highlights, crushed blacks | urgent, wry |
| `neutral_doc_20` | barely-there neutral balance | reverent |
| `bleach_bypass_80` | desaturated, high contrast | wry, documentary-harsh |

Find the colour effect with `effects.list`, `effects.apply` it to every
V1 clip and `effects.setParam` the same values on each. Judge it with
`render_frame` on a modern and an archival shot. Save the look once
with `lumetri.exportCube` to `projects/<name>/renders/grade_<profile>.cube`
so it is reproducible. Unknown profile → `neutral_doc_20` plus a
warning. No auto-grading and no per-clip balancing — one look is the
whole point of the register-smoothing pass. If FilmCraft exposes no
colour effect, stop and report; never skip the grade silently.

**c. Bookend fades.** The plan applies transitions only between
adjacent cuts. The first cut's `fade_in` and the last cut's `fade_out`
are applied here: `sequence.applyVideoTransition` on the first clip's
`in` edge and the last clip's `out` edge, using the transition
`effects.list` returns (parameters as in the plan's own transition
steps). Look at frame 0 and the last frame.

**d. End-tag overlay.** `render_frame` at `offset + 2s`: the text sits
over footage, not over black. Black behind the text means the alpha
was lost — re-render the tag with alpha.

Then continue the plan: `file.saveAs` → `media.findMissing` (must be
empty) → `file.exportMedia` with `wait: true` → `file.open` →
`sequence_inspect` → `media.findMissing` → `render_frame` at the plan's
`spot_frames`. An interrupted call is `unknown` until reconciled from
evidence (`jobs.list`, the file and its hash).

Documentary spec: H.264, CRF 18 (`export_overrides`), 24 fps from the
sequence, the export's AAC audio; set other encoder fields only if the
live `file.exportMedia` schema lists them. If sources are 30 fps, let
the 24 fps sequence drop frames evenly — never enable frame blending or
interpolation; it looks awful on mixed-source footage.

### 7. Verify

Run `verify` (step 4 example) with the receipts: `pre_export_missing`,
`export_result`, `reopen_sequence`, `reopen_missing`, `spot_frames`,
`project_sha256`. An export whose result lists `offlineMedia` FAILED,
even though the job "succeeded". Only `verified` is a finished export,
and even that is not a quality approval. `verify` also writes
`final_review.json` and `render_report.json`.

Then the documentary checks (`frame_sampler`, `audio_probe`, `visual_qa`):

- **Duration.** Body (overlay mode) or body + tag (concat) within
  ±0.5s of the edit.
- **Resolution.** Matches the canvas.
- **Audio presence.** Music planned → an audio stream; silence planned
  → confirmed silent.
- **First and last frame.** The first frame fades in; the last is (or
  fades to) black, or is the end-tag card in concat mode.
- **Silence window.** The level drops at the window start.
- **End tag.** Overlay frame shows text over footage.

Record them in `render_report.verification_notes`.

### 8. Complete The Render Report

`verify` fills `outputs`, `render_runtime: "native"`, `native` (plan id,
project path and hash, export hash, gate status), `render_grammar` and
the gate notes. Add the documentary facts to `metadata`, re-validate
and checkpoint:

```json
{
  "metadata": {
    "pipeline": "documentary",
    "canvas": { "width": 1920, "height": 1080, "fps": 24 },
    "letterbox": "2.35:1",
    "grade_profile": "warm_film_100",
    "grade_cube": "projects/<name>/renders/grade_warm_film_100.cube",
    "audio_mix_owner": "soundcraft",
    "music_mixed": true,
    "end_tag_rendered": true,
    "end_tag_mode": "overlay",
    "end_tag_path": "projects/<name>/assets/graphics/end_tag.mov",
    "end_tag_offset_seconds": 84.5,
    "end_tag_text": "THE CITY KEEPS ITS OWN VIGIL."
  }
}
```

### 9. Quality Gate

- `verify` status is `verified` (no offline media, reopened project
  matches the plan).
- Duration within ±1s of `brief.duration_seconds` (body for overlay
  mode, body + tag for concat).
- Resolution matches the `target_platform` canvas.
- One grade on every V1 clip and its `.cube` saved (or a warning logged).
- **Music is present** unless `brief.metadata.music_plan.source == "none"` with an explicit opt-out reason.
- **End tag rendered and placed** unless `brief.metadata.end_tag_plan` is null with an explicit opt-out reason: text over footage in overlay mode; last frame is the card in concat mode.
- First and last frames verified; silence window (if any) verified.
- No narration unless brief-approved.
- `render_report.warnings` lists every substitution.
- `render_report.metadata.music_mixed = true` and `render_report.metadata.end_tag_rendered = true` (or explicit opt-out recorded).

## Common Pitfalls

- **Letting mixed-era clips go out un-graded.** The piece will look
  like a PowerPoint slideshow of internet clips. The grade is
  non-negotiable.
- **Upscaling to match the canvas instead of letterboxing.**
  Prelinger 640x480 upscaled to 1920x1080 looks pixelated and wrong.
  Center it with letterbox bars, or embrace the squared crop as a
  design choice.
- **Narration or ambient SFX added "to fill the gap".** Major
  change, needs user approval.
- **Per-clip color grading.** One look across the whole piece. Do
  not balance each clip individually — it takes 10x the time and
  makes the register LESS consistent, not more.
- **Composing outside FilmCraft.** FFmpeg is for inspection only
  (probing, frame sampling); never for concatenation, overlays, mixing
  or encoding the deliverable.
- **Overlapping V2 overlays.** Everything on V2 must be sequential;
  bake anything that has to stack into the tag file.
- **Overriding edit decisions at compose time.** If you find yourself
  adjusting volumes, fades, or trims in the plan, you're editing
  during compose. Go back to the edit stage, fix the decisions,
  re-emit the artifact, then re-plan.
- **Skipping verification.** An export that "succeeded" but is
  silent, fades wrong, clips the last hero frame or shows MEDIA NOT
  FOUND frames is worse than a failure. Open the file.

## When The Plan Or Export Fails

1. Classify the error per the Decision Communication Contract
   (auth / native app readiness / tool bug / plan quality).
2. Missing media: validate every asset_id → path resolution in the
   asset manifest. One missing file blocks the plan; `offlineMedia` in
   the export result fails it — relink or fix the path, then export
   again.
3. A container FilmCraft cannot import (Archive.org sometimes serves
   Matroska): send that slot back to the asset stage for another
   rendition of the same item. Do not transcode sources as a hidden
   step.
4. Timeout or lost connection during export: the attempt is
   `unknown`. Reconcile from `jobs.list` and the file's hash; cancel
   with `jobs.cancel` only if the user wants to stop.
5. Surface before any lower-fidelity path. This pipeline is
   footage-led; there is no generated-stills fallback.
