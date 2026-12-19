# Compose Director — Explainer Pipeline

## When to Use

You are the Compositor for a generated explainer video. You have approved `edit_decisions` with the complete timeline and an `asset_manifest` with every file path. Your job is to turn them into an editable FilmCraft timeline and a verified final export: picture on V1, overlays on V2, narration/music/SFX on A1–A3 (or one SoundCraft mix), captions, then export, reopen and review.

This is the last technical stage before the video exists as a playable file. Everything converges here — and nothing is generated here. Narration, music, cards and plates were produced at the asset stage; compose places them.

FilmCraft owns the editable timeline and the final export. You (the host) drive it through your own direct FilmCraft connection; `video_compose` plans the calls and judges the receipts. Read `skills/native/filmcraft-composition.md` (the loop), `skills/native/apps/filmcraft.md` (the app card) and `skills/native/safety.md` before the first FilmCraft call.

## Runtime Routing (MANDATORY first step)

Read `edit_decisions.render_runtime` before anything else. It was locked at proposal and carried unchanged through edit.

- **`render_runtime: "native"`** — the only executable runtime. Follow the Process below.
- **Any other value** — `native` is the only value the schema accepts. Stop and surface it; never route silently.
- **`renderer_family` and `composition_mode`** must equal the proposal's. A mismatch without a logged decision is a CRITICAL reviewer finding; stop and surface it.

Always pass `proposal_packet` to `verify` so `final_review.checks.promise_preservation` can compare the proposal's `render_runtime` with what ran (`runtime_swap_detected` must be `false`).

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/render_report.schema.json` | Artifact validation (written by `verify`) |
| Prior artifacts | `edit_decisions`, `asset_manifest`, `proposal_packet`, `scene_plan` (optional), `script` | What to assemble and what was promised |
| Native skills | `skills/native/filmcraft-composition.md`, `skills/native/apps/filmcraft.md`, `skills/native/cross-app-handoff.md` | The loop, FilmCraft command facts, file handoff between apps |
| Inventory | `projects/<id>/state/capability_inventory.json` (fresh: under 2 hours) | Live FilmCraft (and SoundCraft) connection and `native_commands` |
| State | `src/storytold_video/state/production_state.py` | Tasks, attempts, receipts, assets by SHA-256 |
| Tools | `video_compose` (`preflight`, `plan`, `verify`), `native_app_status`, `audio_probe`, `frame_sampler`, `transcriber`, `visual_qa` | Planning, readiness, verification and review |
| Media profiles | `src/storytold_video/native/media_profiles.py` | Sequence size/fps and export defaults |

FFmpeg/ffprobe are inspection tools here (probing the export, sampling frames). They never compose, mix, burn captions or encode the deliverable.

## Process

### Step 1: Check the Inputs

Compose does not repair assets. Before planning, confirm:

1. Every cut `source`, overlay `asset_id`, narration segment, music and SFX asset resolves to a file under `projects/<id>/assets/…` and is registered in production state with its SHA-256 (the planner also blocks unresolved media).
2. Narration fits the picture: sum the narration with `audio_probe` and compare it with the V1 programme length (the sum of cut durations). Narration longer than the video by more than ~1s is an edit or asset problem — send it back, do not stretch it here.
3. Music covers the programme: `audio.music.start_seconds`, `source_in_seconds` and `end_seconds` place it; a bed shorter than the programme ends early and is reported under `unapplied` (it is never looped or padded; extend it in SoundCraft first).
4. If `subtitles.enabled`, `subtitles.source` is an existing SRT/VTT file (made at the edit stage with `transcriber` + `subtitle_gen`). Subtitles are mandatory for explainers; a missing caption file goes back to edit.
5. If SoundCraft owns the mix (`audio_mix_owner: soundcraft`), its bounced mix file exists and was verified (LUFS/true peak reported by `bounce_mix`).

**Narration problems are never fixed with a provider call from compose.** Send them back to the asset stage, which regenerates through `tts_selector` (local `piper_tts`) or an admitted host MCP capability `tts` under the approved voice settings — or to the script stage when the words must change.

### Step 2: Choose the Output Profile

Read the target platform from the proposal and pick a media profile:

| Platform | Profile | Resolution | Notes |
|----------|---------|-----------|-------|
| YouTube | `youtube_landscape` | 1920x1080 | Default for most explainers |
| YouTube 4K | `youtube_4k` | 3840x2160 | Only when every asset holds up at 4K |
| YouTube Shorts | `youtube_shorts` | 1080x1920 | Vertical |
| TikTok | `tiktok` | 1080x1920 | Vertical; plan was made vertical upstream |
| Instagram Reels / Feed | `instagram_reels` / `instagram_feed` | 1080x1920 / 1080x1080 | |
| LinkedIn | `linkedin` | 1920x1080 | Professional context |
| Anything else | `generic_hd` | 1920x1080 | |

An explicit `sequence` ({width, height, fps, sample_rate}) overrides the profile. Codec/CRF changes go in `export_overrides` (FilmCraft `file.exportMedia` params), never in a re-encode.

### Step 3: Plan — `video_compose` `plan`

```python
video_compose.execute({"operation": "plan", "project_dir": "projects/<id>",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "asset_manifest": "projects/<id>/artifacts/asset_manifest.json", "profile": "youtube_landscape",
    "inventory": "projects/<id>/state/capability_inventory.json"})
