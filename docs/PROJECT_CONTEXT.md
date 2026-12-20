# storytold-video - Shared Project Context

This is the single source of truth for project architecture and conventions. The agent entry files (CLAUDE.md; AGENTS.md, which Codex, GitHub Copilot, Cursor and other agents read; `.cursor/rules/` and `.windsurfrules`) point to `docs/AGENT_GUIDE.md`, which links here, instead of duplicating this content.

## Identity

storytold-video is an MCP-first, instruction-driven video production system. Its native-app catalog, launch rules and workspace logic are adopted from Storytold v1.6.14 (`docs/NATIVE_CATALOG.md`).

## Architecture: Discover -> Enhance -> Execute (Agent-First)

The AI agent IS the intelligence. It reads pipeline manifests and skills, makes every creative decision, and is the single invocation owner of every MCP connection. **Python = tools + persistence + deterministic planning and verification.** Python never opens an MCP connection and holds no orchestration logic, creative decisions or checkpoint policy.

```
Discover  passive: host capability inventory + native app status + local tools
          (nothing is launched, installed, registered or downloaded)
Enhance   pipeline manifest -> stage director skill -> proposal (native plan, costs) -> approvals
Execute   the host drives native apps (FilmCraft owns the timeline and export) and admitted
          MCP servers over its own connections; local tools run in Python
          -> verify from evidence -> self-review -> checkpoint -> human approval
```

**No Python orchestrator, no Python reviewer, no MCP client in Python.** The agent drives the pipeline.

## Production Model

- **Native apps make files; FilmCraft assembles them.** The reviewed catalog is `src/storytold_video/resources/native/native_apps.json`: filmcraft, soundcraft, effectcraft, photocraft, vectorcraft, lightcraft, anicraft, gridcraft, designcraft, materialcraft, texturecraft. FilmCraft owns the editable timeline and the final export. The others produce durable files that FilmCraft places (or another app consumes): SoundCraft mix bounces, EffectCraft/AniCraft motion renders, VectorCraft diagrams and cards, PhotoCraft/LightCraft stills, GridCraft data charts, DesignCraft layouts, MaterialCraft/TextureCraft PBR materials and textures. Apps exchange files, never native ids.
- **One runtime.** `render_runtime: "native"` is the only value the schemas accept (`src/storytold_video/native/runtime_policy.py`, enforced on checkpoint write by `src/storytold_video/state/checkpoint.py`). There is no runtime to choose; the proposal presents the native plan. What each capability uses, and what has no native route yet: `docs/CAPABILITY_MATRIX.md`.
- **`video_compose` plans and judges; it never renders.** Operations: `preflight` (FilmCraft, plus SoundCraft when it owns the mix: eligibility and the live `command_list`), `plan` (approved edit -> `renders/native_composition_plan.json` with exact integer-frame timing), `verify` (host receipts + export -> deterministic gates, `final_review`, `render_report`). Those three are the only operations. The host executes the plan through its own direct FilmCraft connection. Loop: `skills/native/filmcraft-composition.md`.
- **Remote generation only through admitted host MCP servers.** The host records what it has connected in a `capability_inventory` (`src/storytold_video/schemas/artifacts/capability_inventory.schema.json`). Capabilities are named by category (`src/storytold_video/native/inventory.py` `CATEGORIES`, e.g. `video_generation`, `tts`, `music_generation`, `3d_generation`) and admitted under the user's policies `no_paid`, `local_only`, `no_external_asset_transfer`, `fully_offline`; unknown cost is never free. No provider-specific Python wrappers, no API-key setup (`docs/PROVIDERS.md`). Among admitted servers the host prefers MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud → Replicate, then specialists, choosing only routes whose plan, quote, capacity and budget evidence makes them eligible (`skills/meta/hosted-route-selection.md`, `src/storytold_video/native/hosted_routing.py`). For hosted video models the first reply instead puts three verified choices, ranked by measured quality and whole-job cost, to the user (`src/storytold_video/native/hosted_video_choice.py`).
- **Local tools stay** for local inference, source acquisition and analysis. Selectors (`tts_selector`, `image_selector`, `video_selector`) rank local tools only and return `success: false` with `{"route": "host_mcp", "capability": ...}` when nothing local fits.
- **Approvals and durable state** live in `src/storytold_video/state/production_state.py`: approvals (`proposal`, `budget`, `paid_mcp`, `external_asset_transfer`, `model_download`, `native_download`, `registration`, `install`, `publish`), tasks with numbered attempts (an interrupted call is `unknown` until reconciled from evidence), and assets by SHA-256. Uncached local weights are gated at Execute by `src/storytold_video/state/model_downloads.py`.
- **FFmpeg/ffprobe are for analysis and verification only**, never for composing, mixing, captioning or encoding the deliverable.

## Source of Truth

