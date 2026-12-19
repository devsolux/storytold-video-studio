# storytold-video Architecture

> Last updated: 2026-12-16 | Derived from the code. Counts are snapshots; the tool registry (`registry.discover()`) and `src/storytold_video/resources/native/native_apps.json` are authoritative for what exists.

storytold-video is an **MCP-first, agent-orchestrated video production system**. An AI host (Claude Code, Codex, Cursor, Copilot, etc.) is the orchestrator: it reads pipeline manifests, follows skill instructions, calls Python tools, drives native apps and admitted MCP servers over its own connections, and checkpoints state. There is no runtime Python orchestrator; the agent _is_ the control plane, and it is the single invocation owner of every MCP connection.

Ownership of every responsibility (one owner each) is tabulated in [RESPONSIBILITY_MAP.md](RESPONSIBILITY_MAP.md).

---

## High-Level Flow

```
User gives topic/idea
        |
        v
Discover (passive): host capability inventory, native app status,
                    local tools, pipeline coverage
        |
        v
Enhance: agent reads pipeline manifest (YAML) -> proposal with the native plan,
         costs and the approvals it needs -> user approval
        |
        v
Execute, for each stage:
   1. Agent reads stage-director skill (Markdown)
   2. Agent calls Python tools via the registry, and drives native apps and
      admitted MCP servers through the host's own connections
   3. Python plans deterministically and verifies results from evidence
   4. Agent self-reviews using the meta/reviewer skill
   5. Agent writes checkpoint (JSON) with canonical artifacts
   6. Human approval gate (if the manifest says so)
        |
        v
FilmCraft export, verified by video_compose -> render_report
```

---

## Repository Layout

```
storytold-video/
├── src/storytold_video/
│   ├── backlot/             # Local board server and UI
│   ├── native/              # Catalog, eligibility, inventory and FilmCraft planning
│   ├── planning/            # Provider scoring and shot prompts
│   ├── playbooks/           # Built-in style playbooks and loader
│   ├── resources/
│   │   ├── comfyui/workflows/ # Bundled workflow JSON
│   │   ├── native/          # Reviewed app catalog and binary hashes
│   │   ├── pipelines/       # Pipeline and stage manifests
│   │   └── config.yaml      # Default runtime configuration
│   ├── retrieval/           # Corpus and clip embeddings
│   ├── review/              # Source-media, creative and export checks
│   ├── schemas/             # Artifact, checkpoint, pipeline, style and tool schemas
│   ├── state/               # Checkpoints, attempts, approvals and model-download gates
│   └── tools/               # Registry, local tools, cost ledger and selectors
├── skills/                  # Production, pipeline and native-app instructions
├── .agents/skills/          # Provider and production technique references
├── scripts/                 # Catalog adoption, packaging verification and QA utilities
├── tests/                   # Runtime, contract, packaging and QA tests
└── docs/                    # Guides and archived evidence
```

---

## Core Architectural Principles

### 1. Agent-First Orchestration

There is **no Python orchestrator**. The LLM agent:
- Reads the pipeline manifest to know the stage order
- Reads each stage-director skill for detailed instructions
- Calls tools, drives native apps, evaluates results, makes creative decisions
- Writes checkpoints to persist state between stages

Python provides **tools, persistence, and deterministic planning and verification**. All intelligence lives in skill instructions (Markdown) and pipeline manifests (YAML).

### 2. The Host Owns Every MCP Connection

Python never opens an MCP session and never calls a native app. The host records what it has connected in this session as a `capability_inventory` (schema `src/storytold_video/schemas/artifacts/capability_inventory.schema.json`, stored at `projects/<id>/state/capability_inventory.json`): per server its status, tools, for native apps the live `native_commands` from `command_list`, and for other servers the capability categories plus what is known about `execution`, `cost`, `data_transfer` and user authorization. Python validates it and judges freshness (stale after 2 hours, so it is refreshed before Execute). The inventory is observation data: a tool name never grants authority, and a server name alone never proves which app answers.

### 3. No LLM API Key, No Generation Provider Keys

storytold-video does not call LLM APIs at runtime. The coding assistant running in the user's IDE _is_ the LLM. Remote generation (images, video, TTS, music, avatars, 3D) goes through MCP servers the host has connected; credentials stay with the host. There are no provider-specific API wrappers. See [PROVIDERS.md](PROVIDERS.md).

### 4. Native Apps Make Files; FilmCraft Assembles and Exports

FilmCraft owns the editable timeline and the final export. The other native apps produce durable files that FilmCraft places (or another app consumes). Apps exchange files, never native ids, across apps and sessions. `render_runtime: "native"` is the only composition runtime.

### 5. Local Tools First, Host MCP for the Rest