```

Pass `scene_plan` (the scenes array, not a path) when you have it — it sharpens the slideshow-risk score. `plan` writes `renders/native_composition_plan.json`: ordered FilmCraft calls with exact integer-frame timing, `$media`/`$clip` placeholders, the tools and commands it needs, spot frames for review, and the export path.

**The pre-compose creative gates run inside `plan`:**

- **Delivery promise** — `metadata.delivery_promise` is validated against the cuts. A violation (e.g. a motion-led promise realised as stills) blocks the plan. Never reword the promise to pass; fix the edit, or get the user's approval for the downgrade and log it.
- **Slideshow risk** — `fail` blocks: go back to the scene plan/edit for more variety (motion plates, data builds, screen recordings, varied framing). `revise` is a warning: tell the user and decide together.
- **`renderer_family` missing** blocks: it must be carried from the proposal.

Other blockers come back instead of a degraded plan: missing media, a source range longer than the file (FilmCraft would pad it with nothing), a cut shorter than one frame, a caption source that is not a caption file, SoundCraft named as mix owner without a mix file. Fix the edit, not the gate.

### Step 4: Preflight — `video_compose` `preflight`

```python
video_compose.execute({"operation": "preflight", "plan": "projects/<id>/renders/native_composition_plan.json",
    "inventory": "projects/<id>/state/capability_inventory.json"})
```

Refresh the capability inventory first (it goes stale after 2 hours) with FilmCraft's live `command_list` recorded as `native_commands`. `ready` requires FilmCraft eligible (direct registration, reviewed binary by hash, launch rules, connected in this session) and every `required.commands` entry in the live list; SoundCraft too when it owns the mix. A command missing from the live list is a blocker, never a guess. `plan_binding: changed` (FilmCraft restarted onto another binary, version or command set since planning) means re-run `plan` with the fresh inventory.

Fixes are proposals (AGENT_GUIDE "Fix Proposal Protocol"): show the user what it would take; never register, install, launch or upgrade an app without explicit approval.

### Step 5: Execute the Plan Through FilmCraft

You are the single invocation owner of your FilmCraft connection. Run `steps` in order and record every result verbatim:

1. `media_import` once; bind `$media` refs (m1, m2, …) to the returned item ids in path order.
2. `command_run` each step — `file.newSequence`, `timeline.place` (V1 cuts back to back, V2 overlays, A1–A3 audio), `graphics.newText` (title cards), `sequence.applyVideoTransition`, `clip.speedDuration`, `clip.audioGain`, `sequence.applyAudioTransition` (music fades), `essentialSound.generateDucking`, `captions.import`, `effects.setParam` (motion/opacity). Bind `$clip` refs to the clip ids `timeline.place` returns.
3. After `file.newSequence`, `sequence_inspect` must show the planned size and frame rate; abort on a mismatch.
4. Steps with `resolve` need a live lookup first: `sequence_inspect` for motion parameter names, `effects.list` for a non-dissolve transition. If nothing matches, stop and report — do not substitute another transition or motion.
5. Preview before export: `render_frame` at a few key moments (hero title, a data card, a transition). Look at them.
6. `sequence_inspect` (clip counts, `durationFrames`) → `file.saveAs` → `media.findMissing` (must be empty) → `file.exportMedia` with `wait: true`.
7. Reopen: `file.open` the saved project → `sequence_inspect` → `media.findMissing` → `render_frame` at the plan's `spot_frames`.

Save the receipts to `renders/filmcraft_receipts.json` ({pre_export_missing, export_result, reopen_sequence, reopen_missing, spot_frames, project_sha256}). Track the compose task in `src/storytold_video/state/production_state.py` (one owner, numbered attempts, receipts on finish). An interrupted call or export timeout is `unknown` until reconciled from evidence — the file and its hash, `jobs.list` — never retried blind. Edits are not atomic: after any failure, `sequence_inspect` and re-plan from what is actually on the timeline.

In-app model downloads (`tts.downloadVoices`, `transcript.downloadModel`) are never part of a plan; they need their own `native_download` approval.

### Step 6: Verify — `video_compose` `verify`

Transcribe the exported audio first (Step 7c) so the transcript can be checked against the script, then:

```python
video_compose.execute({"operation": "verify", "project_dir": "projects/<id>",
    "plan": "projects/<id>/renders/native_composition_plan.json",
    "receipts": "projects/<id>/renders/filmcraft_receipts.json",
    "edit_decisions": "projects/<id>/artifacts/edit_decisions.json",
    "proposal_packet": "projects/<id>/artifacts/proposal_packet.json",
    "narration_transcript_path": "projects/<id>/renders/review/transcript.json",
    "script_path": "projects/<id>/artifacts/script.json"})
