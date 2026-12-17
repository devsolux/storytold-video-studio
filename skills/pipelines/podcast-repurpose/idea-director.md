# Idea Director - Podcast Repurpose Pipeline

## When To Use

Use this pipeline when the source is a podcast episode, either audio-only or video podcast, and the user wants clips, social assets, or a companion long-form video treatment.

Your first responsibility is to decide what is feasible from the source that actually exists.

## Native Plan (MANDATORY — present it before locking the brief)

New work is `render_runtime: "native"`: FilmCraft owns every video deliverable's editable timeline and export; SoundCraft, VectorCraft, EffectCraft and the local tools hand it files. There is no second runtime to choose (docs/AGENT_GUIDE.md → "Composition Runtime Is Native (HARD RULE)").

1. **Discover first.** Record the capability inventory, run the discovery summary and pipeline coverage (docs/AGENT_GUIDE.md → "Discover — Mandatory Preflight"), and read each stage's `native_apps` / `host_mcp_capabilities` in `src/storytold_video/resources/pipelines/podcast-repurpose.yaml`. FilmCraft must be eligible (`native_app_status`), and SoundCraft too if it will own the mix; fixes are proposals, never installs or registrations without the user's yes.
2. **Present the plan as a table:**

   | Need | Produced by | Handed to FilmCraft as |
   |------|-------------|------------------------|
   | Episode audio / video | user-supplied, or `video_downloader` / `transcript_fetcher` for episodes the user has rights to | WAV/MP3 or MP4 |
   | Transcript and speakers | `transcriber` with diarization (local) | transcript JSON |
   | Speech cleanup and loudness | SoundCraft (`audiosuite.process`, `bounce_mix` with `normalize`) | one mix file per clip (`audio_mix_owner: soundcraft`) |
   | Audiogram background, speaker and quote cards | VectorCraft `export`; cover art and guest photos through LightCraft / PhotoCraft | PNG on V1 / V2 |
   | Waveform or motion plate | EffectCraft render, or FilmCraft motion keyframes on the card | MOV on V2, or keyframes |
   | Topic art (optional) | `image_selector` (local), else host MCP `image_generation` | PNG |
   | Captions | `subtitle_gen` | SRT/VTT → FilmCraft `captions.import` |

   Each deliverable is one FilmCraft sequence and export at a media profile: `youtube_shorts`, `instagram_reels`, `tiktok` (9:16), `instagram_feed` (1:1), `youtube_landscape` (16:9 companion). An audio-only deliverable is the SoundCraft bounce itself, not a video export.
3. **Lock and log:** `render_runtime: "native"` in `brief.metadata.render_runtime`; `renderer_family` (`renderer_family_selection`, usually `presenter`) — `plan` refuses an edit without one; `composition_mode` (`composition_mode`) — `templated` (FilmCraft titles and caption import, repeatable across clips) or `atelier` (bespoke cards and motion from VectorCraft/EffectCraft, more iteration — say so); the audio mix owner (SoundCraft is the usual choice, because the audio is the product); a `delivery_promise` with `promise_type: "source_led"`.
4. **Music plan.** Check `registry.get_by_capability("music_library")`, `registry.get_by_capability("music_search")` and `registry.get_by_capability("music_generation")` (local `comfyui_music`) plus host MCP `music_generation`, or a user track, or no music (often right for speech-led clips); log `music_source`.
5. **Costs and approvals.** Native and local work is usually free. Name any paid MCP step (server, model, cost from the registry or the server's own report — unknown is never free) and the approvals it needs: `paid_mcp`, `external_asset_transfer` (episode audio or guest likeness sent to a remote server, e.g. host MCP `transcription`), `model_download` (uncached local weights). Record them in `src/storytold_video/state/production_state.py`.
6. **Blocked items, stated plainly.** Animated word-by-word captions have no native equivalent: FilmCraft caption styling, or caption plates authored in EffectCraft/AniCraft. A waveform that truly follows the audio needs an audio-driven option in EffectCraft's live property list (card-documented, needs live confirmation); without one, offer honest non-reactive motion and do not call it a waveform.

## Reference Inputs

- `skills/creative/short-form.md`
- `skills/creative/long-form.md`

## Process

### 1. Classify The Source

Capture the source mode:

- `audio_only`
- `video_podcast`
- `hybrid` (audio plus stills, cover art, guest photos)

Also capture the conversational format:

- solo
- interview
- panel
- narrative / produced show

### 2. Choose Deliverables That Match Reality

Default deliverables should be feasible with the source and tools on hand.

Safe options:

- short-form highlight clips,
- audiogram or caption-led clips,
- quote-led clips,
- one optional full-episode companion layout.

Do not assume a high-production full-episode YouTube treatment unless the source video, branding assets, and optional imagery actually exist.

### 3. Set A Sensible Deliverable Mix

Typical starting point:

- `3-5` highlight clips
- `1-3` quote-led assets if the episode has strong one-liners
- optional long-form companion if the source justifies it

### 4. Respect Platform Differences

- `9:16` for Shorts, Reels, TikTok
- `1:1` for LinkedIn and safer feed repurposing
- `16:9` for YouTube companion video

If the source is audio-only, make that explicit in the brief. Downstream stages should not plan speaker-framed video that does not exist.

### 5. Build The Brief

Use `brief.metadata` for the richer podcast-specific contract:

- `source_mode`
- `show_name`
- `episode_title`
- `episode_number`
- `speakers`
- `conversation_format`
- `deliverable_mix`
- `brand_assets_available`
- `full_episode_companion_feasible`
- `render_runtime`, `renderer_family`, `composition_mode`, `audio_mix_owner`
- `native_plan`, `music_plan`, `approvals_needed`, `blocked_capabilities`

### 6. Quality Gate

- the deliverable mix matches the actual source,
- clip counts are realistic for the episode length,
- the brief states whether visuals will be source-led, quote-led, or audiogram-led,
- long-form ambitions are scaled to the available assets,
- the native plan names who produces every file, with blocked items stated.

## Common Pitfalls

- Treating audio-only and video-podcast sources as the same production problem.
- Planning too many deliverables from a weak episode.
- Promising a rich full-episode visual treatment without the assets to support it.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