Generative capabilities in this repository are **local/open-source tools** (free, often GPU-dependent). Selectors rank only local tools and return a structured `{"route": "host_mcp", "capability": ...}` when nothing local fits; the agent then picks a server from the capability inventory under the user's policies (`no_paid`, `local_only`, `no_external_asset_transfer`, `fully_offline`).

### 6. Passive Discovery, Explicit Approval

Discover reads, hashes and asks; it never launches an app, installs, upgrades, registers or downloads anything. Every fix is a proposal the user approves. Paid MCP use, sending user assets to a remote server, local model downloads, in-app downloads, registrations and installs each need their own recorded approval (`src/storytold_video/state/production_state.py`).

---

## Native App Layer

### Catalog

`src/storytold_video/resources/native/native_apps.json` is the single catalog of apps storytold-video may route to, adopted from Storytold v1.6.14 together with its launch rules and the SHA-256 of every reviewed CLI binary. Review and update process: [NATIVE_CATALOG.md](NATIVE_CATALOG.md). App cards (generated, not edited locally) live in `skills/native/apps/`.

| App | Video roles |
|-----|-------------|
| `filmcraft` | Final timeline, editing, titles, captions, transitions, audio mix, final export |
| `soundcraft` | Audio mix, dialogue edit, music arrangement, mastering, stems, silence strip |
| `effectcraft` | Motion graphics, animated titles, compositing, keying, VFX, rendered overlays |
| `photocraft` | Raster assets, layers and masks, still compositing, thumbnails |
| `vectorcraft` | Diagrams, illustration, vector graphics, chart graphics |
| `lightcraft` | Photo colour, RAW development |
| `anicraft` | Vector animation, character animation |
| `gridcraft` | Data tables, data charts |
| `designcraft` | Page layout, document explainers |
| `materialcraft` | PBR materials |
| `texturecraft` | Texture painting |

### Eligibility

An app is routed to only when every link of the evidence chain holds (`src/storytold_video/native/eligibility.py`, reported by `native_app_status`):

1. a host registration (static config, parsed, never executed) names a server and its command;
2. the command is the app's own `<app>-cli`, launched directly with the catalog arguments (launchers, forwarders and remote transports are indirect: excluded and left unchanged);
3. the executable's SHA-256 matches a binary Storytold reviewed, which establishes its version;
4. the launch rules accept that version (roots since, headless since, windowless through; unparseable versions fail closed);
5. the registered root folders exist;
6. the host reports the server connected in a fresh inventory;
7. the operations the plan needs are in the server's live tool and command list.

Fix preference: reuse a verified connection the host already has; otherwise show the one direct registration command for the user to approve; otherwise recommend installing the reviewed release named in the blocker. Never auto-install or pick "the newest" binary.

### Host MCP Capabilities

External MCP servers are classified into capability categories, never providers (`src/storytold_video/native/inventory.py` `CATEGORIES`):

- generative: `image_generation`, `image_edit`, `video_generation`, `image_to_video`, `video_extension`, `tts`, `voice_clone`, `music_generation`, `sound_effects`, `lip_sync`, `avatar`, `upscale`, `background_removal`, `3d_generation`
- specialized: `transcription`, `analysis`, `translation`, `research`, `stock_media`, `source_acquisition`, `3d_scene_rendering`

`policy_admits` judges each entry against the user's constraints, all of which apply: `no_paid` (unknown cost is not free), `local_only` and `fully_offline` (only execution the host verified as local passes), `no_external_asset_transfer`, and the user's authorization.

### Discover Rollup

`registry.discovery_summary(inventory=..., constraints=...)` returns, in presentation order: `native_apps` (eligibility, verified version, blockers with fixes), `composition` (`render_runtime: native`, `timeline_owner: filmcraft`, readiness), `mcp_capabilities` (each judged and `admitted` with a reason), `local_capabilities`, and `local_model_downloads`. There are no provider menus and no API-key setup offers.

---

## The Tool System

### BaseTool Contract

All tools inherit from `BaseTool` (ABC) and declare:

| Field | Purpose |
|-------|---------|
| `name`, `version` | Identity |
| `tier` | CORE, VOICE, ENHANCE, GENERATE, SOURCE, ANALYZE, PUBLISH |
| `capability` | What it does (e.g., `tts`, `image_generation`, `video_post`) |
| `provider` | Which backend (e.g., `piper`, `comfyui`, `selector`, `filmcraft`) |
| `runtime` | LOCAL, LOCAL_GPU, API, HYBRID |
| `stability` | EXPERIMENTAL, BETA, PRODUCTION |
| `dependencies` | Required binaries (`binary:ffprobe`, `cmd:ffmpeg`), env vars (`env:PEXELS_API_KEY`), Python packages |
| `input_schema`, `output_schema` | JSON Schema for inputs/outputs |
| `fallback_tools` | Ordered fallback chain |
| `agent_skills` | Links to Layer 3 knowledge skills |
| `resource_profile` | CPU, RAM, VRAM, disk, network requirements |
| `retry_policy` | Max retries, backoff strategy |