- **Agent guide & contract:** `docs/AGENT_GUIDE.md` (pipeline selection, Discover, native composition, protocols)
- **Responsibility map:** `docs/RESPONSIBILITY_MAP.md` (one owner per responsibility)
- **Skill index:** `skills/INDEX.md`
- **Tool registry:** `src/storytold_video/tools/tool_registry.py` (local tools; `discovery_summary()` for Discover)
- **Native app catalog:** `src/storytold_video/resources/native/native_apps.json` (review and update process: `docs/NATIVE_CATALOG.md`)
- **Pipeline manifests:** `src/storytold_video/resources/pipelines/` (schema: `src/storytold_video/schemas/pipelines/pipeline_manifest.schema.json`)
- **Artifact schemas:** `src/storytold_video/schemas/artifacts/`
- **Style playbooks:** `src/storytold_video/playbooks/*.yaml` (schema: `src/storytold_video/schemas/styles/playbook.schema.json`)
- **Stage director skills:** `skills/pipelines/<pipeline>/<stage>-director.md`
- **Native skills:** `skills/native/` (`filmcraft-composition.md` is hand-written; `apps/*.md`, `cross-app-handoff.md`, `safety.md`, `single-app.md` are generated from Storytold — edit upstream or the adoption script, not the copies)
- **Meta skills:** `skills/meta/*.md` (reviewer, checkpoint-protocol, onboarding, taste-direction, bespoke-composition, animation-runtime-selector, hosted-route-selection, skill-creator)
- **Architecture deep-dive:** `docs/ARCHITECTURE.md`

## Knowledge Architecture (3 Layers)

```
Layer 1: src/storytold_video/tools/tool_registry.py + src/storytold_video/resources/native/native_apps.json → "What exists" (local tools; reviewed native apps)
Layer 2: skills/                    → "How storytold-video uses them" (pipelines, native loop, app cards)
Layer 3: .agents/skills/            → "How the technique works" (model prompting, animation principles, inspection)
```

Each tool's `agent_skills[]` field bridges Layer 1 → Layer 3 (e.g. `video_compose` → `native-filmcraft`). Host MCP servers are not in the registry; they come from the host's capability inventory. See `skills/INDEX.md` for the mapping.

## Key Patterns

- **Pipeline state machine:** `research -> proposal -> script -> scene_plan -> assets -> edit -> compose -> publish` (footage-led pipelines start at `idea`; specialized pipelines insert stages)
- **Instruction-driven stages:** Each stage has a director skill (MD) that teaches the agent HOW
- **Pipeline manifests:** Declarative YAML defining stages, skills, tools, review focus, approval gates, and per stage the native apps and host MCP capabilities it needs:
  ```yaml
  native_apps:
    - {app: filmcraft, role: timeline_and_export, required: true}
    - {app: soundcraft, role: audio_mix, required: false}
  host_mcp_capabilities:
    - {capability: video_generation, role: motion_clips, required: false}
  ```
  `app` must be a catalog id and `capability` an inventory category; `src/storytold_video/pipeline_loader.py` `_check_native_needs` rejects anything else. Read them with `get_stage_native_apps` / `get_stage_host_mcp_capabilities`. Declaring a need never installs, registers or launches anything.
- **Capability-first tool design:** Each generation family exposes a selector over explicit local tools; remote generation goes through host-connected MCP servers (see `docs/PROVIDERS.md`)
  - Example: `tts_selector` + `piper_tts`
  - Example: `video_selector` + `wan_video` / `hunyuan_video` / `ltx_video_local` / `cogvideo_video` / `comfyui_video`
- **Composition authoring mode:** `templated` (native recipes) or `atelier` (bespoke assets from native apps or admitted MCP generation), its own proposal decision (`category: "composition_mode"`); `renderer_family` is locked at proposal and carried into the edit
- **Style playbooks:** YAML defining visual language, typography, motion, audio, asset generation constraints
- **Artifacts are canonical:** `brief`, `script`, `scene_plan`, `asset_manifest`, `edit_decisions`, `render_report`, `publish_log`; the host's observations go in `capability_inventory`
- **Every tool inherits from `src/storytold_video/tools/base_tool.py`** (ToolContract)
- **Checkpoint policy** lives in the pipeline manifest (`human_approval_default` per stage, binding) + `skills/meta/checkpoint-protocol.md`
- **Decision log** is append-only; a changed choice is re-logged with the same `category` and `subject`
- **Reviewer** is a meta skill (`skills/meta/reviewer.md`), advisory, max 2 rounds
- **Cost tracker** (`src/storytold_video/tools/cost_tracker.py`) manages budget: estimate -> reserve -> reconcile; paid MCP use also needs a `paid_mcp` approval
- **Canonical artifacts** validated against JSON schemas in `src/storytold_video/schemas/artifacts/`

