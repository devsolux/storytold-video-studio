# Idea Director - Screen Demo Pipeline

## When To Use

Use this pipeline whenever the deliverable is a screen-recording-style demo: a real recording of real software, trimmed, paced and guided so the viewer can follow one workflow.

| Mode | Source material | Status |
|---|---|---|
| **`real_capture`** | A real screen recording (MP4/MOV): an existing file, or captured with `screen_capture_selector` → `screen_recorder` (scriptable region capture) or `cap_recorder` (Cap app: webcam overlay, cursor effects). Browser flows are scripted with the `playwright-recording` pack (`.agents/skills/playwright-recording/SKILL.md`; its setup installs packages — ask first) | Runs natively |
| **`synthetic_terminal`** | A typed-out synthetic terminal animation | **Blocked natively** — no native app animates a terminal. Record the real terminal instead |

CLI, install and terminal flows are recorded for real: write the commands into a run sheet, enlarge the terminal font, record the terminal window region, and cut or speed the waits at edit. Pacing rule: narration cues must land on the command or output they describe (a demo that burns through its commands in 40% of the scene and then freezes for the rest reads as broken). A synthetic HTML "fake UI" demo is blocked too: record the real UI, or a local prototype of it.

**Record the mode in `brief.metadata.production_mode`** (`real_capture`). A request for a synthetic terminal is re-planned as a real terminal recording, with the user's approval. If nothing is recorded yet, the brief carries a `capture_plan` (tool, screen or region, fps, audio, run sheet); capture runs right after this gate, before script work.

## Native Plan (MANDATORY — present it before locking the brief)

New work is `render_runtime: "native"`: FilmCraft owns the editable timeline and the final export; the capture tools, VectorCraft, SoundCraft and the local tools hand it files. There is no second runtime to choose (docs/AGENT_GUIDE.md → "Composition Runtime Is Native (HARD RULE)").

1. **Discover first.** Record the capability inventory, run the discovery summary and pipeline coverage (docs/AGENT_GUIDE.md → "Discover — Mandatory Preflight"), and read each stage's `native_apps` / `host_mcp_capabilities` in `src/storytold_video/resources/pipelines/screen-demo.yaml`. FilmCraft must be eligible (`native_app_status`); fixes are proposals, never installs or registrations without the user's yes.
2. **Present the plan as a table:**

   | Need | Produced by | Handed to FilmCraft as |
   |------|-------------|------------------------|
   | Screen capture | existing file, `screen_recorder`, `cap_recorder`, `playwright-recording` flows | MP4/MOV on V1 |
   | Zooms and crops | FilmCraft motion keyframes on the V1 clip (`effects.setParam`; `effects.addKeyframe` is card-documented, needs live confirmation) | keyframes in the project |
   | Callouts (highlight box, arrow, step label, keystroke badge) | VectorCraft `export` | PNG on V2 |
   | Sensitive-data masks | re-record clean (preferred), a cover plate, or a masked blur rendered in EffectCraft | PNG / MOV on V2 |
   | Diagrams, intro and outro cards | VectorCraft PNG, or FilmCraft `graphics.newText` titles | PNG on V2, or a native title |
   | Narration for silent recordings | `tts_selector` (local `piper_tts`) or host MCP `tts` | WAV on A1–A3 |
   | Speech cleanup (keyboard, room noise) | SoundCraft (`audiosuite.process`, `bounce_mix` with `normalize`) | one mix file (`audio_mix_owner: soundcraft`) |
   | Captions | `transcriber` → `subtitle_gen` | SRT/VTT → FilmCraft `captions.import` |

3. **Lock and log:** `render_runtime: "native"` in `brief.metadata.render_runtime`; `renderer_family: "screen-demo"` (`renderer_family_selection`) — `plan` refuses an edit without one; `composition_mode` (`composition_mode`) — `templated` (native titles, standard callout kit, caption import) is the norm, `atelier` (bespoke motion callouts from EffectCraft) costs more iteration — say so; the audio mix owner; a `delivery_promise` with `promise_type: "screen_demo"`.
4. **Music plan.** Often none. If wanted, check `registry.get_by_capability("music_library")`, `registry.get_by_capability("music_search")` and `registry.get_by_capability("music_generation")` (local `comfyui_music`) plus host MCP `music_generation`, or a user track; log `music_source`.
5. **Costs and approvals.** Recording the user's screen captures whatever is visible: confirm what will be on screen (close private windows, silence notifications) and get the go-ahead first. Name any paid MCP step (server, model, cost from the registry or the server's report — unknown is never free) and its approvals (`paid_mcp`, `external_asset_transfer`, `model_download`), recorded in `src/storytold_video/state/production_state.py`.
6. **Blocked items, stated plainly.** Synthetic terminal animation and animated word-by-word captions have no native route; offer a real terminal recording, and FilmCraft's caption style or caption plates authored in EffectCraft/AniCraft.

