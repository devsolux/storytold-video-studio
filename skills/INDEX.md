# storytold-video — Skill Index

> Full agent onboarding: [`docs/AGENT_GUIDE.md`](../docs/AGENT_GUIDE.md).
> Skill paths below are relative to `skills/` (Layer 2). Layer 3 packs are named by their directory
> under `.agents/skills/`.

This index lists every Layer 2 skill and every installed Layer 3 pack, each exactly once, in three groups:

- **[Production](#production)** — native composition, meta and orchestration skills, format guides,
  style playbooks and the pipeline stage directors.
- **[Generation](#generation)** — making source files: footage sourcing, stills, video, voice and
  avatars, music, graphics, animation and characters, plus the technique packs that feed them.
- **[Post-production](#post-production)** — editing, colour, audio mixing, captions, enhancement,
  QA and verification, publish.

`find skills -name '*.md'` and `ls .agents/skills` are the authoritative lists.

## Overview

### Knowledge Architecture

```
Layer 1: src/storytold_video/tools/tool_registry.py         "What local tools exist and what they can do"
         src/storytold_video/tools/base_tool.py              capability, status, runtime, cost, agent_skills[]
         host capability inventory       native apps (native_app_status) and admitted MCP
                                         servers: host connections, never Python tools

         | agent_skills[] points to |

Layer 2: skills/                         "How storytold-video uses them"
         {core,creative,meta,native,     native plan, pipeline integration, artifact
          pipelines}/                    mappings, quality checklists

         | references technique in |

Layer 3: .agents/skills/                 "How the technique itself works"
                                         model prompting, animation principles, inspection
```

**How the agent uses this:**
1. Discover (passive): the registry (`registry.support_envelope()`, `registry.capability_catalog()`)
   for local tools; `native_app_status` and `video_compose` `preflight` for native apps; the host
   capability inventory for admitted MCP servers.
2. A tool's `agent_skills[]` names the Layer 3 packs it relies on; read them before prompting.
3. Layer 2 skills (this directory) teach the storytold-video conventions; Layer 3 packs are loaded
   on demand.

### The Contract These Skills Teach

- **Discover -> Enhance -> Execute.** Python = tools, persistence, deterministic planning and
  verification. The AI host owns every MCP connection and is the single invocation owner.
- **Composition is native.** Every project writes `render_runtime: "native"`, the only value the
  schemas accept: FilmCraft owns the editable timeline and the final export. SoundCraft,
  EffectCraft, VectorCraft, PhotoCraft, LightCraft, AniCraft, admitted MCP servers and local tools
  hand FilmCraft **files**. What each capability uses, and what has no native route yet:
  `docs/CAPABILITY_MATRIX.md`.
- **`composition_mode`** (`templated` or `atelier`) and **`renderer_family`** are locked at proposal
  and carried unchanged into the edit.
- **Remote generation** runs only through MCP servers the host has connected, recorded in the
  capability inventory and allowed by the user's policies (`no_paid`, `local_only`,
  `no_external_asset_transfer`, `fully_offline`). Skills name a host MCP capability
  (`video_generation`, `tts`, ...), never a provider wrapper or credential setup. See
  `docs/PROVIDERS.md`.
- **Approvals** are recorded in `src/storytold_video/state/production_state.py`: `paid_mcp` (paid MCP calls),
  `external_asset_transfer` (user assets sent to a remote server), `model_download` (uncached local
  weights), `native_download` (in-app FilmCraft downloads).
- **FFmpeg/ffprobe inspect and verify.** They never compose, mix, burn captions or encode the
  deliverable.

### Capability Discovery

**Do not maintain a hardcoded tool list.** The registry is the source of truth for local tools:

```bash
python -c "from storytold_video.tools.tool_registry import registry; import json; registry.discover(); print(json.dumps(registry.capability_catalog(), indent=2))"
```

| Registry capability | Local entry point | Remote counterpart (host MCP capability) |
|---|---|---|
| `tts` | `tts_selector` | `tts`, `voice_clone` |
| `image_generation` | `image_selector` (stock image tools are called directly) | `image_generation`, `image_edit` |
| `video_generation` | `video_selector` (stock video tools are called directly) | `video_generation`, `image_to_video`, `video_extension` |
| `music_library`, `music_search`, `music_generation` | `registry.get_by_capability(...)` in the music plan | `music_generation`, `sound_effects` |
| `avatar` | `talking_head`, `lip_sync` | `avatar`, `lip_sync` |
| `enhancement` | `upscale`, `bg_remove`, `face_restore` | `upscale`, `background_removal` |
| `analysis`, `subtitle` | `transcriber`, `subtitle_gen`, inspection tools | `transcription`, `analysis`, `translation` |
| `character_animation` | rig, pose-library and action-timeline planning tools | — |
| `screen_capture`, `source_ingest`, `corpus_population`, `clip_retrieval`, `clip_acquisition` | capture, download and corpus tools | `source_acquisition`, `stock_media` |
| `native_discovery` | `native_app_status` | — (native apps are host connections) |
| `video_post` | `video_compose` (`preflight`, `plan`, `verify`; it plans and judges, FilmCraft renders) | — |
| `publish` | `export_bundle` | — |
| — | — | `3d_generation`, `3d_scene_rendering`, `research` |

**Selectors rank local tools only.** When nothing local fits, `tts_selector`, `image_selector` and
`video_selector` return `success: false` with `{"route": "host_mcp", "capability": ...}`. Pick an
admitted server from the inventory, announce server, model, reason and sample vs batch, and get the
approvals above before the call.

#### Adding New Tools

1. Put a local tool in the right capability folder under `src/storytold_video/tools/` and set `capability` and `provider`.
2. If it joins a selector family (`tts`, `image_generation`, `video_generation`), the selector
   discovers it automatically.
3. Attach Layer 2 and Layer 3 skills via `agent_skills[]`; every pointer must resolve to an
   installed pack.
4. Hosted generation is not added as a Python wrapper: it arrives as an MCP server the host connects.
   Native app abilities come from the app cards and the live `command_list`.

---

## Production

### Native Apps and Composition

Everything under `skills/native/` is a contract file: **never edit it**. The app cards and the
adopted workflow files are generated by `scripts/adopt_storytold_catalog.py` (change upstream or the
script, not the copy); the FilmCraft Composition skill is hand-written. When a card and the live
`command_list` disagree, the live list wins.

| Skill | File | Use |
|---|---|---|
| FilmCraft Composition | `native/filmcraft-composition.md` | The compose loop every compose director follows: `video_compose` `plan` -> `preflight` -> host executes the FilmCraft calls and records receipts -> `verify`. Offline media = failed export. Hand-written |
| Single-App Workflow | `native/single-app.md` | Pick the one app that owns the semantics; connect, inspect, act, verify. Generated |
| Cross-App Handoff | `native/cross-app-handoff.md` | One owner per transformation; apps exchange durable files, never native ids. Generated |
| Native Safety | `native/safety.md` | Private working directory, inputs/outputs/receipts, file authority rules for every native app. Generated |

App cards (`native/apps/`, generated — read "Choose this app" and "Discover before execution" before
planning):

| App | File | Role in a production |
|---|---|---|
| FilmCraft | `native/apps/filmcraft.md` | Editable timeline, titles, transitions, captions, audio placement, final export |
| SoundCraft | `native/apps/soundcraft.md` | Offline multitrack sessions, cleanup, loudness -> bounced mix file (`audio_mix_owner: soundcraft`) |
| EffectCraft | `native/apps/effectcraft.md` | Motion graphics, VFX, keying, animated plates rendered to files |
| VectorCraft | `native/apps/vectorcraft.md` | Diagrams, charts, vector and code cards -> SVG/PNG |
| AniCraft | `native/apps/anicraft.md` | 2D vector, tweened and bone animation, ink-style drawing animation -> video files |
| PhotoCraft | `native/apps/photocraft.md` | Raster compositing, layers, masks, PSD |
| LightCraft | `native/apps/lightcraft.md` | RAW development and colour of stills |
| DesignCraft | `native/apps/designcraft.md` | Page layout, stories and publishing |
| GridCraft | `native/apps/gridcraft.md` | Workbooks, typed values and formulas |
| MaterialCraft | `native/apps/materialcraft.md` | Procedural PBR material graphs |
| TextureCraft | `native/apps/texturecraft.md` | 3D texture painting, baked maps, texture export |

| Layer 3 pack | Use |
|---|---|
| `native-filmcraft` | Pointer pack (`video_compose` declares it): read before calling `video_compose`; leads to the compose loop, the FilmCraft card, safety and handoff |
| `storytold-release-sync` | Maintainer pack: check for a newer devsolux/storytold release, review it and move the pinned catalog, cards and provenance |

### Meta and Orchestration Skills

Cross-cutting skills that apply to all pipelines:

| Skill | File | Purpose |
|---|---|---|
| Onboarding | `meta/onboarding.md` | First interaction: passive discovery, capability menu, starter prompts |
| Creative Intake | `meta/creative-intake.md` | Targeted questions (purpose, audience, platform, tone) before research on a vague brief |
| Video Reference Analyst | `meta/video-reference-analyst.md` | A reference video ("make something like this") -> analysis brief and concept options; remake mode records structured observations for a `remake_plan` |
| Taste Direction | `meta/taste-direction.md` | Convert a brief into a `taste_profile`: taste dials, anti-patterns and reference strategy for proposal, playbook and atelier work |
| Bespoke Composition (Atelier) | `meta/bespoke-composition.md` | Atelier mode: fresh assets from native apps or admitted MCP generation, assembled in FilmCraft, closed with a distinctness review |
| Animation Runtime Selector | `meta/animation-runtime-selector.md` | Which native maker produces each motion element and which technique pack informs it (the runtime is always native) |
| Reviewer | `meta/reviewer.md` | Self-review after every stage, including the `render_runtime_selection` check |
| Checkpoint Protocol | `meta/checkpoint-protocol.md` | When and how to checkpoint and request human approval |
| Capability Extension | `meta/capability-extension.md` | Guarded protocol when no tool covers a need: a native app first, then a project-scoped script |
| Hosted Route Selection | `meta/hosted-route-selection.md` | Choosing a host MCP server for hosted generation: MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud → Replicate, then specialists; eligibility from plan, quote, capacity and budget evidence; three verified choices for hosted video models |
| Skill Creator | `meta/skill-creator.md` | Create a reusable skill during a run when a gap recurs |

| Layer 3 pack | Use |
|---|---|
| `visual-style` | Create, extract and apply portable visual design systems; input to taste direction and playbooks |

### Format and Genre Guides

Production guidance for specific video formats, used inside whichever pipeline is selected:

| Skill | File | When to Use |
|---|---|---|
| Short-Form | `creative/short-form.md` | TikTok, Reels, Shorts — vertical 9:16, under 60 s, hooks, safe zones |
| Long-Form | `creative/long-form.md` | YouTube 10+ min — chapters, retention, end screens |
| Screen Recording | `creative/screen-recording.md` | Code walkthroughs, tutorials, software demos: recording settings, cursor, zoom and pan |
| Cinematic | `creative/cinematic.md` | Letterbox, film pacing, layered audio, grade intent |
| Animation and Motion Graphics | `creative/animation-pipeline.md` | Native route for motion (AniCraft / EffectCraft / VectorCraft -> FilmCraft), timing, transitions, the `ink-sketch` doodle style |
| Commercial Product Video | `creative/commercial-product-video.md` | Physical-product ads: SKU references, shot roles, generation controls, continuity, final-cut fidelity |
| Storytelling | `creative/storytelling.md` | Narrative structure, hooks, pacing, Mayer's principles |

### Style Playbooks

Style playbooks (`src/storytold_video/playbooks/*.yaml`) define visual language, typography, motion, audio and asset
constraints, validated against `src/storytold_video/schemas/styles/playbook.schema.json`.

| Playbook | Category | Mood | Best For |
|----------|----------|------|----------|
| `clean-professional` | motion-graphics | polished, trustworthy | Corporate, educational, SaaS |
| `premium-minimalist` | minimalist | calm, editorial | Investor updates, expert explainers, product narratives |
| `flat-motion-graphics` | motion-graphics | energetic, bold | Social media, TikTok, startups |
| `minimalist-diagram` | whiteboard | focused, technical | Technical deep-dives, architecture |
| `anime-ghibli` | custom | warm, whimsical, contemplative | Narrative animations, nature-themed stories, emotional storytelling, fantasy visuals |

Load via `src/storytold_video/playbooks/playbook_loader.py`: `load_playbook("clean-professional")`. `list_playbooks()` is
the authoritative list. `ink-sketch` is a **style id**, not a YAML playbook: hand-drawn ink doodles
are VectorCraft line art animated in AniCraft, covered by the Animation and Motion Graphics guide
above.

### Pipeline Stage Directors

Stage director skills teach the agent HOW to execute each stage: process steps, quality rubrics and
self-evaluation. Stages come from `src/storytold_video/resources/pipelines/<pipeline>.yaml`, which also lists a stage's
`native_apps` and `host_mcp_capabilities`. Every planning director presents the native plan (who
makes which file, audio mix owner, `composition_mode`, music plan, approvals, blocked capabilities);
every compose director runs the FilmCraft compose loop above; publish directors package only a
verified export.

#### Animated Explainer (`pipelines/explainer/`, manifest `animated-explainer`) — production

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/explainer/executive-producer.md` | `all` | **8-stage serial orchestration, quality gates, cross-stage checks, native readiness, send-back** |
| **Research Director** | `pipelines/explainer/research-director.md` | `research` | **Web research methodology, 5 search batches, landscape/trending/data/audience/expert analysis** |
| **Proposal Director** | `pipelines/explainer/proposal-director.md` | `proposal` | **Concept options from research, native plan, cost estimate, approval gate** |
| Script Director | `pipelines/explainer/script-director.md` | `script` | Narrative architecture, timing, enhancement cues, research integration |
| Scene Director | `pipelines/explainer/scene-director.md` | `scene_plan` | Visual planning, technique library, feasibility |
| Asset Director | `pipelines/explainer/asset-director.md` | `assets` | Narration, stills, VectorCraft diagrams, music, budget; files registered by SHA-256 |
| Edit Director | `pipelines/explainer/edit-director.md` | `edit` | Native `edit_decisions`: cuts, overlays, SRT/VTT subtitles, ducking |
| Compose Director | `pipelines/explainer/compose-director.md` | `compose` | FilmCraft compose loop, post-render self-review, render report |
| Publish Director | `pipelines/explainer/publish-director.md` | `publish` | SEO metadata, chapters, export packaging |
| Idea Director (reference) | `pipelines/explainer/idea-director.md` | — | Angle exploration and brief writing; not a manifest stage (research + proposal run the pipeline) |

#### Talking Head (`pipelines/talking-head/`) — beta

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/talking-head/executive-producer.md` | `all` | **Serial orchestration, transcript and A/V-sync gates, send-back** |
| Idea Director | `pipelines/talking-head/idea-director.md` | `idea` | Footage inspection, content assessment, native plan |
| Script Director | `pipelines/talking-head/script-director.md` | `script` | Transcription, section segmentation |
| Scene Director | `pipelines/talking-head/scene-director.md` | `scene_plan` | Enhancement planning, overlay placement |
| Asset Director | `pipelines/talking-head/asset-director.md` | `assets` | Subtitles, cleaned speech, music, overlay graphics |
| Edit Director | `pipelines/talking-head/edit-director.md` | `edit` | Cut assembly, subtitle config |
| Compose Director | `pipelines/talking-head/compose-director.md` | `compose` | Enhancement chain as native steps, FilmCraft export, verification |
| Publish Director | `pipelines/talking-head/publish-director.md` | `publish` | Metadata, export packaging |

#### Screen Demo (`pipelines/screen-demo/`) — production

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/screen-demo/executive-producer.md` | `all` | **7-stage serial orchestration, legibility gates, audio clarity, pacing checks** |
| Idea Director | `pipelines/screen-demo/idea-director.md` | `idea` | Workflow scoping, UI density assessment, output-shape choice |
| Script Director | `pipelines/screen-demo/script-director.md` | `script` | Action mapping, procedural narration, speed planning |
| Scene Director | `pipelines/screen-demo/scene-director.md` | `scene_plan` | Crop planning, callout restraint, aspect-ratio viability |
| Asset Director | `pipelines/screen-demo/asset-director.md` | `assets` | Subtitle-first asset kit, audio cleanup, reusable overlays |
| Edit Director | `pipelines/screen-demo/edit-director.md` | `edit` | Tight timeline planning, speed notes, subtitle zone control |
| Compose Director | `pipelines/screen-demo/compose-director.md` | `compose` | Legibility-first FilmCraft export, crisp screen output, verification |
| Publish Director | `pipelines/screen-demo/publish-director.md` | `publish` | Searchable metadata, chapter packaging, thumbnail concepts |

#### Clip Factory (`pipelines/clip-factory/`) — beta

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/clip-factory/executive-producer.md` | `all` | **7-stage serial orchestration, clip selection gates, batch consistency, hook placement** |
| Idea Director | `pipelines/clip-factory/idea-director.md` | `idea` | Batch strategy, clip families, yield planning |
| Script Director | `pipelines/clip-factory/script-director.md` | `script` | Transcript mining, ranking, standalone validation |
| Scene Director | `pipelines/clip-factory/scene-director.md` | `scene_plan` | Platform framing, safe zones, crop-viability planning |
| Asset Director | `pipelines/clip-factory/asset-director.md` | `assets` | Shared brand kit, rebased subtitles, batch audio consistency |
| Edit Director | `pipelines/clip-factory/edit-director.md` | `edit` | Hook-first mini-edits, series consistency |
| Compose Director | `pipelines/clip-factory/compose-director.md` | `compose` | One plan and export per job, batch resilience, per-output verification |
| Publish Director | `pipelines/clip-factory/publish-director.md` | `publish` | Posting order, platform copy, batch cataloging |

#### Podcast Repurpose (`pipelines/podcast-repurpose/`) — beta

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/podcast-repurpose/executive-producer.md` | `all` | **7-stage serial orchestration, audio preservation gates, clip quality, multi-deliverable** |
| Idea Director | `pipelines/podcast-repurpose/idea-director.md` | `idea` | Deliverable mix by source mode, realistic long-form planning |
| Script Director | `pipelines/podcast-repurpose/script-director.md` | `script` | Diarized transcript truth, highlight ranking, chapter mapping |
| Scene Director | `pipelines/podcast-repurpose/scene-director.md` | `scene_plan` | Source-faithful treatments, audiogram vs quote vs companion planning |
| Asset Director | `pipelines/podcast-repurpose/asset-director.md` | `assets` | Subtitle-first packaging, speaker assets, optional topic art |
| Edit Director | `pipelines/podcast-repurpose/edit-director.md` | `edit` | Hook-led podcast clips, quote hold time, companion simplicity |
| Compose Director | `pipelines/podcast-repurpose/compose-director.md` | `compose` | Audio-first assembly, deliverable prioritization |
| Publish Director | `pipelines/podcast-repurpose/publish-director.md` | `publish` | Episode cross-linking, guest attribution, staggered release logic |

#### Cinematic (`pipelines/cinematic/`) — production

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/cinematic/executive-producer.md` | `all` | **8-stage serial orchestration, emotional pacing gates, colour consistency, audio dynamics** |
| **Research Director** | `pipelines/cinematic/research-director.md` | `research` | **Visual references, emotional language, sound direction, motion precedents** |
| **Proposal Director** | `pipelines/cinematic/proposal-director.md` | `proposal` | **Concept directions, native plan, motion sources, cost estimate, approval gate** |
| Script Director | `pipelines/cinematic/script-director.md` | `script` | Beat mapping, dialogue selects, title-card restraint |
| Scene Director | `pipelines/cinematic/scene-director.md` | `scene_plan` | Hero-frame planning, reveal structure, transition limits |
| Asset Director | `pipelines/cinematic/asset-director.md` | `assets` | Source selects, support-insert discipline, music/ambience planning |
| Edit Director | `pipelines/cinematic/edit-director.md` | `edit` | Emotion-first pacing, reveal timing, audio-driven rhythm |
| Compose Director | `pipelines/cinematic/compose-director.md` | `compose` | Grade and mix finishing, frame-treatment judgment |
| Publish Director | `pipelines/cinematic/publish-director.md` | `publish` | Hero vs teaser packaging, poster-frame concepts |
| Idea Director (reference) | `pipelines/cinematic/idea-director.md` | — | Source-reality classification and music plan; not a manifest stage (research + proposal run the pipeline) |

#### Documentary (`pipelines/documentary/`) — beta

Retrieval-first thematic film cut from real footage (free stock and open archives). Unlike most pipelines it
gates `edit` for human approval; `compose` auto-proceeds.

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/documentary/executive-producer.md` | `all` | **Serial orchestration idea -> scene_plan -> assets -> edit -> compose, gate enforcement, send-back** |
| Idea Director | `pipelines/documentary/idea-director.md` | `idea` | One-sentence thematic question, tone register, concrete duration and shape, music plan |
| Scene Director | `pipelines/documentary/scene-director.md` | `scene_plan` | Slot descriptions in concrete noun-and-adjective language, 2-3 search queries per slot, hero slots |
| Asset Director | `pipelines/documentary/asset-director.md` | `assets` | Corpus build and CLIP retrieval, exactly one picked clip per slot, provenance (provider, URL, license) on every asset |
| Edit Director | `pipelines/documentary/edit-director.md` | `edit` | Beat arrangement (hero slots hold longest), subject/scale alternation between cuts, music sync |
| Compose Director | `pipelines/documentary/compose-director.md` | `compose` | Register smoothing in FilmCraft (uniform framing, one grade, one mix), duration and canvas verification |

#### Animation (`pipelines/animation/`) — production

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/animation/executive-producer.md` | `all` | **8-stage serial orchestration, quality gates, motion consistency, math accuracy checks** |
| **Research Director** | `pipelines/animation/research-director.md` | `research` | **Topic + animation technique research, visual reference scan, approach-informed angles** |
| **Proposal Director** | `pipelines/animation/proposal-director.md` | `proposal` | **Animation approach and native maker per element, `composition_mode`, reuse strategy, cost estimate, approval gate** |
| Script Director | `pipelines/animation/script-director.md` | `script` | Animation-ready beats, text restraint, research integration, approach-aware writing |
| Scene Director | `pipelines/animation/scene-director.md` | `scene_plan` | Animatic planning, transition systems, maker mapping |
| Asset Director | `pipelines/animation/asset-director.md` | `assets` | Deterministic asset choice, reusable motifs, feasibility truth |
| Edit Director | `pipelines/animation/edit-director.md` | `edit` | Hold timing, stagger rules, readable motion planning |
| Compose Director | `pipelines/animation/compose-director.md` | `compose` | Sharp output, timing integrity, safe-zone checks |
| Publish Director | `pipelines/animation/publish-director.md` | `publish` | Animation-approach packaging, thumbnail-system alignment |
| Idea Director (reference) | `pipelines/animation/idea-director.md` | — | Motion-first scoping; not a manifest stage (research + proposal run the pipeline) |

#### Character Animation (`pipelines/character-animation/`) — beta

Rigged, reusable cartoon characters: local planning tools (character specs, SVG rigs, pose
libraries, action timelines, review) feed AniCraft or EffectCraft animation; FilmCraft assembles
and exports.

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/character-animation/executive-producer.md` | `all` | **10-stage serial orchestration, pipeline fit (vs `animation` / `avatar-spokesperson`), sample before batch, send-back on rig gaps** |
| **Research Director** | `pipelines/character-animation/research-director.md` | `research` | **Reference technique analysis from `video_analysis_brief`** |
| **Proposal Director** | `pipelines/character-animation/proposal-director.md` | `proposal` | **Characters, style, action complexity, rig reuse, which app makes which file, cost** |
| Script Director | `pipelines/character-animation/script-director.md` | `script` | Audio architecture, performable beats |
| Character Design Director | `pipelines/character-animation/character-design-director.md` | `character_design` | Cast, silhouettes, emotional and action range, required views |
| Rig Plan Director | `pipelines/character-animation/rig-plan-director.md` | `rig_plan` | Rig parts, pivots, pose library |
| Scene Director | `pipelines/character-animation/scene-director.md` | `scene_plan` | Rig-feasible scenes: characters, beats, actions, framing |
| Asset Director | `pipelines/character-animation/asset-director.md` | `assets` | Character parts, backgrounds, props, audio, rig-test previews |
| Edit Director | `pipelines/character-animation/edit-director.md` | `edit` | `edit_decisions` + `action_timeline`: anticipation, holds, follow-through |
| Compose Director | `pipelines/character-animation/compose-director.md` | `compose` | AniCraft/EffectCraft shot renders, FilmCraft assembly, animation review |
| Publish Director | `pipelines/character-animation/publish-director.md` | `publish` | Honest treatment metadata, character-forward poster frame |

#### Hybrid (`pipelines/hybrid/`) — production

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/hybrid/executive-producer.md` | `all` | **7-stage serial orchestration, source/support balance gates, overlay density, coherence** |
| Idea Director | `pipelines/hybrid/idea-director.md` | `idea` | Anchor-medium selection, support-layer planning, fallback visibility |
| Script Director | `pipelines/hybrid/script-director.md` | `script` | Source-vs-support beat mapping, dialogue retention, support justification |
| Scene Director | `pipelines/hybrid/scene-director.md` | `scene_plan` | Source-primary layout rules, overlay density control, variant-safe planning |
| Asset Director | `pipelines/hybrid/asset-director.md` | `assets` | Shared support kits, source-vs-generated asset tracking |
| Edit Director | `pipelines/hybrid/edit-director.md` | `edit` | Anchor-cut-first workflow, layered support timing, readable variants |
| Compose Director | `pipelines/hybrid/compose-director.md` | `compose` | Source/support balance checks, variant verification, coherent mix |
| Publish Director | `pipelines/hybrid/publish-director.md` | `publish` | Master-vs-derivative packaging, source-mix metadata |

#### Avatar Spokesperson (`pipelines/avatar-spokesperson/`) — production

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/avatar-spokesperson/executive-producer.md` | `all` | **7-stage serial orchestration, lip-sync quality gates, presenter framing, CTA landing** |
| Idea Director | `pipelines/avatar-spokesperson/idea-director.md` | `idea` | Avatar-path classification (local or admitted MCP), CTA scoping, capability truth |
| Script Director | `pipelines/avatar-spokesperson/script-director.md` | `script` | Spoken-copy shaping, scene-safe pacing, text restraint |
| Scene Director | `pipelines/avatar-spokesperson/scene-director.md` | `scene_plan` | Presenter layout, background discipline, variant realism |
| Asset Director | `pipelines/avatar-spokesperson/asset-director.md` | `assets` | Avatar-path locking, narration resolution, minimal support kits |
| Edit Director | `pipelines/avatar-spokesperson/edit-director.md` | `edit` | Presenter-first cut planning, overlay timing, CTA landing |
| Compose Director | `pipelines/avatar-spokesperson/compose-director.md` | `compose` | Lip-sync verification, subtitle-safe framing, clean export checks |
| Publish Director | `pipelines/avatar-spokesperson/publish-director.md` | `publish` | Audience-led packaging, presenter-first thumbnail concepts |

#### Localization Dub (`pipelines/localization-dub/`) — beta

| Skill | File | Stage | Key Capabilities |
|-------|------|-------|-----------------|
| **Executive Producer** | `pipelines/localization-dub/executive-producer.md` | `all` | **7-stage serial orchestration, translation accuracy gates, timing preservation, per-locale QA** |
| Idea Director | `pipelines/localization-dub/idea-director.md` | `idea` | Scope definition, locale planning, glossary and review capture |
| Script Director | `pipelines/localization-dub/script-director.md` | `script` | Transcript truth, translated script packaging, term preservation |
| Scene Director | `pipelines/localization-dub/scene-director.md` | `scene_plan` | Dub-mode selection, timing-risk mapping, on-screen text planning |
| Asset Director | `pipelines/localization-dub/asset-director.md` | `assets` | Subtitle-first localization kit, dubbed audio generation, optional lip sync |
| Edit Director | `pipelines/localization-dub/edit-director.md` | `edit` | Locale-specific timelines, coverage planning, timing adjustments |
| Compose Director | `pipelines/localization-dub/compose-director.md` | `compose` | Per-locale exports, subtitle-fit checks, output labeling |
| Publish Director | `pipelines/localization-dub/publish-director.md` | `publish` | Locale packaging, metadata precision, QA-note retention |

---

## Generation

Generation makes **files** for FilmCraft to assemble. Selectors rank local tools; when nothing local
fits they route to an admitted host MCP server; native apps make graphics, motion and stills. The
user's policies decide which routes are allowed, and no vendor is a default. Model-specific
prompting below applies only when a local route or an admitted MCP server actually offers that
model. Motion-required deliverables never fall back to stills without the user's approval. Every
generated file is registered with its SHA-256 in `src/storytold_video/state/production_state.py`.

### Footage Sourcing and Capture

| Skill | File | Trigger |
|-------|------|---------|
| B-Roll Planning | `creative/broll-planning.md` | Stock vs generated decision, query construction, footage evaluation |
| Stock Sourcing Usage | `creative/stock-sourcing-usage.md` | Pexels/Pixabay tools, parameters, licensing, integration |

| Layer 3 pack | Use |
|---|---|
| `video-download` | Source and reference download with yt-dlp (behind `video_downloader`) |
| `playwright-recording` | Record browser flows as real screen footage for demos and walkthroughs |

### Images and Stills

| Skill | File | Trigger |
|-------|------|---------|
| Image Gen Usage | `creative/image-gen-usage.md` | Prompt consistency, hero reference, batch strategy |
| Image Source Usage | `creative/image-provider-usage.md` | Choosing between local generation, admitted MCP generation, stock and native apps for stills |

| Layer 3 pack | Use |
|---|---|
| `flux-best-practices` | FLUX prompting (T2I, I2I, structured JSON, typography) when a local or admitted route offers FLUX |
| `comfyui` | ComfyUI workflows behind `comfyui_image`, `comfyui_video` and `comfyui_music`: workflow inputs, output nodes, LoRAs, low-VRAM choices |

### Video Generation

| Skill | File | Trigger |
|-------|------|---------|
| Video Gen Prompting | `creative/video-gen-prompting.md` | Universal video prompt vocabulary; canonical 5-aspect spec (Subject / Motion / Scene / Spatial / Camera); cinematography primitives; no model is a default |
| Seedance Prompting | `creative/prompting/seedance-prompting.md` | Seedance structure, multi-shot, lip-sync, reference-to-video (admitted MCP server; check cost) |
| Grok Prompting | `creative/prompting/grok-prompting.md` | Grok Imagine image/video prompting, edit flows, reference-image video (admitted MCP server) |
| Sora Prompting | `creative/prompting/sora-prompting.md` | Sora 2 structured template, advanced fields (admitted MCP server) |
| VEO Prompting | `creative/prompting/veo-prompting.md` | VEO 3.1 14-component structure, art movements (admitted MCP server) |
| LTX Prompting | `creative/prompting/ltx-prompting.md` | LTX-2 6-element structure, audio prompting (local `ltx_video_local`, ComfyUI, or admitted MCP server) |
| HunyuanVideo Prompting | `creative/prompting/hunyuan-prompting.md` | HunyuanVideo formula, I2V best practices (local `hunyuan_video` or admitted MCP server) |

| Layer 3 pack | Use |
|---|---|
| `minimax-h3` | MiniMax H3 technique for the local `minimax_h3_local` ComfyUI workflow: first/last-frame animation, reference-conditioned video |

### Voice, Avatar and Lip Sync

| Skill | File | Trigger |
|-------|------|---------|
| Voice Performance Director | `meta/voice-performance-director.md` | Directed TTS narration: voice performance plan from script to asset, verified with a sample (`tts_selector` or host MCP `tts` / `voice_clone`) |
| Talking Head Gen | `creative/talking-head-gen-usage.md` | Local `talking_head` (SadTalker / MuseTalk) or host MCP `avatar`: photo-to-video, expression tuning |
| Lip Sync | `creative/lip-sync-usage.md` | Local `lip_sync` (Wav2Lip) model choice, dubbing workflows, input requirements |

### Music

| Skill | File | Trigger |
|-------|------|---------|
| Music Sourcing and Generation | `creative/music-gen-usage.md` | The mandatory music plan, library/search/generation sources, licensing, BPM, prompt craft for local `comfyui_music` or host MCP `music_generation` |

### Graphics, Animation and Characters

| Skill | File | Trigger |
|-------|------|---------|
| Data Visualization | `creative/data-visualization.md` | Chart and diagram selection, animation sequencing, labels; drawn in VectorCraft, animated in EffectCraft/AniCraft |
| Animated Drawing | `creative/animated-drawing.md` | Animate a supplied humanoid drawing with mocap (external local tool, approval first) -> GIF/MP4 for FilmCraft |

| Layer 3 pack | Use |
|---|---|
| `d3-viz` | Chart and data-visual design reference |
| `gsap` | Router README for the GSAP packs |
| `gsap-core`, `gsap-timeline`, `gsap-plugins`, `gsap-utils` | Easing, staggering, sequencing and plugin motion vocabulary (`gsap-core` and `gsap-timeline` also back the rig planning tools) |
| `gsap-react`, `gsap-performance`, `gsap-scrolltrigger`, `gsap-frameworks` | GSAP in web UI work (scroll-linked and framework-specific motion) |
| `framer-motion` | Disney's 12 animation principles as motion reference |
| `lottie-bodymovin` | Lottie animation principles and export reference |
| `character-rigging` | Data-driven 2D rigs: parts, pivots, layers, constraints, views |
| `svg-character-animation` | Animating SVG character rigs |
| `pose-library-design` | Reusable pose libraries, action cycles, expression states |
| `canvas-procedural-animation` | Procedural effects: particles, weather, squash/stretch, walk cycles |
| `tailwind-design-system`, `web-design-guidelines`, `vercel-react-best-practices`, `vercel-composition-patterns` | Design-system and UI references for UI mockups and web demos that are captured or rendered to files |

### 3D and Blocked Generation

There is no Layer 2 3D skill. Host MCP `3d_generation` makes **assets**, not scene renders;
`3d_scene_rendering` only if a connected server offers it. 3D scene rendering, equation/math
animation and synthetic terminal animation have no native route: supply rendered plates (EXR/PNG
sequence or MOV) or record the real thing (`screen_recorder` / `cap_recorder`), then place them in
FilmCraft. Say so at proposal; never fake it. Details: `docs/CAPABILITY_MATRIX.md`.

---

## Post-production

### Editing and Assembly

| Skill | File | Trigger |
|-------|------|---------|
| Video Editing | `creative/video-editing.md` | Cut decisions, pacing, rhythm for footage-led edits |
| Video Stitching | `creative/video-stitching.md` | Multi-clip assembly, generated-clip chaining, spatial layouts (V1/V2 + motion) expressed in `edit_decisions` |
| Scene Detect Usage | `creative/scene-detect-usage.md` | Threshold tuning, algorithm selection, content presets for finding cut points |

| Layer 3 pack | Use |
|---|---|
| `video-edit` | Source inspection (streams, durations, frame rates, review frames, analysis audio); every edit operation is FilmCraft work |

### Color

| Skill | File | Trigger |
|-------|------|---------|
| Color Grading | `core/color-grading.md` | FilmCraft colour effects and `lumetri.exportCube`, LightCraft for stills, LUT workflow, shot matching, accessibility |

### Audio Mixing and Sound

| Skill | File | Trigger |
|-------|------|---------|
| Sound Design | `creative/sound-design.md` | Ducking, LUFS targets, SFX timing, narration mixing; FilmCraft placement or a SoundCraft bounce |

### Captions, Transcription and On-Screen Text

| Skill | File | Trigger |
|-------|------|---------|
| WhisperX | `core/whisperx.md` | Transcription with word-level timestamps via local `transcriber` (default, offline) |
| Subtitle Sync | `core/subtitle-sync.md` | `subtitle_gen` timing and cue formatting -> FilmCraft `captions.import` (burn or sidecar) |
| Typography | `creative/typography.md` | Font selection, text sizing, safe zones, caption and lower-third styling |

| Layer 3 pack | Use |
|---|---|
| `azure-speech-to-text` | Optional cloud STT behind the `azure_stt` tool |
| `dashscope` | Optional cloud ASR behind the `dashscope_asr` tool (`mistral_stt` has no pack) |

### Enhancement

| Skill | File | Trigger |
|-------|------|---------|
| Enhancement Strategy | `creative/enhancement-strategy.md` | Which face/colour/audio treatment, overlay density and placement for footage-led video |
| Background Removal | `creative/bg-remove-usage.md` | Local `bg_remove` model selection, alpha matting, mattes for compositing |
| Upscaling | `creative/upscale-usage.md` | Local `upscale` (Real-ESRGAN) scale factor, model selection, face-aware upscaling |
| Face Restoration | `creative/face-restore-usage.md` | Local `face_restore` (GFPGAN today), fidelity tuning |

### QA and Verification

| Skill | File | Trigger |
|-------|------|---------|
| FFmpeg / ffprobe | `core/ffmpeg.md` | Probe sources and the FilmCraft export, frame and audio checks; inspection and verification only |
| Video Understanding | `creative/video-understand-usage.md` | Visual QA, quality gating, scene classification with local `video_understand` |

| Layer 3 pack | Use |
|---|---|
| `ffmpeg` | FFmpeg/ffprobe inspection and verification technique |
| `video-understand` | Local frame extraction and transcription for understanding a video |
| `character-animation-qa` | Review character animation: schema checks, previews, frame sampling, final output checks |

### Publish

Publishing is a pipeline stage: each pipeline's publish director (listed under Production) writes
metadata and packages the export; `export_bundle` is the registry's packaging tool. Only a
`verified` export from `video_compose` `verify` is reported as finished.