## Key Files

| File | Purpose |
|------|---------|
| `pyproject.toml` | Package metadata and every Python dependency (extras `dev`, `gpu`, `tts`); `make install-dev` installs it editable |
| `src/storytold_video/paths.py` | Every location: packaged resources, and the writable workspace (`STORYTOLD_VIDEO_WORKSPACE`, default the checkout, else `~/storytold-video` on every OS; `STORYTOLD_VIDEO_PROJECTS_DIR`, default `<workspace>/projects`) |
| `src/storytold_video/resources/config.yaml` | Global configuration (a workspace `config.yaml`, when present, overrides it) |
| `src/storytold_video/resources/native/native_apps.json` | Reviewed native app catalog (11 apps), launch rules, reviewed binary SHA-256s, adopted from Storytold v1.6.14 |
| `src/storytold_video/config_model.py` | Runtime config loader (Pydantic) |
| `src/storytold_video/state/checkpoint.py` | Checkpoint writer/reader, approval gates, decision log; refuses any `render_runtime` other than `native` on write |
| `src/storytold_video/pipeline_loader.py` | Pipeline manifest loader + helpers (`get_stage_tools`, `get_stage_native_apps`, `get_stage_host_mcp_capabilities`) |
| `src/storytold_video/state/production_state.py` | Tasks, attempts, unknown-outcome reconciliation, approvals, assets by SHA-256 |
| `src/storytold_video/state/model_downloads.py` | Execute-time approval gate for uncached local model weights |
| `src/storytold_video/native/catalog.py` | Catalog loader, launch rules (roots, headless, windowless), binary identity by SHA-256 |
| `src/storytold_video/native/registration.py` | Passive read of host MCP registrations (direct vs indirect); never executes anything |
| `src/storytold_video/native/eligibility.py` | Per-app routing decision: registration → identity → launch rules → roots → connection → commands |
| `src/storytold_video/native/inventory.py` | Host capability inventory: validation, freshness, `CATEGORIES`, `policy_admits` |
| `src/storytold_video/native/hosted_routing.py` | Host guidance for hosted routes: eligible / blocked / pending labels and the MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud → Replicate order, from evidence the host gathered (no MCP client, no model list) |
| `src/storytold_video/native/hosted_video_choice.py` | The first reply for hosted video: validates catalog, quote and evaluation evidence, prices the whole work and numbers up to three models (1 Lowest cost, 2 Balanced, 3 Best measured quality), renders the comparison, and binds the user's pick through to execution (offline, deterministic) |
| `src/storytold_video/native/filmcraft.py` | Deterministic FilmCraft composition plans and export verification gates |
| `src/storytold_video/native/timeline.py` | Exact rational frame rates, integer frames, FilmCraft ticks |
| `src/storytold_video/native/workspace.py` | Staged native workspaces with input receipts |
| `src/storytold_video/native/runtime_policy.py` | `native` is the only accepted `render_runtime` |
| `src/storytold_video/review/final_review.py` | Post-render self-review of the exported file |
| `src/storytold_video/planning/remake_plan.py` | Remake plan checks: links due per stage, coverage of observed events, ordering, line fit |
| `src/storytold_video/planning/remake_timing.py` | Remake timing: anchors, piecewise mapping of reference time to output frames, binding resolution on the composition timeline |
| `src/storytold_video/review/remake_review.py` | Remake findings for one export: inspection plan, coverage, technical and creative results, repairs, stale history |
| `docs/REFERENCE_REMAKE.md` | How a reference is remade with original content, and how one moment is revised |
| `src/storytold_video/native/media_profiles.py` | Platform profiles (size, fps, limits) used to set the FilmCraft sequence |
| `src/storytold_video/playbooks/playbook_loader.py` | Style playbook loader + validator + design intelligence (color/type/a11y) |
| `src/storytold_video/tools/base_tool.py` | ToolContract base class; runs the model-download gate before `execute()` |
| `src/storytold_video/tools/tool_registry.py` | Tool discovery, capability coverage, `discovery_summary()` |
| `src/storytold_video/tools/provider_routing.py` | Selector helpers: local-only ranking and the `host_mcp` route |
| `src/storytold_video/tools/cost_tracker.py` | Budget governance |
| `src/storytold_video/tools/video/video_compose.py` | Native composition: `preflight` / `plan` / `verify` (nothing else) |
| `src/storytold_video/tools/native/native_app_status.py` | Passive native app status for Discover |
| `src/storytold_video/tools/character/character_animation.py` | Character planning tools (specs, SVG rig plans, pose libraries, action timelines, QA); rigs are animated in AniCraft or EffectCraft |
| `skills/native/filmcraft-composition.md` | The compose loop: plan → preflight → host executes FilmCraft → verify |
| `skills/native/apps/` | Adopted app cards ("Choose this app", "Discover before execution") |
| `.agents/skills/native-filmcraft/` | Layer 3 pointer to the FilmCraft loop and app card |
| `src/storytold_video/schemas/artifacts/capability_inventory.schema.json` | What the host has connected: servers, tools, native commands, cost, execution, data transfer |
| `src/storytold_video/schemas/pipelines/pipeline_manifest.schema.json` | Manifest schema incl. per-stage `native_apps` / `host_mcp_capabilities` |
| `src/storytold_video/schemas/styles/playbook.schema.json` | Playbook schema v2 with design tokens (chart_palette, scale_system, weight_matrix, color_rules) |
| `docs/CAPABILITY_MATRIX.md` | Each production capability → native app, MCP capability or local tool, with status and evidence |
| `tests/native/` | Native contract tests (catalog, eligibility, plans, verification, production state) |
| `tests/qa/` | Quality validation scripts for tool-by-tool output inspection |