**Required method:** `execute(inputs) -> ToolResult`

`ToolResult` carries: `success`, `data`, `artifacts` (file paths), `error`, `cost_usd`, `duration_seconds`, `seed`, `model`.

Before `execute()` runs, the base class checks `src/storytold_video/state/model_downloads.py`: a call that would fetch uncached weights without a `model_download` approval returns `success: false` with `authorization_required` instead of running.

### Tool Registry

`ToolRegistry` is a singleton that auto-discovers all `BaseTool` subclasses via `pkgutil.walk_packages()`. No manual registration. It knows Python tools only (local inference, stock/source acquisition, analysis, planning); host MCP servers come from the inventory.

Key queries:
- `get_by_capability("tts")` — all TTS tools
- `get_by_provider("comfyui")` — all ComfyUI tools
- `get_available()` — tools whose dependencies are satisfied
- `find_fallback("comfyui_image")` — resolve fallback chain
- `capability_coverage(tools)` / `uncovered_capabilities(tools)` — pipeline coverage per stage
- `discovery_summary(inventory, constraints)` — the Discover rollup above
- `support_envelope()` — full capability report for agent consumption
- `gpu_required_tools()`, `network_required_tools()`

### Selector Pattern

Three selector tools abstract local generation capabilities:

| Selector | Capability | How selection works |
|----------|-----------|---------------------|
| `tts_selector` | Text-to-speech | Ranks discovered local TTS tools by task fit, quality, control, reliability, cost, latency, and continuity |
| `image_selector` | Image generation | Ranks discovered local image tools from the live registry; no hardcoded provider order |
| `video_selector` | Video generation | Ranks discovered local video tools; user preference is respected when explicitly provided, and `STORYTOLD_LOCAL_MODEL` selects the variant of the tool that declares it |

Selectors route based on: user preference when explicitly set, then scored ranking across ready local tools. They adapt input schemas between tools transparently. Stock search tools are not ranked as generators. When nothing local fits, a selector returns `success: false` with a `host_mcp` route naming the inventory capability; it never names a server or asks for an API key.

### Tool Inventory by Category

Module counts per package as of 2026-12-16 (private helpers and `__init__.py` excluded). Do not treat this as a tool list — run `registry.capability_catalog()` or `registry.provider_catalog()` for the live grouping.

| Package | Modules | What lives there |
|---------|---------|------------------|
| `src/storytold_video/tools/analysis/` | 15 | Transcription (Whisper, Azure, Mistral, DashScope), scene detection, frame sampling, video analysis/understanding, visual QA, face tracking, audio probes and energy, composition validator, transcript fetch, video download |
| `src/storytold_video/tools/audio/` | 6 | `piper_tts` + `tts_selector`, `comfyui_music`, royalty-free search (`freesound_music`, `pixabay_music`) and the local `music_library` |
| `src/storytold_video/tools/avatar/` | 2 | Local `lip_sync` (Wav2Lip) and `talking_head` (SadTalker); hosted avatars go through host MCP servers |
| `src/storytold_video/tools/capture/` | 3 | `screen_recorder`, `cap_recorder`, `screen_capture_selector` |
| `src/storytold_video/tools/character/` | 1 | Character planning: specs, SVG rig plans, pose libraries, action timelines, QA |
| `src/storytold_video/tools/enhancement/` | 3 | `upscale`, `bg_remove`, `face_restore` |
| `src/storytold_video/tools/graphics/` | 6 | Local image generation (`local_diffusion`, `qwen_image_21`, `comfyui_image`) + `image_selector`, stock image search |
| `src/storytold_video/tools/native/` | 1 | `native_app_status` |
| `src/storytold_video/tools/publishers/` | 1 | `export_bundle` |
| `src/storytold_video/tools/subtitle/` | 1 | `subtitle_gen` |
| `src/storytold_video/tools/video/` | 13 + 17 stock sources | Local video generation (`wan_video`, `hunyuan_video`, `ltx_video_local`, `cogvideo_video`, `comfyui_video`) + `video_selector`, `video_compose` (native plan/verify), clip retrieval and corpus tools, stock video search, `stock_sources/` (Pexels, Pixabay, Archive.org, NASA, Wikimedia, Unsplash and more) |