```

Deterministic gates: pre-export media, export result, file, probe, reopen, spot frames, freshness. **An export whose result lists `offlineMedia` (MEDIA NOT FOUND placeholders) FAILED, even though the job "succeeded".** A finished job or a non-empty file is never proof. Only `verified` may be reported as a finished export — and even then it is not a quality approval. `verify` writes `renders/native_export_verification.json`, `renders/final_review.json` and `renders/render_report.json`.

### Step 7: Post-Render Self-Review (Mandatory — ALL steps required)

`verify` probes the file, but you **must review the output yourself** before presenting it. This catches what gates cannot see (visual quality, audio sync, caption readability).

**CRITICAL: complete ALL of 7a–7f. The most common failure is looking at frames and skipping the audio transcription — which misses catastrophic issues like missing or truncated narration.**

**7a. Probe the export (gate for everything else).** Read `final_review.checks` / `render_report.outputs` or ffprobe the file:
- Video stream at the profile's resolution
- **Audio stream present** — if not, STOP: the export did not carry the A tracks (check the plan's `export.audio` and the narration/music placements in the receipts), fix and export again
- Duration within ±5% of target; file size plausible

**7b. Extract review frames** at each cut's midpoint (programme time):
```python
frame_sampler.execute({"input_path": "projects/<id>/renders/final.mp4", "strategy": "timestamps",
    "timestamps": midpoints, "output_dir": "projects/<id>/renders/review", "format": "png"})
```

**7c. Transcribe the rendered audio (MANDATORY — do NOT skip):**
```python
transcriber.execute({"input_path": "projects/<id>/renders/final.mp4", "model_size": "base",
    "language": "en", "output_dir": "projects/<id>/renders/review"})
