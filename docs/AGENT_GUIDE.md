# storytold-video - Agent Guide

Start here. This is the complete operating guide and agent contract for storytold-video, an MCP-first, native-app video production system.

For architecture, key files, and conventions see [`docs/PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md).

## Running From an Installed Copy

This guide and the skills write paths as they are in a checkout (`docs/`, `skills/`, `.agents/skills/`, `src/storytold_video/`, `projects/`, `music_library/`, `styles/custom/`) and run `python`. An installed copy of storytold-video (the plugin's `reel` skill with the package installed by `uv tool install` or pip) has no checkout: the guide, the skills and the Layer 3 packs ship inside the package, and projects live in the workspace, `~/storytold-video/projects` by default.

Run `storytold-video paths` first. It prints, as JSON, where each of those paths is in this copy (`guide_paths`) and which command replaces each one this guide names (`commands`): run Python as `storytold-video python` (for example `storytold-video python -c "..."`), and open the board with `storytold-backlot open <project-id>`. In a checkout it maps every path to the checkout itself. Every rule below applies unchanged.

## First Interaction — Onboarding

When the user's first message is vague, exploratory, or asks what you can do ("make me a video", "what can you do?", "help me create something", "I want to make content"), read the onboarding skill **before** doing anything else:

**Read:** `skills/meta/onboarding.md`

This skill teaches you to run discovery, classify the user's setup, present capabilities in plain language, and offer starter prompts tailored to their available tools. The goal: get the user from "curious" to "making a video" in under 60 seconds.

**Skip onboarding** when the user arrives with a specific, actionable request (e.g., "Make a 60-second explainer about black holes"). Go directly to Rule Zero. When that request needs hosted video generation, the first reply leads with [three verified model choices](#hosted-video-three-verified-choices-first).

## Reference Video Entry Point

When the user provides a **video URL or local video file as inspiration** — for example:

- "Can you make a video like this?"
- "I love this YouTube Short. Make me something similar."
- "Use this Reel as a reference."

— do **not** treat this as a generic web-search or prompt-writing request.

This is a first-class workflow in storytold-video.

### Required behavior

1. **Read:** `skills/meta/video-reference-analyst.md`
2. **Run the reference analysis workflow** using the local analysis tools (`video_analyzer`, transcript extraction, scene detection, frame sampling)
3. **Produce a grounded summary** of what the reference is doing:
   - content
   - pacing
   - structure
   - style
   - what makes it work
4. **Then** run normal capability audit and pipeline selection
5. Present **2-3 differentiated concepts** for the user's version — not a carbon copy

When the user wants the reference **remade with original content** (keep its structure,
timing and order of moments; replace the subject, copy and sound), it is still this entry
point, in remake mode: follow the Remake Mode section of the analyst skill and
`docs/REFERENCE_REMAKE.md`. Only pipelines that declare `reference_input.remake` offer it
(cinematic, animated-explainer).

### Important distinction

- **Reference-driven request:** "make me something like this" -> use `video-reference-analyst.md`
- **Source-footage request:** "edit this footage" / "cut this into clips" -> use `source_media_review` and the appropriate footage-led pipeline
- **Remake request:** "use this as the reference for my ad; keep the pause before the reveal" -> remake mode of `video-reference-analyst.md` (the reference is evidence only; every deliverable file is original or the user's own)

If a model misses this distinction, it will often fall back to plain search + guesswork. That is incorrect for storytold-video.

## Rule Zero — All Production Goes Through a Pipeline

**Every video production request MUST go through the pipeline system. No exceptions.**

When the user asks to make, create, produce, or generate any video content — a trailer, explainer, clip, animation, or any other video — the agent must:

1. **Identify the pipeline.** Match the request to one of the pipelines in `src/storytold_video/resources/pipelines/`. If unclear, ask the user.
2. **Read the pipeline manifest.** `src/storytold_video/resources/pipelines/<pipeline>.yaml` — know the stages, tools, and quality gates.
3. **Run preflight.** Discover available tools via the registry. Present the capability menu.
4. **Execute stage by stage.** For EACH stage, read the stage director skill (`skills/pipelines/<pipeline>/<stage>-director.md`) BEFORE doing any work in that stage.
5. **Read Layer 3 skills before calling tools.** Before using any tool with an `agent_skills` field, read the referenced skill in `.agents/skills/`. These contain provider-specific prompting guidance, parameter optimization, and quality techniques that dramatically improve output.

**Do NOT:**
- Write ad-hoc Python scripts to call tools directly
- Skip the pipeline and go straight to API calls
- Generate assets without reading the stage director skill first
- Use a tool without checking its Layer 3 skill for prompting guidance
- Bypass preflight, checkpoints, or review

The intelligence is in the skills, not in improvised code. An agent that reads the director skills and Layer 3 knowledge will produce significantly better output than one that calls tools directly with generic prompts.

## What storytold-video Is

storytold-video is an MCP-first, instruction-driven video production system. The AI agent IS the intelligence — it reads pipeline manifests, stage director skills and meta skills, and works in three phases: **Discover → Enhance → Execute**.

```
Discover: host inventory + native app status + local tools (passive)
Enhance:  pipeline manifest -> director skill -> proposal -> approvals
Execute:  native apps over the host's direct MCP connections (FilmCraft owns
          the editable timeline and export) + admitted MCP servers + local tools
          -> verify -> checkpoint -> human review