Mixing, trimming, stitching, grading, keying, reframing, caption burn-in and diagram rendering are native app operations, not Python tools (see [Native Composition](#native-composition) and [Capabilities Without a Native Route](#capabilities-without-a-native-route)).

---

## Pipeline System

### Pipeline Manifests

Each pipeline is a YAML file in `src/storytold_video/resources/pipelines/` defining:

```yaml
name: animated-explainer
version: "2.0"
category: generated          # talking_head | generated | hybrid | screen_recording | animation | cinematic | documentary | custom
default_checkpoint_policy: guided

orchestration:
  mode: executive-producer
  skill: pipelines/explainer/executive-producer
  budget_default_usd: 2.00
  max_revisions_per_stage: 3

compatible_playbooks:
  recommended: [clean-professional, flat-motion-graphics]

stages:
  - name: research
    skill: pipelines/explainer/research-director
    produces: [research_brief]
    tools_available: []
    checkpoint_required: false
    human_approval_default: false
    review_focus: [...]
    success_criteria: [...]
  # ... through publish
  - name: compose
    skill: pipelines/explainer/compose-director
    produces: [render_report, final_review]
    required_tools: [video_compose]
    tools_available: [video_compose, frame_sampler, visual_qa]
    native_apps:
      - {app: filmcraft, role: timeline_and_export, required: true}
      - {app: soundcraft, role: audio_mix, required: false}
```

Per stage (and sub-stage), `native_apps: [{app, role, required}]` names apps from the catalog and `host_mcp_capabilities: [{capability, role, required}]` names inventory categories (schema `src/storytold_video/schemas/pipelines/pipeline_manifest.schema.json`). `src/storytold_video/pipeline_loader.py` `_check_native_needs` rejects an unknown app id or category at load time; `get_stage_native_apps` and `get_stage_host_mcp_capabilities` return a stage's needs, alongside `get_stage_tools`. `required: true` blocks the stage without that app (or, for a capability, without an admitted server or a listed local tool); `false` is a route the proposal may choose. Declaring a need never installs, registers or launches anything. Every compose stage requires `video_compose` and FilmCraft.

### Available Pipelines

| Pipeline | Category | Description |
|----------|----------|-------------|
| `animated-explainer` | generated | Research-first explainer with narration, visuals, music; VectorCraft/EffectCraft/AniCraft builds, FilmCraft assembly |
| `animation` | animation | Motion graphics, diagram-led explainers, kinetic typography, doodle animation |
| `avatar-spokesperson` | custom | Presenter-led avatar videos (local lip sync / talking head or admitted `avatar` / `lip_sync` MCP servers) |
| `character-animation` | animation | Reusable rigged characters: local planning tools, rigs animated in AniCraft or EffectCraft (beta) |
| `cinematic` | cinematic | Trailer, teaser, mood-driven edits |
| `clip-factory` | custom | Batch short-form clips from long source (beta) |
| `documentary` | documentary | Retrieval-first thematic film cut from a CLIP-indexed corpus of free stock footage and open archives (beta) |
| `hybrid` | hybrid | Source footage + designed or generated support visuals |
| `localization-dub` | custom | Subtitle, dub, and translate existing video (beta) |
| `podcast-repurpose` | custom | Podcast highlights to video (beta) |
| `screen-demo` | screen_recording | Software screen recordings and walkthroughs |
| `talking-head` | talking_head | Footage-led speaker videos (beta) |
| `framework-smoke` | custom | Minimal smoke test for framework validation |

### Standard Stage Progression

Most production pipelines follow a canonical 8-stage flow:

```
research → proposal → script → scene_plan → assets → edit → compose → publish
```

Footage-led pipelines start at `idea` instead of `research`/`proposal`. Each stage:
1. Has a **stage-director skill** (Markdown instructions for the agent)
2. Declares **tools_available** (what the agent can call) and its **native_apps** / **host_mcp_capabilities**
3. **Produces** one or more canonical artifacts
4. Has **review_focus** criteria and **success_criteria**
5. Can require **human approval** before proceeding

The planning stage presents the **native plan**: which native app, admitted MCP capability or local tool produces which file, that FilmCraft assembles and exports, who owns the audio mix, the `composition_mode`, the music plan, costs and approvals, and any blocked capability stated plainly. Specialized pipelines may insert domain-specific stages. For example, `character-animation` adds `character_design` and `rig_plan` before `scene_plan`; its character shots are rendered by AniCraft or EffectCraft and the deliverable is FilmCraft's export at `projects/<project-name>/renders/final.mp4`.

---

## Native Composition

`render_runtime` is locked at proposal (`proposal_packet.production_plan.render_runtime`) and carried unchanged into `edit_decisions`; it is always `"native"`, the only value the schemas accept. `renderer_family` (the creative grammar) is locked at proposal too. `composition_mode` is its own logged decision: `templated` reuses native recipes (FilmCraft `graphics.newText` titles, standard transitions, caption import); `atelier` realises bespoke art direction as fresh assets from native apps or admitted MCP generation, then assembles them in FilmCraft, at the cost of more iteration.

### The Compose Loop

`video_compose` never renders. The skill is `skills/native/filmcraft-composition.md`.

1. **`plan`** — approved `edit_decisions` + asset manifest + `profile` or `sequence` → `renders/native_composition_plan.json`: ordered FilmCraft calls with exact integer-frame timing (254,016,000,000 ticks per second, `src/storytold_video/native/timeline.py`), `{"$media": ...}` / `{"$clip": ...}` placeholders instead of native ids, the tools and commands it needs, and blockers instead of a degraded plan (missing media, source ranges longer than the file, unsupported transitions). The pre-compose creative gates run here: delivery promise, `renderer_family` present, slideshow risk. With an inventory, the plan is bound to FilmCraft's binary hash, version and command set.
2. **`preflight`** with the plan and a fresh inventory — FilmCraft eligible (and SoundCraft when it owns the mix), every required command in the live `command_list`, and no drift from the plan's binding (a changed app invalidates only that plan).
3. **The host executes** the steps in order through its own direct FilmCraft connection (`media_import`, `command_run` for `file.newSequence`, `timeline.place`, transitions, gain, ducking, captions, `effects.setParam`, …), records every result verbatim, previews with `render_frame`, saves with `file.saveAs`, checks `media.findMissing` is empty, exports with `file.exportMedia` (`wait: true`), and reopens with `file.open` + `sequence_inspect`. Each call is a task attempt in `src/storytold_video/state/production_state.py`; an interrupted call is `unknown` until reconciled from evidence (the file and its hash, `jobs.list`).
4. **`verify`** with the receipts — deterministic gates (`pre_export_media`, `export_result`, `file`, `probe`, `reopen`, `spot_frames`, `freshness`) give `verified`, `incomplete` or `failed`. An export whose result lists `offlineMedia` (MEDIA NOT FOUND placeholders) **failed**, even if the job finished. On success it writes `renders/final_review.json` (post-render self-review) and `renders/render_report.json`. Only `verified` is reported as a finished export, and it is not a quality approval.

Audio: with `audio_mix_owner: filmcraft` the plan places narration, music and sfx on A1–A3 with `clip.audioGain`, fades and `essentialSound.generateDucking`; with `soundcraft`, SoundCraft bounces the mix (reporting loudness) and FilmCraft places that one file (`audio_mix_path`). In-app model downloads (FilmCraft `tts.downloadVoices`, `transcript.downloadModel`) are never part of a plan and need a `native_download` approval. Command ids in plans are limited to those confirmed live (`src/storytold_video/native/filmcraft.py` `COMMANDS`); effect and parameter names are read live (`effects.list`, `sequence_inspect`). Evidence of a live end-to-end run: `docs/evidence/native-e2e-20261216/`.

### Capabilities Without a Native Route

`render_runtime` has exactly one value, `native`, and `video_compose` has exactly three operations: `preflight`, `plan` and `verify`. Remote generation runs only through MCP servers the host has connected and the user's policies admit.

Some capabilities have no native route today. They are stated at proposal as a current limitation, with the alternative:

- equation/math animation and 3D scene rendering: supply rendered plates (EXR/PNG sequence or MOV) and place them in FilmCraft;
- synthetic terminal animation: record a real terminal (`screen_recorder` / `cap_recorder`);
- animated word-by-word captions: author caption plates in EffectCraft/AniCraft, or use FilmCraft's caption style;
- automatic beat sync: analyse the track with `audio_energy` and place cuts on its sections;
- landmark-driven eye retouch: supply retouched plates.

See the [capability matrix](CAPABILITY_MATRIX.md) for composition status and
evidence, and the [provider guide](PROVIDERS.md) for host MCP and local tool discovery.

---

## Checkpoint System

Checkpoints persist pipeline state as JSON at `projects/<project_id>/checkpoint_<stage>.json` (the projects root is `src/storytold_video/paths.py`; the Backlot board watches it). Superseded checkpoints are archived to `projects/<project_id>/history/`.

```json
{
  "version": "1.0",
  "project_id": "my-video",
  "pipeline_type": "animated-explainer",
  "stage": "script",
  "status": "completed",
  "timestamp": "2026-03-28T10:00:00Z",
  "checkpoint_policy": "guided",
  "human_approval_required": true,
  "human_approved": true,
  "artifacts": { "script": { ... } },
  "review": { ... },
  "cost_snapshot": { ... }
}
```

**Status values:** `in_progress` | `awaiting_human` | `completed` | `failed`

**Checkpoint policies:**
- `guided` — checkpoint at key creative stages, auto-proceed on mechanical ones
- `manual_all` — human approval at every stage
- `auto_noncreative` — auto-proceed unless stage is creative (assets, edit)

The manifest's `human_approval_default` is binding: a gated stage cannot be written `completed` without `human_approved=True`, and a `proposal` checkpoint completes only when `proposal_packet.approval.status` is `approved` or `approved_with_changes`. `completed` and `awaiting_human` checkpoints must carry the stage's canonical artifact.

**Functions:** `init_project()`, `write_checkpoint()`, `read_checkpoint()`, `get_latest_checkpoint()`, `get_completed_stages()`, `get_next_stage()`

### Canonical Artifacts (20 schemas in `src/storytold_video/schemas/artifacts/`, all JSON-schema validated)

| Artifact | Stage | Contains |
|----------|-------|----------|
| `research_brief` | research | Landscape analysis, data points, audience insights, angles |
| `proposal_packet` | proposal | Concept options, production plan (native plan, `render_runtime`), cost estimates, approval gate |
| `brief` | idea | Title, hook, key points, tone, style, platform, duration |
| `script` | script | Timestamped sections with enhancement cues, pronunciation guides |
| `scene_plan` | scene_plan | Scene definitions with type, description, timing |
| `asset_manifest` | assets | Produced assets with path, source tool / app / MCP server, scene association |
| `edit_decisions` | edit | `render_runtime`, `renderer_family`, `composition_mode`, cuts, overlays, audio, subtitles |
| `render_report` | compose | Output metadata (format, resolution, duration), native plan and verification refs |
| `publish_log` | publish | Platform publication entries with status |
| `review` | (any) | Reviewer feedback and approval records |
| `cost_log` | (any) | Budget tracking entries |
| `decision_log` | (any) | Append-only audit trail of every meaningful production choice (the Backlot Decisions rail) |
| `final_review` | compose | Structured self-review of the rendered output |
| `source_media_review` | (pre-idea) | Review of user-supplied media, written before the first planning stage |
| `video_analysis_brief` | (pre-idea) | Structured analysis of a reference video from `video_analyzer`; optional `observations` (content hash, verified timebase, shots, events, audio layers, unknowns) for a remake |
| `remake_plan` | proposal → compose | Opt-in remake: each observed moment preserved, adapted or omitted, linked stage by stage to script sections, scenes, assets and cuts, with anchors and ordering (`docs/REFERENCE_REMAKE.md`) |
| `character_design` | character-animation | Character definitions for rigged animation |
| `rig_plan` | character-animation | Rig parts, pivots, layers, constraints, views |
| `pose_library` | character-animation | Named reusable poses, expressions, transition hints |
| `action_timeline` | character-animation | Timed character actions and poses compiled for animation |
| `character_qa_report` | character-animation | Rig integrity, motion, and render-readiness review |

Not stage artifacts, but part of the project state: `capability_inventory` (host observation, `projects/<id>/state/`), `production_state.json` (same folder), and the native plan, verification and receipts under `renders/`.

---

## Review, Decisions and Approvals

- **Reviewer** (`skills/meta/reviewer.md`) runs after every stage, before checkpointing: advisory, `review_focus` from the manifest, at most two rounds; findings are critical / suggestion / nitpick. A silent `render_runtime` change is a critical finding.
- **Decision log** is append-only history. A changed choice (provider, model, voice, native app, music) is re-logged with the same `category` and `subject`, the superseded option moved to `options_considered`. `composition_mode` and the native plan are logged decisions; there is no runtime choice to log.
- **Approvals** live in `src/storytold_video/state/production_state.py` (`proposal`, `budget`, `paid_mcp`, `external_asset_transfer`, `model_download`, `native_download`, `registration`, `install`, `publish`). Approval is per gate; an early "go ahead" never covers later gates unless full-run pre-authorization is logged (`category: "approval_policy"`). Revising an asset (new SHA-256) invalidates the approvals scoped to the old one and marks the tasks that used it, and their dependants, stale.

---

## Budget Governance

The `CostTracker` enforces spending controls across the pipeline.

### Lifecycle

```
estimate(tool, operation, $) → entry_id
        |
reserve(entry_id)          # locks budget
        |
reconcile(entry_id, $)     # records actual spend
```

### Budget Modes

| Mode | Behavior |
|------|----------|
| `observe` | Track costs, no enforcement |
| `warn` | Log warnings on overruns, allow execution |
| `cap` | Reject operations that exceed remaining budget |

### Controls
- **Total budget** (default: $10.00)
- **Reserve holdback** (default: 10%) — kept as safety margin
- **Single-action approval threshold** (default: $0.50) — pause for approval above this
- **New paid tool approval** — first-time use of any paid tool requires confirmation
- Persists to `cost_log.json` per project; `production_state.json` only references entry ids

Cost estimates for remote work come from the registry, `estimate_cost`, or the MCP server's own reported cost. Unknown cost is never treated as free: such a server is excluded under `no_paid` and otherwise needs the same `paid_mcp` approval as a paid one.

---

## 3-Layer Knowledge Architecture

```
Layer 3: .agents/skills/          External technique knowledge (38 packs)
         "How the technique works"     Model prompting, ComfyUI, GSAP/Lottie/D3 principles,
                                       character animation, FFmpeg inspection, native-filmcraft pointer
              ^
              | agent_skills[] references
              |
Layer 2: skills/                  storytold-video conventions
         "How this project uses it"    Pipeline integration, native loop, app cards, quality checklists
              ^
              | stage skill references
              |
Layer 1: src/storytold_video/tools/ + src/storytold_video/resources/native/native_apps.json + src/storytold_video/resources/pipelines/
         "What exists and when to use it"  BaseTool contracts, reviewed native apps, pipeline manifests
```

Each tool's `agent_skills[]` field links Layer 1 to Layers 2 and 3. For example:
- `video_compose.agent_skills = ["native-filmcraft"]` (points to `skills/native/filmcraft-composition.md` and the FilmCraft app card)
- `image_selector.agent_skills = ["comfyui", "flux-best-practices"]`

Model-specific prompting packs apply when an admitted MCP server or a local route offers that model.

---

## Configuration

### src/storytold_video/resources/config.yaml

```yaml
llm:
  provider: anthropic
  temperature: 0.7
  max_tokens: 4096

budget:
  mode: warn
  total_usd: 10.00
  reserve_pct: 0.10
  single_action_approval_usd: 0.50

checkpoint:
  policy: guided
```

All config is validated via Pydantic models in `src/storytold_video/config_model.py`. Project workspaces (artifacts, assets, renders, state, checkpoints) live under `projects/<id>/`. The deliverable's encoding is not taken from `src/storytold_video/resources/config.yaml`: the plan's `file.exportMedia` step uses the sequence size and fps (from the media profile) plus `export_overrides`.

### Environment Variables (.env)

Only local tools and stock/source tools read environment variables:

| Variable | Used By | Purpose |
|---------|---------|---------|
| `PEXELS_API_KEY` | pexels_image, pexels_video | Stock media |
| `PIXABAY_API_KEY` | pixabay_image, pixabay_video, pixabay_music | Stock media and music |
| `FREESOUND_API_KEY` | freesound_music | Freesound audio search |
| `UNSPLASH_ACCESS_KEY` | stock sources (corpus_builder, direct_clip_search) | Stock images |
| `AZURE_SPEECH_KEY` + `AZURE_SPEECH_REGION` | azure_stt | Optional Azure AI Speech cloud transcription |
| `DASHSCOPE_API_KEY` | dashscope_asr | Optional DashScope ASR |
| `MISTRAL_API_KEY` | mistral_stt | Optional Mistral speech-to-text |
| `HF_TOKEN` | transcriber, gated model downloads | Speaker diarization, gated Hugging Face models |
| `QWEN_IMAGE_21_PATH` | qwen_image_21 | Local Qwen Image 2.1 weights |
| `COMFYUI_SERVER_URL` / `COMFYUI_VIDEO_SERVER_URL` | comfyui_* | Local ComfyUI server |
| `STORYTOLD_LOCAL_ENABLED` | local video tools | Enable local GPU generation |
| `STORYTOLD_LOCAL_MODEL` | video_selector (wan, hunyuan, ltx, cogvideo) | Preferred local model variant, passed as `model_variant` |

No API key is required to start. Credentials for remote generation belong to the MCP servers the host has connected.

---

## Visual Style System

Style playbooks in `src/storytold_video/playbooks/` define visual language for pipelines:

- `clean-professional.yaml` — Corporate, polished look
- `premium-minimalist.yaml` — Investor updates, expert explainers, product narratives
- `flat-motion-graphics.yaml` — Modern flat design
- `minimalist-diagram.yaml` — Technical, minimal diagrams
- `anime-ghibli.yaml` — Narrative, nature-themed, fantasy visuals

Loaded by `src/storytold_video/playbooks/playbook_loader.py` (`list_playbooks()` is authoritative). Each pipeline declares `compatible_playbooks` in its manifest. Validated against `src/storytold_video/schemas/styles/playbook.schema.json`.

---

## Media Profiles

Platform-specific render configurations in `src/storytold_video/native/media_profiles.py`. `video_compose` `plan` takes the sequence width, height and fps from the named profile (an explicit `sequence` overrides it):

| Profile | Resolution | Aspect | Notes |
|---------|-----------|--------|-------|
| `youtube_landscape` | 1920x1080 | 16:9 | Standard YouTube |
| `youtube_4k` | 3840x2160 | 16:9 | 4K YouTube |
| `youtube_shorts` | 1080x1920 | 9:16 | Max 60s |
| `instagram_reels` | 1080x1920 | 9:16 | Max 90s |
| `instagram_feed` | 1080x1080 | 1:1 | Square |
| `tiktok` | 1080x1920 | 9:16 | Vertical |
| `linkedin` | 1920x1080 | 16:9 | Landscape |
| `cinematic` | 2560x1080 | 21:9 | Ultrawide, 24 fps |
| `generic_hd` | 1920x1080 | 16:9 | Default HD |

Each profile also specifies codec, audio codec, CRF, pixel format, max file size, max duration, and caption format.

---

## Test Architecture

```
tests/
├── backlot/    # Board server, state and UI
├── contracts/  # Tool and artifact contracts, schemas, skill citations
├── eval/       # Golden scenario replay
├── lib/        # Shared runtime behavior
├── native/     # App eligibility, FilmCraft plan and verification, production state
├── packaging/  # Package layout, wheel contents and relocated workspaces
├── pipelines/  # Pipeline behavior
├── qa/         # Fixture-based production and visual checks
├── styles/     # Style playbooks
└── tools/      # Individual tools and selector routing
```

**Contract tests** verify every tool satisfies the `BaseTool` contract, every manifest names registered tools and valid native needs, and every skill or doc cites paths and tool examples that exist.

**Native tests** run without any native app: plans and verification are judged from fixtures and recorded receipts. Live FilmCraft evidence is kept in `docs/evidence/native-e2e-20261216/`.

**QA tests** (`tests/qa/`) check playbook design intelligence and walk an explainer end to end with ffmpeg-generated fixtures; compose stops at the native plan because executing it needs the host's FilmCraft connection.

**Eval harness** (`tests/eval/replay_harness/`) replays golden scenarios with tolerance-based comparison for stochastic outputs.

---

## System Dependencies

**Required:**
- Python 3.11 or newer. `make ci-matrix` ([local checks](../CONTRIBUTING.md#local-checks)) tests the
  core package on Python 3.11 through 3.15 and verifies the built wheel.
- FFmpeg / ffprobe (analysis tools and export verification; never used to compose the deliverable)
- For composition: FilmCraft installed by the user as a Storytold-reviewed release and registered directly with the AI host

**Optional (extend capabilities):**
- The other native apps in the catalog (SoundCraft, EffectCraft, VectorCraft, PhotoCraft, LightCraft, AniCraft, ...)
- MCP servers for remote generation, connected in the AI host
- GPU + CUDA, or [Apple Silicon MPS](APPLE_SILICON_MPS.md), for local video/image generation
- Piper (offline TTS), faster-whisper (local transcription), a local ComfyUI server

[pyproject.toml](../pyproject.toml) defines the core package and the `dev`, `gpu`
and `tts` extras. See the [installation matrix](../README.md#optional-extras)
for GPU wheel sources and Piper compatibility.

---

## Key Design Decisions

1. **No runtime orchestrator** — The LLM agent reads YAML + Markdown and drives everything. This makes the system debuggable (just read the skill) and model-agnostic.

2. **The host is the single invocation owner** — Python never holds an MCP connection, so there is no second session, gateway or bridge that could duplicate or race a native call.

3. **Native apps over re-implementation** — FilmCraft owns the timeline and export; other apps own their crafts and hand over files. One owner per responsibility ([RESPONSIBILITY_MAP.md](RESPONSIBILITY_MAP.md)).

4. **Checkpoint-based resumption** — Any stage can fail and the pipeline resumes from the last checkpoint. No re-running completed stages; interrupted native or paid calls are reconciled from evidence before any retry.

5. **Schema-validated artifacts** — Every stage output is validated against a JSON Schema before the checkpoint is written. Prevents garbage propagation.

6. **Evidence over claims** — Exports are judged by deterministic gates on the file, the reopened project and the receipts. A finished job or a non-empty file is never proof.

7. **Budget and approvals as first-class concepts** — Cost estimation before execution, budget reservation and reconciliation, and recorded approvals for paid, uploading or downloading steps. The agent cannot silently overspend or transfer user assets.

8. **Selector pattern over hard-coded providers** — Capabilities degrade gracefully. No ready local tool? The selector returns a `host_mcp` route so the agent can use a host-connected MCP server that the user's policies allow.

9. **Skills over code for intelligence** — Creative decisions, quality checklists, review criteria, and prompt templates live in Markdown skills, not Python. This means the agent's behavior can be tuned by editing text files, not code.