Your job at this stage is to turn the user's request into a clear procedural video plan. The main deliverable is a schema-valid `brief`, with pipeline-specific detail stored in `brief.metadata`.

## Operating Principles

Screen-demo best practices are consistent:

- prioritize procedure over theory,
- keep scope to one workflow or one outcome,
- map narration to visible action,
- plan attention guidance with restraint,
- optimize for legibility before style.

Reference docs:
- `skills/creative/screen-recording.md`

## Process

### 1. Inspect The Source

Use the available analysis tools before writing the brief (when nothing is recorded yet, inspect a short test capture or plan from the user's description and re-check after capture):

- `frame_sampler` for representative frames and dense samples around likely key moments
- `scene_detect` for window switches, page changes, and major layout changes
- `transcriber` to determine whether the recording has narration, system audio only, or silence

Identify:

- software and surfaces shown,
- the single workflow being taught,
- critical interactions: click, type, scroll, submit, result,
- moments that obviously need zoom or highlight support,
- dead time: installs, builds, loading, repetitive typing,
- whether `9:16` is even feasible without losing meaning.

### 2. Classify The Demo

Choose one dominant archetype:

- `tutorial`: step-by-step task completion
- `feature_showcase`: show what a feature does
- `troubleshooting`: reproduce and fix a problem
- `walkthrough`: explain a multi-step flow across tools
- `comparison`: compare two approaches or outcomes

If the footage mixes several archetypes, pick the one that should drive pacing and packaging.

### 3. Set Deliverable Intent

Screen demos should stay narrow and outcome-led:

- `30-60s`: quick tip or feature reveal
- `60-120s`: focused product walkthrough or bug fix
- `120-300s`: chaptered tutorial

Default to the shortest duration that still teaches the task cleanly. Do not preserve raw duration unless the user explicitly wants training footage with minimal compression.

### 4. Choose A Viable Output Shape

Plan the platform around readability, not trend pressure:

- use `youtube_landscape` (or `youtube_4k` / a `sequence` at the capture size when text is tiny) or `linkedin` for dense desktop UI,
- use `instagram_reels`, `youtube_shorts` or `tiktok` only if the active area can survive a narrow crop,
- prefer `1:1` (`instagram_feed`) or `16:9` when the interface has multiple panels or code windows.

### 5. Build The Brief

Use the schema fields for the concise creative contract and store the richer production detail in `metadata`.

Recommended `metadata` keys:

- `source_path`
- `source_duration_seconds`
- `source_resolution`
- `has_voiceover`
- `software_shown`
- `demo_archetype`
- `critical_moments`
- `dead_time_segments`
- `recommended_aspect_ratios`
- `notes_for_scene_planner`
- `production_mode`, `capture_plan` (when recording is still to come)
- `render_runtime`, `renderer_family`, `composition_mode`, `audio_mix_owner`
- `native_plan`, `music_plan`, `approvals_needed`, `blocked_capabilities`

The brief should answer:

- what the viewer will learn,
- who this is for,
- what proof/result the video should land on,
- what the must-show actions are,
- which crop directions are safe.

### 6. Quality Gate

Before checkpointing, verify:

- the workflow is narrow enough for the chosen duration,
- the "aha" result is clearly identified,
- the target platform matches the UI density,
- the brief names the actual software rather than describing it vaguely,
- the metadata gives downstream stages enough production truth,
- the native plan names who produces every file, and any synthetic-terminal request has been re-planned as a real recording with the user's approval.

## Common Pitfalls

- Treating a 7-minute recording as a 7-minute deliverable by default.
- Choosing `9:16` for a dense desktop capture just because the user asked for Shorts.
- Writing a concept-heavy brief when the user really needs task completion.
- Failing to note silence; if there is no voiceover, downstream stages must know immediately.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