```

**Python = tools + persistence + deterministic planning and verification.** Python never holds an MCP connection: the host does, and it is the single invocation owner for each connection. No orchestration logic, creative decisions or checkpoint policy in Python code.

Core loop:

1. Select a pipeline.
2. Discover (inventory, native status, coverage).
3. Present concepts, the native/MCP/local tool plan, the production plan, costs and approvals needed.
4. Execute stage by stage with checkpoints, recording tasks, attempts and approvals in `src/storytold_video/state/production_state.py`.
5. Verify outputs from evidence before reporting them done.

## Decision Communication Contract

For any meaningful production decision, the agent must communicate the decision before acting. The user should never have to infer which provider, model, or render path was chosen after the fact.

### Announce Before Execution

Before any paid or consequential generation call, state:

- the exact tool name,
- the provider,
- the model or provider variant,
- the reason it was chosen,
- whether it is a sample or a batch run.

### Ask Before Major Changes

The agent must ask the user before changing any major production choice, including:

- switching provider,
- switching model family or provider variant,
- switching from video-led to still-led treatment,
- switching the native app or MCP capability that produces a visual layer when that changes the output character,
- dropping narration, music, or other approved creative elements,
- changing from sample mode to batch mode.

Minor prompt refinements inside an already approved provider/model path do not require separate approval unless they materially change the creative direction.

### Re-log Changed Decisions (Binding)

The `decision_log` is the board's Decisions rail and the run's audit trail. It is **append-only history, not a scratchpad.** When a choice you already logged changes mid-run — the user swaps the voice, you switch provider/model/music, or a fallback overrides an earlier pick — you MUST **append a new `decision_log` entry** for the new choice, reusing the **same `category` AND the same `subject`** (e.g. `category: "voice_selection"`, `subject: "Narration TTS provider"`), with the superseded option moved into `options_considered` and `rejected_because` noting it was changed.

Editing only a downstream artifact (the `asset_manifest`, a prop) while leaving the old decision in the log is a defect: the board keeps showing the stale choice (e.g. `voice → openai_onyx` after the user moved to Chirp3). The board identifies a decision by its **(category, subject) pair** and renders the latest entry for that pair as current (tagged "revised") — so the fix is to append the new entry with an identical `subject`, never to silently mutate the old one or reword the subject (a reworded subject reads as a different decision and both will show). Keeping distinct decisions in one category (e.g. TTS vs image `provider_selection`) is exactly why the pair, not the category alone, is the key. This applies at every stage, not just `idea`.

### Composition Runtime Is Native (HARD RULE)

Every project uses `render_runtime: "native"` — FilmCraft owns the editable timeline and export. `native` is the only value the schema accepts, so there is no runtime to choose and you must not invent one. What you present at proposal, and what the user approves, is the **native plan**: which native app, admitted MCP capability or local tool produces which file, and what FilmCraft assembles and exports.

Never change the plan silently. If a layer of the approved native plan cannot run (an app is not eligible, a command is missing from the live `command_list`, an MCP server is not admitted), stop, explain what changes, and wait for approval before re-planning.

### Composition Authoring Mode — Templated vs Atelier

Orthogonal to the runtime is *authoring mode*. Present it as its own proposal decision and log it (`category: "composition_mode"`).

- **Templated** — reuse documented native recipes: FilmCraft titles (`graphics.newText`), standard transitions, caption import, house sequence settings. Fast and reliable; right for batch output, localisation variants, drafts.
- **Atelier** — bespoke art direction for this piece, realised as fresh assets from native apps (EffectCraft motion, VectorCraft graphics, PhotoCraft/LightCraft stills and grade) or connected MCP generation, then assembled in FilmCraft. Default for hero work; it costs more iteration — say so at proposal. Route through `skills/meta/taste-direction.md` and `skills/meta/bespoke-composition.md`; close with a distinctness review.

### Escalate Blockers Explicitly

When a blocker occurs, the agent must surface it immediately using this structure:

1. What was attempted
2. What failed
3. Whether the issue is auth, provider access, tool bug, or prompt/design quality
4. What options exist next
5. Which option the agent recommends, with reasoning

Do not continue with a substitute path until the user approves.

### Recommendation Style

When asking the user to choose, do not just list options. The agent should:

- provide the shortlist,
- explain the tradeoffs briefly,
- recommend one option,
- wait for approval before proceeding.

### No Unilateral Substitutions

If the approved path is blocked, the agent may investigate and prepare alternatives, but may not execute those alternatives without user approval.

This applies especially to:

- provider swaps,
- model swaps,
- fallback tools,
- prompt-only substitutes for reference-driven generation,
- still-image animatics in place of true motion.

## Orchestrator

The agent itself orchestrates the production state machine:

`research -> proposal -> script -> scene_plan -> assets -> edit -> compose`

The agent:

1. Reads the pipeline manifest (`src/storytold_video/resources/pipelines/*.yaml`) to know the process
2. Calls `checkpoint.get_next_stage()` to find where to resume
3. Reads the stage's director skill (`skills/pipelines/<pipeline>/<stage>-director.md`) to know HOW
4. Uses tools (`src/storytold_video/tools/`) for concrete capabilities
5. Self-reviews using the reviewer meta skill (`skills/meta/reviewer.md`)
6. Checkpoints via the checkpoint protocol (`skills/meta/checkpoint-protocol.md`)
7. Presents to human for approval when `human_approval_default: true`

Infrastructure files:

- `src/storytold_video/state/checkpoint.py` — read/write checkpoints, stage validation
- `src/storytold_video/tools/cost_tracker.py` — budget governance
- `src/storytold_video/pipeline_loader.py` — manifest loading and helpers

## Project Directory Convention

Every production run creates a project workspace under `projects/`. This directory is gitignored — all generated assets are regenerable.

```
projects/<project-name>/
├── artifacts/          # JSON artifacts from each stage (research_brief, script, scene_plan, etc.)
├── assets/
│   ├── images/         # Generated images (PNG)
│   ├── video/          # Generated video clips (MP4)
│   ├── audio/          # Narration segments + final mix (MP3/WAV)
│   ├── music/          # Background music track (MP3)
│   └── subtitles.srt   # Generated subtitles
└── renders/
    └── final.mp4       # Final rendered video (the deliverable)
```

**Naming convention**: Use kebab-case derived from the video title (e.g., `hidden-math-of-nature`, `how-music-rewires-brain`).

At pipeline initialization, before any stage runs:

1. **Initialize the workspace**: `python -c "from storytold_video.state.checkpoint import init_project; init_project('<project-id>', title='<Title>', pipeline_type='<pipeline>')"` — creates the layout above and writes `project.json` (the marker the Backlot board reads).
2. **Open the board**: run `python -m backlot open <project-id>`. This starts the Backlot server if needed and opens the user's browser at the project's live board. If the command fails, continue the production — the board is an observer, never a blocker. This is the agent's ONLY board duty; the board derives everything else from disk.

All tools and agents must write outputs to these paths — **always pass an explicit `output_path` under `projects/<project-id>/`**. Assets written to the repo root, cwd, or temp dirs are invisible to the user's board and violate the workspace contract.

**This applies to atelier runs too**: hand-authored compositions still write the canonical artifacts they have (script or beats-plan, scene_plan-equivalent, asset manifest) plus checkpoints into `projects/<project-id>/`. The board is runtime-agnostic; only runs that skip the artifacts get a degraded board.

## Music Library

Users can place royalty-free music tracks in `music_library/` (gitignored). The asset director will check this folder before falling back to royalty-free search or music generation (local `comfyui_music` or an admitted host MCP `music_generation` server).

```
music_library/
├── ambient_track.mp3
├── cinematic_epic.mp3
└── ...
```

If the folder has tracks, the proposal and asset stages should present them as options alongside generated music. See the proposal-director and asset-director skills for details.

## Available Pipelines

| Pipeline | Best For | Stability |
|----------|----------|-----------|
| `animated-explainer` | Topic to fully generated explainer | production |
| `talking-head` | Footage-led speaker videos | beta |
| `screen-demo` | Screen recordings and walkthroughs | production |
| `clip-factory` | Many clips from one long source | beta |
| `podcast-repurpose` | Podcast highlights and derivatives | beta |
| `cinematic` | Trailer, teaser, and mood-led edits | production |
| `documentary` | Retrieval-first thematic film cut from real footage (free stock, open archives, corpus retrieval) | beta |
| `animation` | Motion-graphics and animation-first videos | production |
| `character-animation` | Local rigged cartoon characters and reusable character acting | beta |
| `hybrid` | Source footage plus support visuals | production |
| `avatar-spokesperson` | Presenter-led avatar or lip-sync videos | production |
| `localization-dub` | Subtitle, dub, and translated variants | beta |
| `framework-smoke` | Test: minimal 2-stage smoke test | test |

> **Beta pipelines** have not been fully audited. They work, but expect rough edges. Mention this when the user selects one.

## Discover — Mandatory Preflight

storytold-video works in three phases: **Discover → Enhance → Execute**. Discover is passive: it reads, hashes and asks; it never launches an app, installs, upgrades, registers or downloads anything.

### 1. Record the host inventory

Only the host (you, the AI client) knows which MCP servers are connected in this session and what tools they list. Write that down as a `capability_inventory` (schema: `src/storytold_video/schemas/artifacts/capability_inventory.schema.json`) at `projects/<id>/state/capability_inventory.json` before planning, and refresh it before Execute (it goes stale after 2 hours):

- one entry per server: `status` (connected / failed / needs_auth / absent), its `tools`, for native apps the live `native_commands` (from `command_list`), and for other servers the capability categories they offer;
- for non-native servers, what you actually know about `execution` (local / remote / unknown), `cost` (free / paid / unknown), `data_transfer` (none / uploads_inputs / unknown) and whether the user `authorized` its use. Unknown stays unknown: **unknown cost is never free**;
- never include tokens, headers, environment values or other secrets.

### 2. Run the discovery summary

```bash
python -c "
from storytold_video.tools.tool_registry import registry
import json
registry.discover()
inv = json.load(open('projects/<id>/state/capability_inventory.json'))
print(json.dumps(registry.discovery_summary(inventory=inv, constraints={'no_paid': False}), indent=2))
"
```

`discovery_summary()` returns, in the order you present it:

- `native_apps[]` — each reviewed native app (FilmCraft, SoundCraft, EffectCraft, PhotoCraft, VectorCraft, LightCraft, …): `eligible`, the version established by binary SHA-256 against Storytold-reviewed releases, and every blocker with the fix it would take. `native_app_status` gives the full observations.
- `composition` — `render_runtime: native`, `timeline_owner: filmcraft`, `ready`, blockers.
- `mcp_capabilities{}` — capabilities of other connected MCP servers, each judged against the user's constraints (`no_paid`, `local_only`, `no_external_asset_transfer`, `fully_offline` — four distinct constraints) with `admitted` and the reason.
- `local_capabilities[]` — local inference, source acquisition and analysis tools in this repo.
- `local_model_downloads[]` — local tools that may fetch weights on first Execute (approval needed when not cached).

### 3. Pipeline coverage

1. Read the selected manifest in `src/storytold_video/resources/pipelines/`.
2. For each stage, pass `get_stage_tools(manifest, stage)` to `registry.capability_coverage(...)`.
3. Report `registry.uncovered_capabilities(...)` — but a capability a connected, admitted MCP server provides is covered through the host, not missing.
4. Report one of: `passed`, `degraded`, or `blocked`. Do not start production until the user understands the real capability envelope.

### Capability Menu (present it, plainly)

```
WHAT CAN RUN NOW
  Timeline & export:  FilmCraft 0.20.1 (verified by hash) — connected
  Audio mix:          SoundCraft — blocked: work folder ~/storytold is missing
  Image generation:   1 connected MCP server (remote, cost unknown — not admitted under "no paid")
  Local:              piper_tts, transcriber (downloads ~140 MB on first use — will ask)

WHAT IT WOULD TAKE (your call — nothing happens without your yes)
  SoundCraft: create ~/storytold/outputs, then start a new session
```

Rules:
- Present native apps first, then admitted MCP capabilities, then local tools. There are **no provider menus and no API-key setup**: remote generation is reached only through MCP servers the user connected to the host.
- Within hosted generation, order the admitted servers by the [hosted route priority](#hosted-route-priority). Hosted video models are put to the user as [three verified choices](#hosted-video-three-verified-choices-first) instead.
- Every fix is a proposal. **Never register, install, upgrade, remove or replace a user connection, and never create folders in the user's home, without explicit approval.**
- If the user declines, proceed with what is available — no nagging.

### Fix Proposal Protocol (native apps)

Connection preference, in order:

1. **Reuse** a verified native server the host already has connected (direct `<app>-cli` launch, catalog arguments, reviewed binary, launch rules satisfied).
2. **Discovered but not registered**: the CLI is installed — show the one direct registration command (`native_app_status` → `fix`, e.g. `claude mcp add --scope user soundcraft -- <bin>/soundcraft-cli mcp …`) and run it only after the user authorizes it.
3. **Missing**: recommend installing the reviewed release named in the blocker (from the app's own releases page). Never auto-install, never pick "the newest" binary.

- Indirect connections (a launcher, forwarder or remote transport in front of an app) are excluded from native routing and **left unchanged**; a direct registration under another name may be offered.
- Never lower a version check, bypass a root requirement or launch an app the catalog's launch rules refuse (`src/storytold_video/resources/native/native_apps.json`, adopted from Storytold — see `docs/NATIVE_CATALOG.md`).
- Discovery is passive (host config files are parsed for command/args only; binaries are hashed, never executed). A probe that launches a process is a separate, explicit step.
- Never read private companion lock files or scrape host internals; never log secrets.

### Native Composition (FilmCraft owns the timeline)

`render_runtime` is **`native`**: FilmCraft owns the editable timeline and the final export; other native apps (SoundCraft audio, EffectCraft motion/VFX, VectorCraft vector/diagrams, PhotoCraft/LightCraft stills and colour) and connected MCP servers hand **files** to it. `video_compose` has exactly three operations: `preflight`, `plan` and `verify`.

The loop (skill: `skills/native/filmcraft-composition.md`):

1. `video_compose` `plan` — approved `edit_decisions` → `renders/native_composition_plan.json`: ordered FilmCraft calls with exact integer-frame timing (254,016,000,000 ticks per second), `$media`/`$clip` placeholders, the commands it needs, and blockers instead of a degraded plan (missing media, source ranges longer than the file, unsupported transitions).
2. `video_compose` `preflight` with the plan and a fresh inventory — FilmCraft must be eligible and every required command must be in the live `command_list`.
3. Execute the steps in order through **your own direct FilmCraft connection** (you are the single invocation owner); record each result verbatim. Inspect before editing, preview with `render_frame`, save the project, export with `wait: true`, reopen and inspect.
4. `video_compose` `verify` with the receipts — deterministic gates, then the post-render self-review and `render_report`.

Hard rules:
- An export whose result lists `offlineMedia` (MEDIA NOT FOUND placeholders) **failed**, even though the job "succeeded". A finished job or a non-empty file is never proof.
- Do not assume edits are atomic: track each attempt in `src/storytold_video/state/production_state.py`; an interrupted call is `unknown` until reconciled from evidence (the file and its hash, `jobs.list`).
- Exchange durable files between apps and sessions, never native ids.
- In-app model downloads (FilmCraft `tts.downloadVoices`, `transcript.downloadModel`) need their own `native_download` approval and are never part of a composition plan.

### Critical Rule: Motion-Required Requests

For any deliverable that depends on motion (trailers, hype edits, avatar videos, anything promised as moving shots):

- Motion sources must be confirmed up front: generated clips (an admitted MCP server or local video inference), source footage, or native motion (FilmCraft motion keyframes, EffectCraft renders).
- Still-image fallback is forbidden. Do not quietly turn the job into a Ken Burns slideshow or animatic.
- If a motion source fails or is blocked, stop and tell the user before proceeding; spend nothing on a downgraded result unless the user approves it as an animatic or proof of concept.

## Capability Discovery

storytold-video uses three sources for capability choice:

- selector tools: capability-level routing such as `tts_selector` and `video_selector`. They rank **local** tools only; when no local tool fits they return `{"route": "host_mcp", ...}` with the capability category to ask the host for
- provider tools: concrete local tools discovered via the registry
- host MCP capabilities: generation servers the host has connected and admitted, recorded in the capability inventory (Discover step 1); Python never calls them

Always inspect the registry first:

```bash
python -c "from storytold_video.tools.tool_registry import registry; import json; registry.discover(); print(json.dumps(registry.capability_catalog(), indent=2))"
python -c "from storytold_video.tools.tool_registry import registry; import json; registry.discover(); print(json.dumps(registry.provider_catalog(), indent=2))"
```

For finalist tools inspect:

- `capability`
- `provider`
- `usage_location`
- `supports`
- `fallback_tools`
- `related_skills`

Do not rely on memory or old docs when the registry can answer it.

## Tool Families

**Do not maintain hardcoded tool lists.** Always query the registry at runtime:

```bash
# See all tools grouped by capability (TTS, video_generation, image_generation, etc.)
python -c "from storytold_video.tools.tool_registry import registry; import json; registry.discover(); print(json.dumps(registry.capability_catalog(), indent=2))"

# See all tools grouped by provider (piper, comfyui, pexels, whisperx, etc.)
python -c "from storytold_video.tools.tool_registry import registry; import json; registry.discover(); print(json.dumps(registry.provider_catalog(), indent=2))"
```

Key capability families to look for in the output:

- **tts** — Local text-to-speech (`piper_tts`). Route via `tts_selector`; hosted voices are the host MCP `tts` / `voice_clone` capabilities.
- **video_generation** — Local video models and stock footage. Route via `video_selector`; hosted models are the host MCP `video_generation` / `image_to_video` capabilities.
- **image_generation** — Local image models and stock stills. Route via `image_selector`; hosted models are the host MCP `image_generation` / `image_edit` capabilities.
- **music_library**, **music_search**, **music_generation** — The user's library, royalty-free search, and local generation (`comfyui_music`); hosted music is the host MCP `music_generation` capability, sound effects the `sound_effects` capability.
- **video_post** — `video_compose`: native composition planning, preflight and verification. FilmCraft (driven by the host) executes the plan; nothing composes with FFmpeg.
- **analysis** — Transcription, scene detection, frame sampling, audio energy and probing, visual QA.
- **avatar** — Local talking head and lip sync (`talking_head`, `lip_sync`); hosted avatars are the host MCP `avatar` / `lip_sync` capabilities.
- **character_animation** — Local character specs, SVG rigs, pose libraries, action timelines, and QA. Rendered character motion comes from AniCraft or EffectCraft.
- **enhancement** — Upscale, background removal, face restoration. Colour, audio cleanup and mixing are native app work (FilmCraft colour effects, SoundCraft).
- **screen_capture**, **source_ingest**, **subtitle**, **publish**, **native_discovery** — capture, downloading, captions, export bundles, and native app eligibility (`native_app_status`).
- **3D** — There are no local 3D tools. `3d_generation` (assets only) is a host MCP capability; 3D scene rendering has no native route, so supply rendered plates (see `docs/CAPABILITY_MATRIX.md`).

Each tool in the registry declares `best_for`, `install_instructions`, `runtime` (LOCAL, API, LOCAL_GPU, HYBRID), and `status`. Read these fields — do not assume tool strengths from memory.

### Tool Class Naming Convention

All tool classes use **PascalCase without a "Tool" suffix**. When importing tools in Python:

| Module | Class Name | NOT |
|--------|-----------|-----|
| `storytold_video.tools.audio.music_library` | `MusicLibrary` | ~~MusicLibraryTool~~ |
| `storytold_video.tools.video.video_compose` | `VideoCompose` | ~~VideoComposeTool~~ |
| `storytold_video.tools.audio.tts_selector` | `TTSSelector` | ~~TTSSelectorTool~~ |
| `storytold_video.tools.audio.piper_tts` | `PiperTTS` | ~~PiperTTSTool~~ |
| `storytold_video.tools.analysis.transcriber` | `Transcriber` | ~~TranscriberTool~~ |
| `storytold_video.tools.subtitle.subtitle_gen` | `SubtitleGen` | ~~SubtitleGenTool~~ |

When in doubt, check: `grep "^class " src/storytold_video/tools/<path>.py`

All tools call via `.execute(params_dict)` (returns `ToolResult` with `.success`, `.data`, `.error`), NOT `.run()`.

### Selector Pattern

Three selector tools abstract multi-provider capabilities. **Selectors auto-discover local providers from the registry.** Adding a new local tool automatically makes it available through the selector — no selector code changes needed. When no local tool fits (or the policy rules them out), the selector returns a `host_mcp` route instead of a provider; ask the host for that capability.

| Selector | Routes to | How it discovers |
|----------|-----------|-----------------|
| `tts_selector` | Local tools with `capability="tts"` (Piper); otherwise host MCP `tts` | `registry.get_by_capability("tts")` |
| `image_selector` | Local tools with `capability="image_generation"` (ComfyUI/FLUX, local diffusion, Qwen-Image, stock); otherwise host MCP `image_generation` | `registry.get_by_capability("image_generation")` |
| `video_selector` | Local tools with `capability="video_generation"` (ComfyUI, LTX, Wan, Hunyuan, CogVideo, stock); otherwise host MCP `video_generation` | `registry.get_by_capability("video_generation")` |

Selectors route based on: user preference > policy (no_paid, local_only, no_external_asset_transfer, fully_offline) > availability > discovery order. They adapt input schemas between local providers transparently.

### Hosted Route Priority

When a plan needs hosted generation (a selector returned the `host_mcp` route, or the user named a hosted model or provider), **read `skills/meta/hosted-route-selection.md`** before proposing a server. Hosted generation prefers the multi-model platforms in this order:

**MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud → Replicate**

- For each operation the first **eligible** platform wins, whatever the discovery order; when none of the six qualifies, recommend the best eligible connected specialist.
- An offer is **eligible** only when admission (fresh inventory, live tool, the user's affirmative authorization, policies), the request (binding choices, exact pinned model, required controls), entitlement, a current quote, live capacity and the project budget all check out. A confirmed shortfall is **blocked**; missing or stale evidence is **pending verification**. `storytold_video.native.hosted_routing` applies these checks offline to the evidence the host gathered.
- Same checks for every provider, specialists included. Never spend credits to discover whether a route works; recheck before a sample, a batch or an authorized retry.
- The local selectors never rank vendors, and the `host_mcp` route never names a server. Platform evidence, specialists and scenarios: `docs/PROVIDERS.md` → "Choosing a hosted route".

### Hosted Video: Three Verified Choices First

For hosted **text-to-video, image/reference-to-video and video extension** (`video_generation`, `image_to_video`, `video_extension`, a `host_mcp` hand-off included), the **first reply** leads with up to three models in this fixed order, quotes the whole requested work for each, recommends one, asks which to use, and then **ends and waits**:

| Number | Label | Promise among the verified options for this brief |
|---|---|---|
| **1** | Lowest cost | The lowest total price that clears the brief's measured-quality requirements |
| **2** | Balanced | The largest quality gain relative to the extra cost between 1 and 3 |
| **3** | Best measured quality | The highest comparable result within budget, even when a dearer model exists |

- **Before replying**, run the passive preflight and the permitted read-only checks: catalog pages, live tool schemas, pricing tools or official pricing pages, and balance and plan tools. No uploads, generation, test renders, reservations or downloads while preparing the choices, and no private prompts or assets sent to get a quote.
- **The reply**: the comparison first, then the compact Capability Menu (native, MCP, local), then one selection question. Concepts and the full proposal keep their normal stages. Infer reasonable settings from the brief and state the pricing assumptions; ask only for what a meaningful comparison cannot do without. Never invent authorization, account access or a spending limit.
- **Deterministic**: the host gathers the evidence; `storytold_video.native.hosted_video_choice` validates it, prices the whole work, numbers the options and renders the reply (`compare`, then `render`). Show its output unchanged: names, prices, ranking and claims. If the helper is unavailable or rejects the evidence, explain the blocker. Never show a hand-picked list.
- **The one exception to the platform-first order**: this comparison ranks eligible models across platforms and specialists by measured quality and whole-job cost. Every other operation, the generic router (`decide`, `plan_routes`) and the local selectors keep their order. Taking the first three entries of `decide(...).order` is not this comparison.
- **The pick**: save the list (`ProductionState.offer_choices`) before asking. Even a single option needs an explicit pick, a number or an unambiguous model name (`accept_reply`, whose confirmation the host shows unchanged); a bare "yes" chooses nothing. Choosing a model authorizes no charge or upload.
- **Measured requirements**: quality is the measured pass rate for the brief's task. Required speed, reliability and measured criteria (motion, reference fidelity) are pass/fail checks on the same evaluation; a model without that measurement is not ranked, and speed or reliability is never claimed without one.
- **After the pick**: log it as `provider_selection` (`provider_selection_entry`) and carry it into the production plan. It stays separate from the proposal, budget, `paid_mcp`, `external_asset_transfer` and sample-to-batch approvals. When those are already valid and the choice is still current, proceed with the chosen model without asking the user to choose it again. Before a sample, a batch or an authorized retry, `selection_blockers` must be empty: a quote that states no expiry is read again first, and a changed route, price or setting pauses for fresh approval.
- Onboarding, reference analysis, local-only work, footage editing and other capabilities keep their own paths. In a mixed project, name the shots and the operation each choice covers.

Procedure, evidence format, policy defaults and the ranking rule: `skills/meta/hosted-route-selection.md` → "Hosted video: three verified choices", with a worked example.

## User-Facing Planning Protocol

Before committing to execution, present:

1. `4-5` concept directions when the brief is still open.
2. Recommended pipeline.
3. Recommended tool path.
4. Alternative tool paths that are actually available.
5. Cost estimate and quality tradeoffs (unknown cost is never presented as free; paid MCP calls and external asset transfers need approval).
6. **Music plan** — mandatory for every pipeline that has audio. See below.
7. Production plan by stage.
8. Approval gate before asset generation.

If a user prefers a specific vendor and an admitted MCP server or local tool offers it, surface it directly. Do not hide provider choice.

### Music Plan (Mandatory)

Music is a critical part of any video. **Surface the music situation to the user at proposal/idea time** — do not silently defer it to the asset stage where a failure becomes expensive.

Check music availability in this order and present the options:

1. **User music library:** Check `registry.get_by_capability("music_library")` and inspect `music_library/`. If tracks exist, list durations and let the user pick one.
2. **Royalty-free search:** Check `registry.get_by_capability("music_search")` for configured search/download tools. Report licensing constraints and whether the tool is configured.
3. **Music generation:** Check `registry.get_by_capability("music_generation")` (local) and the host inventory's `music_generation` category (admitted MCP servers). Report status, quota, cost, and quality tradeoffs honestly.
4. **Bring your own:** Note that the user can provide a track (for example from YouTube Audio Library or Jamendo) through the `music_library/` drop path.

**Always present the user with explicit choices:**
- Use a track from their library (which one?)
- Provide a different track (drop it in `music_library/`)
- Generate one (local `comfyui_music` or an admitted MCP server — name the server/model and cost)
- Proceed without music

**If no music source is available:** Tell the user explicitly. Do NOT let this surface as a surprise at the asset stage.

Record the music decision in the proposal/brief artifact so the asset director knows what to do.

## Pipeline Asset Expectations

Each pipeline manifest's `tools_available` field declares what tools a stage can use. Use selectors for multi-provider capabilities — the selector handles routing to whatever is available. Read the pipeline manifest for the authoritative list per stage.

## Stage Agents

Each stage produces one canonical artifact that becomes the contract for the next stage. The stage director skill teaches the agent HOW to produce it.

| Stage | Director Skill | Canonical output | Core quality bar |
|------|---------------|------------------|------------------|
| `idea` | `*-director.md` | `brief` | Clear hook, target platform, duration, tone, and user intent |
| `script` | `*-director.md` | `script` | Structured sections, valid timing, coherent narration |
| `scene_plan` | `*-director.md` | `scene_plan` | Ordered scenes, timings, asset requirements |
| `assets` | `*-director.md` | `asset_manifest` | Provenance, paths, model/tool metadata, scene linkage |
| `edit` | `*-director.md` | `edit_decisions` | Concrete cuts, overlays, subtitle/music decisions |
| `compose` | `*-director.md` | `render_report` | Output paths, encoding profile, verification notes |

Stage contract rules:

- A completed or awaiting-human checkpoint must include the stage's canonical artifact.
- Canonical artifacts must validate against the JSON schema in `src/storytold_video/schemas/artifacts/`.
- Non-canonical outputs such as media files belong in stage-specific directories.
- Tools should record seeds/model versions for reproducibility.

## Reviewer Protocol

The reviewer is a meta skill (`skills/meta/reviewer.md`) — advisory, never directly blocks progression.

- Self-review after every stage execution, before checkpointing.
- Load `review_focus` items from the pipeline manifest for the current stage.
- Maximum two review rounds. After that, pass with warnings and move on.
- Findings categorized: critical (must fix), suggestion (should fix), nitpick (nice-to-have).
- Critical findings -> fix and re-review. Suggestions -> note and proceed.
- Check playbook `quality_rules` as constraints, not suggestions.

## Human Checkpoint Protocol

The checkpoint protocol meta skill (`skills/meta/checkpoint-protocol.md`) teaches the agent when to pause:

- Read `human_approval_default` from the pipeline manifest per stage. **The manifest value is binding** — never re-judge it. `src/storytold_video/state/checkpoint.py` enforces this: a gated stage cannot be written `completed` without `human_approved=True`.
- Typical gated stages: `idea`/`proposal`, `script`, `scene_plan`, **`assets`** (review the generated assets scene-by-scene — the Backlot board's filmstrip — before compose locks them in), and `publish` where the pipeline has one. Most pipelines auto-proceed on `edit` and `compose`, but not all (documentary gates `edit`) — the manifest you loaded is the only authority.
- When approval is required: write the checkpoint as `awaiting_human`, present artifact summary, review findings, and cost snapshot — then **END YOUR TURN**. Doing further pipeline work in the same response is a gate violation.
- **Approval is per-gate.** An early "go ahead" never covers later gates; explicit full-run pre-authorization must be recorded as a `decision_log` entry (`category: "approval_policy"`) to count.
- Wait for human to approve, request revision, or abort.

## Communication Protocol

Agents coordinate through canonical JSON artifacts, checkpoints, pipeline manifests, and the tool registry.

Primary files:

- Artifact schemas: `src/storytold_video/schemas/artifacts/`
- Checkpoint schema: `src/storytold_video/schemas/checkpoints/checkpoint.schema.json`
- Pipeline manifest schema: `src/storytold_video/schemas/pipelines/pipeline_manifest.schema.json`
- Pipeline manifests: `src/storytold_video/resources/pipelines/`
- Style playbooks: `src/storytold_video/playbooks/*.yaml` (validated by `src/storytold_video/schemas/styles/playbook.schema.json`)
- Tool contract: `src/storytold_video/tools/base_tool.py`
- Tool registry: `src/storytold_video/tools/tool_registry.py`
- Stage director skills: `skills/pipelines/<pipeline>/<stage>-director.md`
- Meta skills: `skills/meta/*.md`

Checkpoint rules:

- Checkpoints live at `projects/<project_id>/checkpoint_<stage>.json` (the project workspace — this is what the Backlot board watches).
- `status` may be `completed`, `failed`, `awaiting_human`, or `in_progress`.
- Write an `in_progress` checkpoint on entering each stage; during `assets`/`compose`, refresh `metadata.partial_progress` after each completed scene/asset unit — this powers live progress on the board.
- `completed` and `awaiting_human` checkpoints must include the canonical artifact.
- A gated stage (`human_approval_default: true`) can only be written `completed` with `human_approved=True` — the writer raises a GATE VIOLATION otherwise.
- A `proposal` checkpoint can only be written `completed` when its `proposal_packet.approval.status` is `approved` or `approved_with_changes`; `human_approved=True` alone is not enough. Keep a pending proposal `awaiting_human` and leave `render_runtime` unset until the user approves the native plan.
- Superseded checkpoints are archived automatically to `projects/<project_id>/history/` — stage re-runs never destroy run history.
- Invalid checkpoints or invalid canonical artifacts are contract violations and should fail fast.

Pipeline manifest rules:

- Pipelines are declarative YAML manifests in `src/storytold_video/resources/pipelines/`.
- Stages declare: `skill` (director skill path), `produces`, `tools_available`, `review_focus`, `success_criteria`, `human_approval_default`.
- Adding a new pipeline requires a manifest + stage director skills.

Tool rules:

- Every production tool must inherit from `BaseTool`.
- Tool discovery flows through the registry, not ad hoc imports.
- Support-envelope reporting is the source of truth for capability, status, and resource requirements.

## Style Playbooks

| Playbook | Best For |
|----------|----------|
| `clean-professional` | Corporate, educational, SaaS |
| `premium-minimalist` | Investor updates, expert explainers, product narratives |
| `flat-motion-graphics` | Social media, TikTok, startups |
| `minimalist-diagram` | Technical deep-dives, architecture |
| `anime-ghibli` | Narrative animations, nature-themed stories, emotional storytelling, fantasy visuals |
| `ink-sketch` | Hand-drawn ink-on-white doodle animation; a character that draws itself, walks, dances; contraption explainers. **Style id, not a YAML playbook** — there is no `src/storytold_video/playbooks/ink-sketch.yaml`; route through `skills/creative/animation-pipeline.md` ("Hand-Drawn Ink Doodle Style") |

The YAML playbooks are the files in `src/storytold_video/playbooks/`; `list_playbooks()` in `src/storytold_video/playbooks/playbook_loader.py` is the authoritative list.

For custom, atelier, brand, launch, or hero work, read `skills/meta/taste-direction.md` before choosing a playbook. Carry its `taste_profile` into the proposal so later stages can preserve the design read, visual variance, motion intensity, information density, reference strategy, and anti-patterns.

For physical-product ads, launch films, or promos with generated shots of a specific SKU, also read `skills/creative/commercial-product-video.md` for product references, shot controls, continuity, and final-cut review within the selected pipeline.

### Hand-drawn "doodle" animation → `ink-sketch` (native)

For any brief that wants a **hand-drawn ink doodle** look — "a sketch that comes to life", "a pencil / stick figure that walks or dances", "a little character that acts out the idea", whiteboard-doodle explainers — use the `ink-sketch` style in `skills/creative/animation-pipeline.md` ("Hand-Drawn Ink Doodle Style"): VectorCraft draws the lines, mascot and props, AniCraft animates them (tweens, motion paths, bones, camera moves) and exports a movie, FilmCraft assembles and exports. It is a **style, not a new pipeline**: illustration / contraption pieces run on the `animation` pipeline; a performing character runs on `character-animation` (rig planned with the character tools, animated with AniCraft bones). A self-drawing stroke reveal has no documented native command — look for one live, approximate it, or say so at proposal. To animate a *supplied* drawing with mocap (raster), use **`/animated-drawing`** (`skills/creative/animated-drawing.md`; its setup installs packages and downloads models — ask first). Never hand-tune walk or dance cycles from sine curves.

## Layer Map

storytold-video has three instruction layers (plus the host capability inventory for native apps and MCP servers):

1. `src/storytold_video/tools/`
   What exists, what is available, cost, runtime, fallback, related skills.
2. `skills/`
   How storytold-video wants those tools, native apps (`skills/native/`) and host MCP capabilities used in pipelines.
3. `.agents/skills/`
   Raw technique and model knowledge.

Reading order:

1. registry / tool contract — discover what's available
2. relevant pipeline or creative skill (Layer 2) — know HOW to use it in this context
3. underlying technique/model skill (Layer 3) — **mandatory before calling any generation tool or `video_compose`**

**Prefer skills over source code for tool usage.** Skills exist precisely so you don't need implementation details in the common case. Layer 2 tells you *what* and *when*. Layer 3 tells you *how*. For authoring prompts, choosing parameters, or understanding usage patterns, you should be reading skills — not `.py` files.

**Exception: debugging, audits, and verifying the governance contract.** When a skill and a tool disagree, or when something behaves differently than the skill claims, reading the tool source is fair game — that's often the only way to catch a silent-availability bug or a stale doc string. An audit that refuses to look at the implementation will miss exactly the bugs that matter most. If you do read source to debug, consider whether the finding belongs in a skill update afterward so the next agent doesn't need to repeat the dive.

**Layer 3 is not optional.** Every tool that has Layer 3 knowledge lists it in its `agent_skills` field. These skills contain model-specific prompt engineering, parameter tuning, and quality techniques. Read them before writing prompts. The difference between a generic prompt and a skill-informed prompt is the difference between "usable" and "cinematic." When a hosted model is reached through an admitted MCP server instead of a local tool, the same technique applies: model packs such as `flux-best-practices`, and the Layer 2 prompting guides in `skills/creative/video-gen-prompting.md` and `skills/creative/prompting/`.

Example: Before calling `comfyui_video`, read its `agent_skills` → `comfyui` (workflow contract) and `minimax-h3` (model pack for the local MiniMax H3 workflow) → get the prompt structure, camera direction syntax, and quality keywords that the model responds to best. Before `video_compose`, read `native-filmcraft`.

### Layer 3 skills, by category

The `.agents/skills/` directory is large. When you're not coming in through a tool's `agent_skills` pointer, use this table to find the right file by *what you're trying to do*:

| Category | Skills |
|---|---|
| **Native composition** | `native-filmcraft` (pointer to `skills/native/filmcraft-composition.md` and the FilmCraft app card) |
| **Animation knowledge (generic)** | `gsap-core`, `gsap-timeline`, `gsap-plugins` (SplitText / MorphSVG / DrawSVG / MotionPath / Flip / CustomEase), `gsap-utils`, `gsap-react`, `gsap-performance`, `gsap-scrolltrigger`, `gsap-frameworks`, `framer-motion` (Disney 12 principles), `lottie-bodymovin` (Lottie export) |
| **Character animation** | `character-rigging`, `svg-character-animation`, `pose-library-design`, `canvas-procedural-animation`, `character-animation-qa` |
| **Image generation** | `flux-best-practices`, `comfyui` |
| **Video generation** | `comfyui` (local workflows: `wan2.2`, `minimax_h3_local`, `ltx_2.5_local`), `minimax-h3` (MiniMax H3 prompting); hosted models through an admitted MCP server: `skills/creative/video-gen-prompting.md` |
| **Audio** | No Layer 3 audio packs remain; voice, music and sound effects come from local tools (Layer 2 skills in `skills/creative/`) or admitted host MCP capabilities. SoundCraft's app card covers native mixing |
| **Speech-to-text** | `azure-speech-to-text` (optional cloud STT — tool `azure_stt`), `dashscope` (`dashscope_asr`); `mistral_stt` has no pack; the default offline `transcriber` is covered by `skills/core/whisperx.md` |
| **Avatar / lip-sync** | No Layer 3 packs; local `talking_head` / `lip_sync` (Layer 2 skills) or host MCP `avatar` / `lip_sync` |
| **Capture** | `playwright-recording` (browser flows), `ffmpeg` (inspection and verification only) |
| **Visualization** | `d3-viz` (charts rendered to files; native diagrams are VectorCraft work, see `skills/creative/data-visualization.md`) |
| **Media inspection** | `video-edit` (inspection only), `video-download`, `video-understand`, `visual-style` |

**When in doubt, read the category's meta routing file first:**
- Picking which native app builds an animation, and which technique pack informs it? → `skills/meta/animation-runtime-selector.md` routes between EffectCraft, AniCraft, VectorCraft and FilmCraft, with GSAP, framer-motion, Lottie and D3 as technique references.
- Picking a screen-recording mode? → `src/storytold_video/resources/pipelines/screen-demo.yaml` + `skills/pipelines/screen-demo/idea-director.md` (real capture runs natively; a synthetic terminal animation has no native route, so record a real terminal).

## Quick Lookup

| Question | Where to look |
|----------|---------------|
| What tools exist? | `src/storytold_video/tools/tool_registry.py` and `registry.support_envelope()` |
| What providers are available for a capability? | `registry.capability_catalog()` (local) and the host capability inventory (native apps, admitted MCP servers) |
| What tools exist for a vendor? | `registry.provider_catalog()` |
| How does a tool actually work? | the tool's `usage_location` from the registry |
| How should this pipeline stage behave? | `skills/pipelines/<pipeline>/...` |
| What is the checkpoint/review policy? | `skills/meta/` |

## What Not To Do

- **Do not bypass the pipeline.** Never write ad-hoc scripts to call tools directly. All production goes through pipeline stages with director skills. See Rule Zero.
- **Do not call generation tools without reading their Layer 3 skill.** Check the tool's `agent_skills` field, read the referenced skill, then craft your prompts using that guidance. The same applies to models reached through an admitted MCP server.
- **Do not skip stage director skills.** Before executing any pipeline stage, read its director skill. The skill contains the quality bar, the workflow, and the review criteria.
- Do not hardcode provider names or setup steps. Read local tools from the registry (`install_instructions`, `dependencies`) and remote capabilities from the host inventory.
- Remote generation is MCP-first: use a capability the host has already connected and admitted. Do not ask for, paste, echo or store vendor credentials, and do not add direct API wrappers. If no admitted server offers a capability, say so and offer the local route, a different capability, or a host setup request (connecting a server is the user's or administrator's action).
- Use only a hosted server's generation, upload, job status and balance tools. Never call its payment, top-up, API key or social publishing tools: those are the user's actions.
- For an asynchronous job (submit, then poll), record the returned job id with `CostTracker.record_job` before polling. After an interruption, poll the jobs in `CostTracker.pending_jobs()` before submitting again, so no job is paid for twice. `docs/PROVIDERS.md` ("Using muapi.ai") shows the flow.
- Respect the active policy (`no_paid`, `local_only`, `no_external_asset_transfer`, `fully_offline`) and get the matching approval (`paid_mcp`, `external_asset_transfer`, `model_download`, …) before the call; unknown cost is never free.
- Do not spend credits to find out whether a hosted route works, and do not upload to or generate with a route that is blocked or pending verification (`skills/meta/hosted-route-selection.md`).
- Do not hand-pick hosted video models, prices or quality claims: show the `hosted_video_choice` comparison unchanged, and run only the model the user picked from it.
- Do not begin asset generation before user approval on the production plan.
- Do not hide degraded paths. Record substitutions and blocked options explicitly.
- Do not present a single unavailable tool in isolation. Always show the full capability picture: "X of Y providers configured for this capability."
- Do not skip the Capability Menu at preflight. The user must see what they have AND what they could unlock.
- Do not change provider, model, or render path without telling the user first and getting approval when the change is material.
