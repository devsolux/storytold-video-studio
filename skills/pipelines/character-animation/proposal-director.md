# Proposal Director - Character Animation Pipeline

## Goal

Present character-animation concepts that are honest about rigged native motion,
reuse, cost, and which app makes which file.

## Required Proposal Elements

Each option must include:

- characters and roles,
- visual style,
- action complexity,
- rig reuse strategy,
- sample plan,
- audio architecture,
- music plan,
- the native plan (below),
- composition mode,
- cost estimate and approvals needed,
- honest limitation note.

## The Native Plan (`render_runtime: "native"`)

Read `docs/AGENT_GUIDE.md` → "Composition Runtime Is Native (HARD RULE)", `skills/meta/animation-runtime-selector.md`, and the AniCraft, EffectCraft and VectorCraft cards in `skills/native/apps/`. New work writes `production_plan.render_runtime: "native"` (after approval): FilmCraft owns the editable timeline and the final export. There is no second runtime to choose. Present instead which app or tool makes each file:

| File(s) | Made by | Notes |
|---|---|---|
| `character_design`, `rig_plan`, `pose_library`, `action_timeline`, `character_qa_report` (JSON) | `character_spec_generator`, `svg_rig_builder`, `pose_library_builder`, `action_timeline_compiler`, `character_animation_reviewer` (local) | Deterministic drafts the agent revises |
| Character parts (one file or layer per moving part) | VectorCraft SVG; or stills from `image_selector` / host MCP `image_generation` cut out with `bg_remove` | Vector parts rig and scale best |
| Backgrounds, props | VectorCraft, `image_selector` / host MCP `image_generation`, LightCraft colour | |
| Character shots (movie per scene) | AniCraft: imports the parts, bones and pivots from `rig_plan`, poses from `pose_library` as keyframes, tweens and camera from `action_timeline`; `file.export_video` | Its video export runs an ffmpeg child process inside the app and needs explicit approval; otherwise a PNG sequence rendered to a movie in EffectCraft |
| Effects, weather, particles, cut-out compositing | EffectCraft compositions rendered to movie files | |
| Narration / dialogue | `tts_selector` (local) or host MCP `tts` | Mouth shapes are keyed from the dialogue timing; there is no automatic rig lip-sync |
| Mix | FilmCraft, or a SoundCraft bounce (`audio_mix_owner: soundcraft`) | |
| Assembly, titles, captions, final export | FilmCraft | |

Status: FilmCraft assembly is live-verified; the AniCraft and EffectCraft routes are card-documented and need live confirmation, and AniCraft is early alpha upstream. Say so.

**Honest limitation — rendered character motion needs a native app.** Rigging data is local and free, but the moving character is rendered only by AniCraft (or EffectCraft). Check both in the discovery summary. If neither is eligible, character acting is **blocked**: present the `native_app_status` fix proposal, or the user supplies rendered character shots, or the brief moves to a non-character approach. Never propose stills, a slideshow or camera moves on a static character as a stand-in for acting.

**Composition mode** is its own logged decision (`category: "composition_mode"`). Character shots are always fresh AniCraft work, so `atelier` is the default; `templated` fits a series that reuses an approved rig, pose library and house titles. Atelier costs more iteration — say so.


## Music Plan

Check and present every source: `registry.get_by_capability("music_library")` and `music_library/`, `registry.get_by_capability("music_search")`, `registry.get_by_capability("music_generation")` plus host MCP `music_generation` if admitted, a user-supplied track, or no music. Record the choice in `production_plan.music_source`.

## Sample-First Rule

Before full production, propose a 10-15 second sample containing:

- one main character,
- one expression change,
- one body action,
- one camera/background treatment,
- one audio/music cue if relevant.

The sample is rigged and animated in AniCraft, exported, checked frame by frame, and placed in FilmCraft with its audio cue — it proves the whole route, not just the drawing. Do not batch-generate all assets until this sample is approved.

## Cost Honesty

Native rigging and animation have no generation fee but are expensive in authoring complexity.
Report the difference:

- asset generation cost (from `estimate_cost` or the MCP server's reported cost; unknown stays unknown),
- TTS/music cost,
- native app work (no fee; iteration time),
- manual complexity risk (views, contact, many unique poses).

List the approvals the plan needs: `paid_mcp`, `external_asset_transfer`, `model_download`, the AniCraft video export, and any native fix the user must authorise.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