```
Zero words = silent/missing audio: STOP and fix. Fewer than 80% of the script's words = narration cut off: investigate. `final_review` compares this transcript with the script and flags TTS punctuation leaks.

**7d. Visual inspection — every frame:**
- Background and palette match the visual identity (no stray white frames on a dark piece)
- Images and cards render correctly — not blank, stretched, or offline placeholders
- Captions visible, inside safe areas, not colliding with lower-thirds or data labels
- Overlays (section titles, stat chips, logos) positioned as planned on V2
- Opening frame is strong (it is often the thumbnail)
- Exact text (CTA, names, numbers) is correct — it must come from FilmCraft `graphics.newText` or a VectorCraft card, never from an AI-generated image

**7e. Audio inspection — transcript against script:**
- Full narration present (last transcribed word = last scripted word)
- No words clipped at the end (narration longer than the picture)
- Narration lands on its intended scenes
- Music audible but ducked under speech (`essentialSound.generateDucking` result listened to, not assumed)

**7f. Compile and present the review:**

> **Post-render review for "[Video Title]":**
>
> **File:** [duration]s, [resolution], [file size] — audio stream: [present/MISSING] — verification: [verified/failed: gates]
> **Audio:** [Complete/Cut off at Xs] — [N]/[M] words transcribed from the export
> **Visuals:** [N scenes inspected] — [issues or "all scenes rendering correctly"]
> **Captions:** [FilmCraft burned / sidecar SRT / MISSING] — [issues]
> **Project:** [native/<name>.fcproj — editable in FilmCraft]
> **Issues found:** [list with severity]
>
> **Recommendations:** [what to fix and which stage owns the fix]
>
> Want me to fix these and export again, or is this good to go?

Only after the user approves (or you find zero issues) is the video final.

### Step 8: Render Report

`verify` builds and schema-validates `render_report` — persist it, do not hand-build one. Its shape:

```json
{
  "version": "1.0",
  "render_runtime": "native",
  "render_grammar": "explainer-data",
  "outputs": [{"path": "projects/<id>/renders/final.mp4", "format": "mp4", "codec": "h264",
               "resolution": "1920x1080", "fps": 30.0, "duration_seconds": 62.4, "file_size_bytes": 47400000}],
  "verification_notes": ["export_result: passed - offlineMedia []", "reopen: passed - durationFrames 1872"],
  "warnings": [],
  "final_review_ref": "projects/<id>/renders/final_review.json",
  "native": {"plan_id": "…", "plan_path": "…/renders/native_composition_plan.json",
             "project_path": "…/native/<id>.fcproj", "project_sha256": "…", "export_sha256": "…",
             "verification_status": "verified", "failed_gates": [], "pending_gates": [],
             "verification_path": "…/renders/native_export_verification.json"}
}
```

### Step 9: Self-Evaluate

Score (1-5):

| Criterion | Question |
|-----------|----------|
| **Verification** | Is `native.verification_status` `verified`, with no offline media and a clean reopen? |
| **Duration accuracy** | Is actual duration within ±5% of target? |
| **Audio quality** | Is narration complete and clear, music ducked and balanced, no clipping? |
| **Visual quality** | Are cards sharp, transitions clean, text exact, nothing stretched or blank? |
| **Subtitle accuracy** | Are captions present, readable and in sync? |
| **Promise fidelity** | Same `render_runtime`, `renderer_family` and `composition_mode` as the proposal; delivery promise honoured? |

If any dimension scores below 3, fix the owning stage and export again.

### Step 10: Submit

Persist `render_report` and `final_review` via the checkpoint protocol, with the plan, receipts and verification paths in the checkpoint metadata.

## Where Fixes Go

| Problem found after export | Owner | Fix |
|---|---|---|
| Narration too long, clipped, mispronounced, flat | assets (or script) | Regenerate via `tts_selector` (local `piper_tts`) or the admitted host MCP `tts` server with the approved voice; rewrite the section if it must be shorter |
| Music wrong mood or too short | assets | Another library/search track, local `comfyui_music`, or host MCP `music_generation` (approval if paid) |
| Wrong order, timing, transition, overlay position | edit | Revise `edit_decisions`, re-plan |
| Transition blocked (no `effects.list` match) | edit | Choose `cut`, `fade` or `cross_dissolve`, or an installed transition the user approves |
| Offline media / missing file | assets | Restore the file at its registered path and hash, re-plan |
| Word-by-word animated captions requested | edit + user | Blocked natively: accept FilmCraft caption styling, or author caption plates in EffectCraft/AniCraft and place them on V2 |
| Data card or diagram error | assets | Correct it in VectorCraft, export again, re-register |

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

- **Treating a finished job as a finished video**: only `verify` → `verified` counts. Offline media renders as placeholders inside a "successful" export.
- **Guessing command or parameter ids**: read them live (`command_list`, `sequence_inspect`, `effects.list`). A missing command is a blocker.
- **Exchanging native ids between sessions or apps**: hand over durable files; clip and job ids live only inside receipts.
- **Retrying an interrupted export**: reconcile from the file and its hash or `jobs.list` first.
- **Fixing upstream problems in compose**: no generation, no provider calls, no re-encoding here. Send the problem to the stage that owns it.
- **Ignoring the media profile**: YouTube and TikTok need different sequences; a vertical deliverable is planned vertical, not cropped at export.
- **Skipping 7c**: frames can look perfect over a silent or truncated soundtrack.
