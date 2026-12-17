# Idea Director - Clip Factory Pipeline

## When To Use

Use this pipeline when the source is long-form footage and the goal is multiple short-form deliverables: webinar clips, interview cuts, livestream highlights, keynote excerpts, or presentation snippets.

You are not planning one video. You are planning a ranked portfolio of clips.

## Native Plan (MANDATORY — present it before locking the brief)

New work is `render_runtime: "native"`: FilmCraft owns every clip's editable timeline and export; the other tools hand it files. There is no second runtime to choose (docs/AGENT_GUIDE.md → "Composition Runtime Is Native (HARD RULE)").

1. **Discover first.** Record the capability inventory, run the discovery summary and pipeline coverage (docs/AGENT_GUIDE.md → "Discover — Mandatory Preflight"), and read each stage's `native_apps` / `host_mcp_capabilities` in `src/storytold_video/resources/pipelines/clip-factory.yaml`. FilmCraft must be eligible (`native_app_status`); fixes are proposals, never installs or registrations without the user's yes.
2. **Present the plan as a table:**

   | Need | Produced by | Handed to FilmCraft as |
   |------|-------------|------------------------|
   | Long-form source | user-supplied, or `video_downloader` for sources the user has rights to | MP4/MOV on V1 |
   | Transcript and candidates | `transcriber` (+ `scene_detect`) | transcript JSON for selection |
   | Vertical / square reframe | `face_tracker` → FilmCraft motion keyframes on a 9:16 or 1:1 sequence | keyframes in each clip's project |
   | Captions | `subtitle_gen`, clip-relative timing | SRT/VTT → `captions.import`, burned |
   | Hook text, end card | FilmCraft `graphics.newText` (templated) or an EffectCraft plate (atelier) | native title, or MOV on V2 |
   | Brand frame, watermark, lower third | VectorCraft `export` | PNG on V2 |
   | Speech cleanup, loudness | SoundCraft (`audiosuite.process`, `bounce_mix` with `normalize`) or FilmCraft `clip.audioGain` | one mix file per clip when SoundCraft owns it |

   Every clip × platform is one FilmCraft sequence and one export, at a media profile: `youtube_shorts`, `tiktok`, `instagram_reels` (1080×1920), `instagram_feed` (1080×1080), `youtube_landscape` (16:9).
3. **Lock and log:** `render_runtime: "native"` in `brief.metadata.render_runtime`; `renderer_family` (`renderer_family_selection`, usually `presenter`; `screen-demo` for slide- or demo-led sources) — `plan` refuses an edit without one; `composition_mode` (`composition_mode`) — `templated` is the batch default, `atelier` multiplies iteration across every clip, so say what it costs; the audio mix owner; a `delivery_promise` with `promise_type: "source_led"`.
4. **Music plan.** Most clips run on source speech alone. If music is wanted, check `registry.get_by_capability("music_library")`, `registry.get_by_capability("music_search")` and `registry.get_by_capability("music_generation")` (local `comfyui_music`) plus host MCP `music_generation`, or a user track; log `music_source`.
5. **Batch approvals.** The user approves the job list (clips × platforms, with the count) and, later, one hero clip exported end to end before the batch runs. Native and local work is usually free; name any paid MCP step (server, model, cost from the registry or the server's report) and the `paid_mcp` / `external_asset_transfer` / `model_download` approvals it needs, recorded in `src/storytold_video/state/production_state.py`.
6. **Blocked items, stated plainly.** Animated word-by-word captions (word pop, karaoke) have no native route: accept FilmCraft's caption style, or author caption plates in EffectCraft/AniCraft per clip (atelier, slow at batch scale). Reframe keyframes depend on `effects.addKeyframe`, which is card-documented and needs live confirmation; if it is missing, plan static framing or a safer aspect ratio.

## Reference Inputs

- `skills/creative/short-form.md`
- `skills/creative/video-editing.md`

## Process

### 1. Understand The Source And The Goal

Capture the source shape:

- webinar
- interview
- panel
- keynote
- stream
- customer story

Then capture the business goal:

- awareness
- thought leadership
- lead generation
- product education
- event recap

### 2. Choose A Clip Portfolio Strategy

A good batch mixes clip types instead of extracting the same energy repeatedly.

Common clip families:

- `hook`: surprising claim or strong cold open
- `insight`: useful takeaway or lesson
- `story`: narrative moment with emotional shape
- `proof`: stat, case study, demo result
- `opinion`: hot take, disagreement, contrarian point

Use the brief metadata to define the intended balance across those families.

### 3. Set Yield Targets Realistically

Guideline ranges:

- `15-30 min`: 3-6 strong clips
- `30-60 min`: 5-10 strong clips
- `60+ min`: 8-15 strong clips if the source quality supports it

Do not inflate clip count to satisfy a round number. A smaller strong batch beats a padded weak batch.

### 4. Map Platforms Before Extraction

Plan platform fit early:

- `9:16` for Shorts, Reels, TikTok (`youtube_shorts`, `instagram_reels`, `tiktok`)
- `1:1` for LinkedIn and safer feed repurposing (`instagram_feed`, 1080×1080)
- `16:9` when slides, demos, or wide context matter (`youtube_landscape`)

If the source framing clearly will not survive vertical crops, say so in the brief metadata now. `face_tracker` follows faces, not slides or screen shares.

### 5. Build The Brief

Keep the schema-level brief concise and put the richer batch plan in `brief.metadata`.

Recommended metadata keys:

- `source_type`
- `source_duration_seconds`
- `clip_target_range`
- `clip_families`
- `primary_platforms`
- `secondary_platforms`
- `selection_criteria`
- `known_visual_constraints`
- `distribution_goal`
- `render_runtime`, `renderer_family`, `composition_mode`, `audio_mix_owner`
- `native_plan`, `job_list` (clip × platform × profile)
- `music_plan`, `approvals_needed`, `blocked_capabilities`

### 6. Quality Gate

- the clip count target is realistic,
- the platform mix matches the content,
- the brief defines ranking criteria before extraction starts,
- the agent has acknowledged any obvious reframing limits,
- the native plan and job list (clips × platforms × profiles) are presented, with blocked items named.

## Common Pitfalls

- Planning a batch around quantity before quality.
- Assuming every source can produce vertical clips cleanly.
- Treating all clips as interchangeable instead of intentionally varied.
- Starting extraction without defining what "good" means for this batch.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