## Available Pipelines

| Pipeline | Manifest | Type |
|----------|----------|------|
| `talking-head` | `src/storytold_video/resources/pipelines/talking-head.yaml` | Footage-based |
| `animated-explainer` | `src/storytold_video/resources/pipelines/animated-explainer.yaml` | AI-generated |
| `screen-demo` | `src/storytold_video/resources/pipelines/screen-demo.yaml` | Screen-recording |
| `clip-factory` | `src/storytold_video/resources/pipelines/clip-factory.yaml` | Short-form batch extraction |
| `podcast-repurpose` | `src/storytold_video/resources/pipelines/podcast-repurpose.yaml` | Podcast repurposing |
| `cinematic` | `src/storytold_video/resources/pipelines/cinematic.yaml` | Cinematic edit |
| `documentary` | `src/storytold_video/resources/pipelines/documentary.yaml` | Retrieval-first documentary from real footage |
| `animation` | `src/storytold_video/resources/pipelines/animation.yaml` | Animation-first |
| `character-animation` | `src/storytold_video/resources/pipelines/character-animation.yaml` | Rigged character animation (AniCraft/EffectCraft) |
| `hybrid` | `src/storytold_video/resources/pipelines/hybrid.yaml` | Source-plus-support hybrid |
| `avatar-spokesperson` | `src/storytold_video/resources/pipelines/avatar-spokesperson.yaml` | Avatar presenter |
| `localization-dub` | `src/storytold_video/resources/pipelines/localization-dub.yaml` | Localization and dubbing |
| `framework-smoke` | `src/storytold_video/resources/pipelines/framework-smoke.yaml` | Test harness |

## When Building New Pipelines

1. Create a YAML manifest in `src/storytold_video/resources/pipelines/` (validated by `pipeline_manifest.schema.json`)
2. Declare per stage `tools_available` (registered tools only) plus `native_apps` and `host_mcp_capabilities`; the compose stage requires `video_compose` and `{app: filmcraft, required: true}` (`tests/contracts/test_pipeline_native_needs.py`)
3. Create stage director skills in `skills/pipelines/<pipeline-name>/` (one per stage)
4. Reference meta skills (reviewer, checkpoint-protocol) in the manifest
5. Add compatible playbooks to the manifest
6. Add contract tests in `tests/contracts/`

## When Building New Tools

1. Inherit from `src/storytold_video/tools/base_tool.py` `BaseTool`
2. Put the tool in the correct capability package (`src/storytold_video/tools/audio/`, `src/storytold_video/tools/video/`, `src/storytold_video/tools/enhancement/`, `src/storytold_video/tools/analysis/`, `src/storytold_video/tools/graphics/`, `src/storytold_video/tools/avatar/`, `src/storytold_video/tools/subtitle/`, `src/storytold_video/tools/capture/`, `src/storytold_video/tools/character/`, `src/storytold_video/tools/native/`, `src/storytold_video/tools/publishers/`)
3. Python tools run on this machine (local inference, a local server such as ComfyUI) or fetch existing media (stock, downloads, transcripts). Do not add a wrapper for a hosted generation API: that is a host MCP capability. Never call an MCP server or a native app from Python.
4. Prefer the selector-plus-tool pattern:
   - one capability router tool for agent convenience
   - one concrete tool per local runtime path, discovered by the selector through the registry
5. Set all contract fields (name, version, tier, capability, provider, runtime, supports, fallback_tools, agent_skills, etc.)
6. If the tool loads model weights, add a resolver to `RESOLVERS` in `src/storytold_video/state/model_downloads.py` so the Execute gate asks before downloading
7. Implement `execute()` returning a `ToolResult`
8. Let discovery happen through `src/storytold_video/tools/tool_registry.py`; do not depend on ad hoc imports
9. Add a JSON schema in `src/storytold_video/schemas/tools/` if the tool has complex I/O
10. Add tests only after the runtime path is correct
