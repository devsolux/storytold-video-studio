# Idea Director — Talking Head Pipeline

## When to Use

You are starting a talking-head video project. You have raw footage of a person speaking. Your job is to analyze the footage, understand what it contains, and build a brief that captures the content's essence and production goals — plus the native production plan the user approves before anything is made.

Unlike the explainer pipeline (which starts from a topic), you start from existing footage. The brief documents what you're working with and what the final video should look like.

## Native Plan (MANDATORY — present it, then lock it)

New work writes `render_runtime: "native"`: FilmCraft owns the editable timeline and the final export. There is no second runtime to offer, so do not invent a choice; present the **native plan** and get approval. Build it from the Discover capability menu (`discovery_summary`) and the stage's `native_apps` / `host_mcp_capabilities` in the manifest:

| Job | Made by | Result |
|-----|---------|--------|
| Transcript with word timings | `transcriber` (local) | `assets/audio/transcript.json` |
| Cut list (silence, false starts, filler) | Agent from the transcript; `audio_energy`; optional SoundCraft strip-silence preview | `edit_decisions` cuts |
| Captions | `subtitle_gen` SRT → FilmCraft `captions.import`, burned or sidecar | `assets/subtitles/*.srt` |
| Overlays: lower thirds, key terms, stats, charts | VectorCraft (templated); EffectCraft or AniCraft for animated plates (atelier) | `assets/overlays/*` |
| B-roll inserts (if any) | Stock (`pexels_video`, `pixabay_video`), supplied footage, or an admitted host MCP `video_generation` server | `assets/video/*` |
| Keyed speaker (green screen only) | EffectCraft Keylight or local `bg_remove` | `assets/video/*` |
| Speech cleanup, mix and loudness | FilmCraft (default) or SoundCraft (`audio_mix_owner: soundcraft`) | timeline audio / bounced mix |
| Reframe for the platform | `face_tracker` → FilmCraft motion keyframes | — |
| Assembly and export | FilmCraft, through `video_compose` `plan` → host executes → `verify` | `renders/final.mp4` + saved FilmCraft project |

Then state, and log in the decision log:

- **Audio mix owner:** FilmCraft by default (speech stays on the footage clips). SoundCraft when speech needs cleanup, music should play only under some sections, or loudness must be measured.
- **Composition mode** (`category: "composition_mode"`): `templated` (FilmCraft titles, caption import, a VectorCraft lower-third template; fast and the usual choice here) or `atelier` (bespoke overlay and caption art direction in EffectCraft/AniCraft; more iteration, say so; route through `skills/meta/taste-direction.md` and `skills/meta/bespoke-composition.md`).
- **Renderer family** `presenter` and the delivery promise (`src/storytold_video/review/delivery_promise.py` `classify_from_brief("talking-head", {"has_footage": True})` gives `source_led`).
- **Blocked natively — say so now, not at compose:** animated word-by-word captions (accept FilmCraft caption styling, or author caption plates in EffectCraft/AniCraft) and landmark-based eye retouch (the user supplies retouched plates). Card-documented routes (strip silence, face-follow keyframes, Keylight, SoundCraft bounce) are confirmed in the live `command_list` at preflight.
- **Costs and approvals:** mostly local processing. `model_download` when local weights are not cached (e.g. `transcriber` large-v3, `face_restore`, `bg_remove`). A host MCP server (remote transcription, music generation, B-roll generation) needs `paid_mcp` if it costs money and `external_asset_transfer` if the speaker's footage or voice would leave the machine. Costs come from `estimate_cost` or the server's own reported cost, never a guess. Approvals are recorded in `src/storytold_video/state/production_state.py`.
- **Native readiness:** FilmCraft must be eligible (connected directly, reviewed binary). If it is not, show the fix as a proposal; nothing is registered, installed or launched without the user's yes.

Lock `render_runtime: "native"` in the production plan (`metadata.production_plan` of the brief, and the decision log) so the edit and compose stages carry it unchanged. It is always `native`: there is no runtime decision to present, and nothing is ever routed silently.

### Music Plan (Mandatory)

Ask whether the video wants music at all; many talking-head edits are better without it. If yes, check the sources and offer them:

- `registry.get_by_capability("music_library")` — tracks already on disk;
- `registry.get_by_capability("music_search")` — `pixabay_music`, `freesound_music`;
- `registry.get_by_capability("music_generation")` — local `comfyui_music`, plus any admitted host MCP `music_generation` server;
- a user-supplied track, or no music.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/brief.schema.json` | Artifact validation |
| Inputs | Raw footage file path | Source material |
| Tools | `audio_probe`, `visual_qa` (`probe`), `frame_sampler` | Footage metadata and a first look |

## Process

### Step 1: Inspect the Footage

Probe the footage (`audio_probe`, or `visual_qa` with `operation: "probe"`):
- Duration
- Resolution
- Frame rate
- Audio channels and codec
- File size

This tells you what you're working with — quality, length, format. No audio track means this pipeline cannot proceed.

### Step 2: Quick Content Assessment

Sample frames with `frame_sampler` and scan the footage:
- What is the person talking about?
- How long is the raw footage?
- What's the intended platform? (Ask the user if unclear)
- Is there good audio? Background noise?
- Green or blue screen behind the speaker?

### Step 3: Build the Brief

Create a brief artifact documenting:
- **Title**: Descriptive title based on footage content
- **Hook**: What makes this worth watching?
- **Key points**: Main topics covered in the footage
- **Tone**: Match the speaker's actual tone (casual, professional, educational)
- **Style**: Derive the overlay/look direction from the footage, speaker persona, audience, and platform. `clean-professional` is a safe fallback, not the default answer to every talking-head brief.
- **Target platform**: Where this will be published (it sets the media profile)
- **Target duration**: May be shorter than raw footage (trimmed)
- **Production plan** (`metadata.production_plan`): the native plan above, with `render_runtime: "native"`, mix owner, composition mode, music plan and approvals

### Step 4: Self-Evaluate

| Criterion | Question |
|-----------|----------|
| **Accuracy** | Does the brief reflect what's actually in the footage? |
| **Completeness** | Are all required brief fields present? |
| **Platform fit** | Is the target platform appropriate for this content? |
| **Native plan** | Did the user see which app or tool makes each file, the mix owner, the composition mode, the music plan, approvals and blocked items? |

### Step 5: Submit

Validate the brief against the schema and persist via checkpoint.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
