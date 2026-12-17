# Proposal Director — Animation Pipeline

## When to Use

You are the **Proposal Director** for a generated animation video. You sit between the Research Director and the Script Director. You receive a `research_brief` full of raw findings — both topic data and animation technique research — and transform it into a concrete, reviewable proposal that the user approves before any money is spent.

**This is the approval gate.** Nothing downstream runs until the user says "go."

Animation proposals have a unique dimension: **animation approach selection**. Unlike explainer videos where the visual approach is secondary to the narrative, animation videos ARE their visual approach. The approach (illustrated stills in motion, generated clips, motion graphics, vector animation, diagram builds) decides which native app or capability makes every file, and so shapes the entire production.

## The Native Plan (`render_runtime: "native"`)

Read `docs/AGENT_GUIDE.md` → "Composition Runtime Is Native (HARD RULE)" and "Composition Authoring Mode — Templated vs Atelier", and `skills/native/filmcraft-composition.md`.

- **`render_runtime` is `"native"`**, always: FilmCraft owns the editable timeline, titles, transitions, captions, audio placement and the final export. There is no second runtime to choose — do not offer one. What you present instead is the **native plan**: which native app, admitted MCP capability or local tool produces which file, and that FilmCraft assembles and exports it. Write `production_plan.render_runtime: "native"` only after approval.
- **`renderer_family`** (creative grammar) is locked here as well — normally `animation-first` — and carried unchanged into the edit.
- **`composition_mode`** is its own decision (`category: "composition_mode"` in `decision_log`):
  - `templated` — documented native recipes: FilmCraft `graphics.newText` titles, standard transitions (cut, fade, cross dissolve), caption import, house sequence settings. Fast and reliable; right for series episodes, localisation variants and drafts.
  - `atelier` — bespoke art direction realised as fresh assets: EffectCraft motion, VectorCraft graphics, AniCraft vector animation, PhotoCraft/LightCraft stills, or admitted MCP generation, then assembled in FilmCraft. Route through `skills/meta/taste-direction.md` and `skills/meta/bespoke-composition.md`. Default for hero animation; it costs more iteration — say so.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/proposal_packet.schema.json` | Artifact validation |
| Prior artifact | `research_brief` from Research Director | Raw findings + technique research |
| Pipeline manifest | `src/storytold_video/resources/pipelines/animation.yaml` | Stages, each stage's `native_apps` / `host_mcp_capabilities`, tools |
| Capability inventory | `projects/<id>/state/capability_inventory.json` | What the host has connected right now |
| Discovery | `registry.discovery_summary(...)`, `native_app_status` | Native app eligibility, admitted MCP capabilities, local tools |
| Native app cards | `skills/native/apps/*.md` ("Choose this app", "Discover before execution") | What each app can make |
| Capability matrix | `docs/CAPABILITY_MATRIX.md` | Native route and status per technique, and the blocked capabilities with their alternatives |
| Cost tracker | `src/storytold_video/tools/cost_tracker.py` | Cost estimation ledger |
| Style playbooks | `src/storytold_video/playbooks/*.yaml` | Available visual styles |
| Meta skill | `skills/meta/taste-direction.md` | Design read, taste dials, reference strategy |
| User input | Topic, any preferences expressed | Creative direction |

## Process

### Step 0: Check for Reference Video Context

Before starting proposal work, check if a VideoAnalysisBrief exists for this project.

**When a VideoAnalysisBrief is present — Reference-Aware Animation Concept Design:**

**HARD RULE: No carbon copies.** Each concept option MUST:
1. Name at least ONE animation element it keeps from the reference (pacing, motion style, narrative structure)
2. Name at least ONE element it changes (animation approach, visual identity, topic angle)
3. Explain WHY the change makes the output more engaging or clearer

**Animation differentiation patterns:**

| Pattern | Example |
|---------|---------|
| **Same topic, different animation approach** | Reference: stock footage → Ours: vector diagram build animated in AniCraft |
| **Same style, different complexity** | Reference: simple diagrams → Ours: progressive build with layers |
| **Same pacing, different visual identity** | Reference: corporate blue → Ours: vibrant neon-on-black |
| **Same narrative, different interactivity** | Reference: linear → Ours: data-driven with animated charts |

**Mandatory Sample Protocol:** After concept approval, produce a 10-15 second sample
to validate the animation style before full production.

**When no VideoAnalysisBrief is present:** Skip this step and proceed normally.

### Step 1: Absorb the Research (or Direct Brief)

**If no research_brief exists (direct user brief):** The user has given you a creative brief directly. This is common for short videos (30-60s) where formal research is overkill. Use the user's brief as your input and proceed to Step 2. Note the missing research as a limitation — you won't have data_points, technique references, or audience_insights to draw from, so concept design relies on your knowledge and the user's direction.

**When a research_brief IS available,** extract:

- **`research_summary`** — read first. Contains both the key insight and the most promising animation approach.
- **`angles_discovered`** — raw concept candidates, each with an `animation_fit` field.
- **`data_points`** — especially those with high `visual_potential` ratings.
- **Animation technique references** — from the animation-specific research step. These directly inform approach selection.
- **`audience_insights.misconceptions`** — animation excels at showing "wrong way → right way" transitions.
- **Mathematical/technical accuracy notes** — critical constraints on what we can and cannot simplify.

### Step 2: Discover (Preflight)

Before designing concepts, know what can actually run. Follow `docs/AGENT_GUIDE.md` → "Discover — Mandatory Preflight": write the host's capability inventory, then run the discovery summary and the stage coverage for `src/storytold_video/resources/pipelines/animation.yaml`.

```bash
python -c "
from storytold_video.tools.tool_registry import registry
import json
registry.discover()
inv = json.load(open('projects/<id>/state/capability_inventory.json'))
print(json.dumps(registry.discovery_summary(inventory=inv, constraints={'no_paid': False}), indent=2))
"
```


**Animation-specific readiness:**

| Capability | Where it comes from | Impact if missing |
|------------|---------------------|-------------------|
| Timeline, titles, transitions, captions, export | FilmCraft (`native_apps[]`, `composition.ready`) | Critical — nothing can be assembled or exported |
| Motion graphics, kinetic type, animated charts, particle/light plates | EffectCraft | No bespoke motion plates — templated FilmCraft titles and FilmCraft motion keyframes only |
| 2D vector / tweened / bone animation, ink-style self-drawing doodles | AniCraft (early alpha upstream) | No vector animation — use EffectCraft or another approach |
| Diagrams, charts, code cards, vector art | VectorCraft | No native vector artwork — supplied art or generated stills |
| Still compositing / development and colour of stills | PhotoCraft / LightCraft | Stills go in ungraded |
| Multitrack mix / loudness | SoundCraft (optional) | FilmCraft owns the mix (gain, fades, ducking) |
| Stills | `image_selector` (local) or host MCP `image_generation` | No generated illustration |
| Clips | `video_selector` (local) or host MCP `video_generation` / `image_to_video` | No generated motion clips |
| Narration | `tts_selector` (local) or host MCP `tts` | Text-led or music-led only |

A native app that is not eligible comes with a fix proposal (`native_app_status` → `fix`). Present it; never register, install or launch anything without the user's yes. Record all findings. **Do not propose an approach that needs an app or capability you don't have** without saying what it would take.

**Blocked — no native equivalent (say so plainly, never fake it):**

- **Equation/math animation** (LaTeX equations, morphing formulas, plotted functions): no reviewed native app renders it. Offer: the user supplies rendered plates (MOV/MP4 or PNG sequence) that FilmCraft places; or simple shapes and text tweened in AniCraft/EffectCraft (no LaTeX typesetting).
- **3D worlds** (fly-throughs, terrain, free-viewpoint cameras): no native scene renderer. Offer: supplied rendered plates (EXR/PNG sequence or MOV). Host MCP `3d_generation` makes assets (models), not scene renders; `3d_scene_rendering` counts only if a connected server actually offers it.
- **Synthetic terminal scenes**: record a real terminal with `screen_recorder` / `cap_recorder` instead.
- **Word-by-word animated captions**: accept FilmCraft caption styling, or author caption plates in EffectCraft/AniCraft.

### Step 3: Animation Approach Selection

This is the key differentiator from the explainer proposal. **Present the user with concrete animation approaches, explain what each looks like, which app or capability makes it, and what is ready now.**

Before locking the approach or visual identity, read `skills/meta/taste-direction.md` and write a `production_plan.taste_profile`. The three dials (`visual_variance`, `motion_intensity`, `information_density`) should explain whether the concept needs calm data builds, kinetic typography, dense diagrams, reference stills, or a custom/atelier visual system.

#### Step 3a: Capability Scan

Render the scan from the discovery summary — native apps first, then admitted MCP capabilities, then local tools (the Capability Menu format in `docs/AGENT_GUIDE.md`). **Do not hardcode server names, models or costs** — they drift; read them from the summary and the inventory.

```
WHAT CAN RUN NOW
  Timeline & export:   FilmCraft {version} ({verified by hash}) — {connected | blocked: reason}
  Motion graphics:     EffectCraft — {eligible | blocked: reason}
  Vector animation:    AniCraft — {eligible | blocked: reason}
  Vector art:          VectorCraft — {eligible | blocked: reason}
  Stills / colour:     PhotoCraft, LightCraft — {...}
  Audio mix:           SoundCraft — {eligible | blocked: reason} (optional)
  Image generation:    {admitted MCP servers: execution, cost, data transfer} / local: {image_selector tools}
  Video generation:    {...}
  Narration:           {...}

WHAT IT WOULD TAKE (your call — nothing happens without your yes)
  {fix proposals from native_app_status; MCP servers not admitted and why}

BLOCKED (no native equivalent)
  {only those the concepts touch: math animation, 3D worlds, ...}
```

**Rules for this output:**
- Every app, server, capability and fix comes from the discovery summary, `native_app_status` and the inventory. Don't type them from memory.
- Never cite a cost that isn't live: a local tool's `estimate_cost`, or the cost an MCP server itself reports. Unknown cost is shown as unknown — never as free.
- There are no provider menus and no key setup. Remote generation is reached only through MCP servers the user connected to the host and the policies admit.

**Present this scan to the user.** Say: "Here's what can run right now. Based on this, here are your animation approach options."

#### Step 3b: Animation Approach Decision Matrix

| Approach | What It Looks Like | Who Makes Which File | Cost Source | Status |
|----------|-------------------|----------------------|-------------|--------|
| **A: Illustrated stills in motion** (`image_animation`) | 2-3 related stills per scene, camera moves and dissolves between them, atmosphere (particles, mist, light rays) on top. Still-led — says so. | Stills: `image_selector` or host MCP `image_generation`; grade: LightCraft. Atmosphere plates: EffectCraft movie files. Camera moves + dissolves: FilmCraft | Per-image from `estimate_cost` or the server's reported cost | FilmCraft placement and cross dissolve live-verified; motion parameter names read live; EffectCraft card-documented |
| **B: Generated clips** (`clip_video`) | Generated video clips assembled as a story. Most cinematic, least consistent. | `video_selector` (local video models) or host MCP `video_generation` / `image_to_video`; FilmCraft cuts | Per-clip from `estimate_cost` or the server's reported cost | Depends on what is admitted |
| **C: Motion graphics** (`motion_graphics`) | Kinetic typography, animated charts and KPIs, logo and shape animation, data-driven storytelling. | EffectCraft compositions + keyframes rendered to movie files; chart/diagram art from VectorCraft; simple titles as FilmCraft `graphics.newText` | Local apps, no generation fee | Card-documented, needs live confirmation |
| **D: Vector animation** (`vector_animation`) | 2D tweened, shape-tweened or bone-rigged vector animation; ink-style doodles that draw themselves. | VectorCraft SVG → AniCraft (tweens, motion paths, bones, cameras) → `file.export_video` (or a PNG sequence rendered to a movie in EffectCraft) → FilmCraft | Local apps, no generation fee | Card-documented; the route has not been exercised end to end |
| **E: Diagram builds** (`diagram_build`) | Process flows and architecture diagrams that build layer by layer. | VectorCraft diagram layers (SVG/PNG) revealed in EffectCraft/AniCraft, or placed as timed FilmCraft V2 overlays | Local apps, no generation fee | Card-documented |
| **F: Mixed** (`mixed`) | Any of the above per scene. Most flexible. | Per scene | Sum of the per-scene sources | Partial |
| **Blocked: math / 3D plates** | Equation/math animation, 3D scene rendering | User-supplied rendered plates placed by FilmCraft | — | Blocked natively — offer supplied plates |

**Rule:** do not fill in a dollar figure in the Cost Source column from memory. Read every cost live at proposal time.

**For each viable approach, present to the user:**

```
APPROACH A: Illustrated stills in motion
─────────────────────────────────────────
What it looks like: two or three related stills per scene, dissolving into each
other while the camera drifts (zoom, pan, parallax-style moves), with atmosphere
plates (fireflies, mist, light rays) layered on top. It reads as moving
illustration, not as character acting.

Who makes what:
  Stills        → {local image_selector tool | admitted MCP image_generation server}
  Colour        → LightCraft (develop, export)
  Atmosphere    → EffectCraft composition rendered to a movie file
  Motion, cuts  → FilmCraft (motion keyframes, cross dissolve), export

Ready now: {from the scan}. Would need: {fix proposals / approvals}.
Estimated cost for 30s: {from estimate_cost / the server's reported cost — never typed}.

APPROACH D: Vector animation
────────────────────────────
What it looks like: clean 2D vector shapes and characters that move with tweens,
motion paths or bones; optionally drawn on stroke by stroke like an ink doodle.

Who makes what:
  Artwork   → VectorCraft (SVG)
  Animation → AniCraft (imports the SVG, keyframes, exports a movie or PNG sequence;
              its video export runs an ffmpeg child process and needs your approval)
  Assembly  → FilmCraft

Ready now: {from the scan}. Note: AniCraft is early alpha upstream; the sample
proves the route before full production.
```

**Critical principle: Surface capabilities, don't hide limitations.** The user should know exactly what's possible right now vs. what needs setup or is blocked.

**Rules for this section — same as Step 3a:**
- Every app, server, model and cost comes from the discovery summary, the inventory, or a tool's live `estimate_cost`.
- The `{placeholder}` tokens above are for the agent to fill, not paste literally.
- If you find yourself typing a vendor name, a key name or a per-unit dollar cost into this section, stop. Those drift between releases; hardcoding them in a director skill is a governance regression.

#### Step 3c: Approach Selection Rules

- If the topic is visual/artistic (anime, illustration, fantasy) → **Approach A**, or **D** when the style is flat vector
- If the topic involves data/statistics/business → **Approach C** (motion graphics) or **Approach E** (diagram builds)
- If the topic involves math/physics → **Approach C/E** for charts and geometry built from shapes; equation-heavy animation is **blocked** — offer supplied plates and say what the native alternative cannot do (no LaTeX, no formula morphing)
- If the topic is abstract/conceptual and budget allows → **Approach B** for key moments
- If no paid or remote generation is admitted → **Approach C, D or E** (native apps, no generation fee) with local stills or clips where they exist
- If the user wants maximum quality and generation is admitted → **Approach F** (generated clips for hero shots + motion graphics for data)
- **Always offer at least one option that needs no paid generation** alongside paid approaches
- **Never silently downgrade** — if the best approach needs an app or server the user doesn't have, say so explicitly

### Step 3d: Mood Board (Before Concepts)

Before developing full concepts, present a quick mood board to catch direction mismatches early:

- **3-5 reference images** (animation style examples from web search — show what each approach LOOKS like)
- **Color palette direction** (2-3 options, e.g. clean data-viz vs vibrant motion graphics vs sketchy hand-drawn)
- **Tone references** ("Think: 3Blue1Brown meets Kurzgesagt" or "Think: Pixar short meets infographic")
- **1-2 animation style samples** (motion graphics: smooth data transitions; vector animation: tween and stroke-reveal character; generated clips: cinematic motion)

Ask: **"Does this FEEL like what you're imagining? Any of these off-track?"**

This catches style misalignment before concept design. If the user expected hand-drawn and you're heading toward data-viz, better to know now.

### Step 4: Progressive Reveal and Concept Design

Don't dump the full proposal at once. Build understanding step by step:

1. **Research summary** (2-3 sentences): "Here's what I found..."
   → User reacts, course-corrects if needed.
2. **Mood board** (from Step 3d — already presented)
   → User confirms animation style direction.
3. **Concept options** (3+ approaches):
   → Present below.
4. **Invite mixing** (see Step 5b below).
5. **Production plan for selected concept** (native plan, cost, approvals):
   → User approves budget and approach.

Build **at least 3 genuinely different concepts.** Start from the `angles_discovered` in the research brief and the animation approach analysis.

For each concept, specify:

#### 4a: Title and Hook

**Hook construction patterns for animation:**

| Pattern | Template | When to Use |
|---------|----------|-------------|
| **Visual surprise** | "Watch [thing] transform into [unexpected thing]." | When the animation itself IS the hook |
| **Misconception flip** | "You've been visualizing [topic] wrong. Here's what it actually looks like." | When common mental models are wrong |
| **Progressive reveal** | "Start with [simple]. End with [complex]. Every step animated." | When the topic has layered complexity |
| **Impossible camera** | "What if you could see [invisible process] happening in real time?" | When animation reveals the unseeable |
| **Data surprise** | "[Counterintuitive number]. Watch it happen." | When animated data is more powerful than static |

**Rules:**
- Hook must be under 20 words
- Hook must promise a VISUAL experience, not just information
- Hook must be grounded in a specific research finding

#### 4b: Animation Approach and Visual Identity

For each concept, specify:
- **Animation approach**: `image_animation` / `clip_video` / `motion_graphics` / `vector_animation` / `diagram_build` / `mixed`
- **Why this approach**: grounded in technique research AND the capability scan from Step 3
- **Who makes the files**: which native app, local tool or admitted MCP capability per asset type (from the scan — e.g. "stills from the admitted image_generation server, atmosphere from EffectCraft")
- **Reuse strategy**: What's the visual system? (recurring motifs, layout grid, color scheme, transition family)
- **Complexity estimate**: How many unique scene types vs. reusable templates (EffectCraft compositions, AniCraft symbols, VectorCraft layouts)?
- **Visual identity**: palette, typography, texture, motion energy, and why they fit this subject, audience, and platform
- **Playbook strategy**: preset if it truly fits, or a custom playbook generated via `src/storytold_video/playbooks/playbook_generator.py`

**Important:** Do not reduce animation identity to a preset name. A physics explainer, a startup launch video, and a dreamy anime short may all be EffectCraft motion assembled in FilmCraft, but they should not share the same color logic, typography, or motion cadence.

#### 4c: Narrative Structure

Choose from: `myth_busting`, `problem_solution`, `data_narrative`, `comparison`, `timeline`, `journey`, `analogy`, `progressive_build`, `transformation`

**Animation-specific structure: `progressive_build`** — start simple, add complexity layer by layer. This is the classic 3Blue1Brown approach and works exceptionally well for math/technical topics.

#### 4d: Duration and Platform

| Platform | Duration Range | Word Budget (150 WPM) |
|----------|---------------|----------------------|
| TikTok | 30-60s | 65-150 words |
| YouTube Shorts | 30-60s | 65-150 words |
| YouTube | 60-300s | 150-750 words |
| LinkedIn | 60-120s | 150-300 words |

**Animation note:** Animation videos can be longer than live-action explainers because the visual density sustains attention. A 3-minute math animation holds attention better than a 3-minute talking head.

#### 4e: Concept Diversity Check

- [ ] No two concepts use the same animation approach
- [ ] No two concepts use the same narrative structure
- [ ] At least one concept needs no paid generation (native apps plus local tools)
- [ ] At least one concept leverages the most surprising data point
- [ ] Each concept's approach is grounded in the capability scan AND technique research
- [ ] Each concept states which apps, servers and approvals it needs (and flags any the user doesn't have, or any blocked capability)

### Step 5: Present Concepts and Get Selection

Present all concepts clearly to the user. For each concept, show:

1. **Title** and **hook** — the creative pitch
2. **Animation approach** — what the video will LOOK like (with a plain-language description)
3. **Why this works** — research backing, in one sentence
4. **Duration** — how long
5. **Reuse strategy** — "5 scenes built from 2 templates" vs "8 unique scenes"

#### Step 5b: Invite Mixing

After presenting concepts, always say something like:
> "You can also mix elements — for example, Concept A's hook with Concept C's animation approach, or Concept B's narrative with Concept A's visual style. What speaks to you?"

If the user mixes, create a new hybrid concept entry in the proposal_packet with clear attribution: "Hook from Concept A, animation approach from Concept C, narrative structure from Concept B."

Let the user select, combine, modify, or redirect.

Record the selection in `selected_concept` with rationale and any modifications.

### Step 6: Build the Production Plan

For the selected concept, design the native plan and the stage-by-stage plan.

**Native plan** (present it as a table; every row names a file and its maker):

| File(s) | Made by | Status / approval |
|---------|---------|-------------------|
| Narration WAV per section | `tts_selector` (local) or host MCP `tts` | `paid_mcp` / `external_asset_transfer` if remote |
| Scene stills | `image_selector` (local) or host MCP `image_generation`; LightCraft colour | as above; `model_download` if local weights are not cached |
| Motion-graphics plates (movie files) | EffectCraft compositions + keyframes, rendered with `renderQueue.*` | card-documented |
| Vector animation (movie or PNG sequence) | AniCraft (imports VectorCraft SVG), `file.export_video` | card-documented; ffmpeg child process needs explicit approval |
| Diagrams, charts, code cards (SVG/PNG) | VectorCraft (`draw_shape`, `draw_path`, `add_text`, `set_paint`, `export`) | card-documented; no automatic syntax highlighting |
| Music | the approved music plan (below) | per source |
| Mix | FilmCraft (A1–A3, `clip.audioGain`, fades, `essentialSound.generateDucking`) or SoundCraft bounce (`audio_mix_owner: soundcraft`) | FilmCraft live-verified; SoundCraft card-documented |
| Titles, transitions, captions, final export | FilmCraft (`graphics.newText`, `sequence.applyVideoTransition`, `captions.import`, `file.exportMedia`) | live-verified |
| Math / 3D plates (if any) | supplied by the user | blocked natively |

**Music plan (mandatory).** Check and present every source: `registry.get_by_capability("music_library")` (and the tracks in `music_library/`), `registry.get_by_capability("music_search")` (stock search such as `pixabay_music`, `freesound_music`), `registry.get_by_capability("music_generation")` (local `comfyui_music`) plus host MCP `music_generation` if admitted; a track the user supplies; or no music. Record the choice in `production_plan.music_source`.

```
PRODUCTION PLAN (Animation Pipeline)

render_runtime: native            # FilmCraft owns timeline + export
renderer_family: animation-first
composition_mode: [templated | atelier]
audio_mix_owner: [filmcraft | soundcraft]
animation_mode: [selected approach]
reuse_strategy:
  recurring_motifs: [list]
  layout_system: [description]
  transition_family: [type]
  typography_hierarchy: [levels]
  estimated_unique_scenes: [N]
  estimated_reusable_templates: [N]

stages:
  script:     no tools — "Script must be written in animation beats — one visual idea per section"
  scene_plan: no tools — "Scene plan names the approach and the maker app per scene, and template reuse"
  assets:     [native apps, local tools, admitted MCP capabilities from the native plan]
              cost: [itemized from estimate_cost / server-reported cost]
              notes: "Reusable motifs made once, referenced by multiple scenes"
  edit:       no tools — "Edit must preserve hold times and staggered reveals"
  compose:    video_compose plan/preflight/verify; FilmCraft executes
              notes: "Text and diagrams must remain sharp at final resolution"
  publish:    no tools — metadata work
```

### Step 7: Build the Cost Estimate and Approvals

Itemize every paid or consequential operation. Native apps run locally with no generation fee; cost lines come from admitted paid MCP servers and any local tool whose `estimate_cost` is non-zero.

```
COST ESTIMATE
├── Narration: [local tool | MCP server] × 1 run        [estimate_cost / server-reported]
├── Stills: [local tool | MCP server] × N               [...]
│   (N unique + M reused = total scenes)
├── Clips: [local tool | MCP server] × K (if any)       [...]
├── Music: [source]                                      [...]
├── Motion graphics / vector animation / diagrams       native apps — no generation fee
└── TOTAL ESTIMATED                                      [sum; unknown stays unknown]
    Budget cap: [approved_budget_usd]
    Verdict: within_budget / over_budget
    Headroom for revisions: [...]

APPROVALS NEEDED (recorded in src/storytold_video/state/production_state.py)
  paid_mcp                — [servers, sample vs batch]
  external_asset_transfer — [which user assets go to which remote server]
  model_download          — [local weights not yet cached]
  native fixes            — [registrations or installs the user must authorise]
```

**Animation cost note:** motion graphics, vector animation and diagram builds made in native apps have no generation fee, so animation can be much cheaper than an explainer full of generated clips — the main costs are narration and any generated stills or clips. The real cost of native work is iteration time; atelier pieces need more of it.

### Step 8: Assemble the Approval Gate

```
────────────────────────────────────────
PROPOSAL READY FOR APPROVAL

Concept: [selected title]
Animation approach: [approach] — [plain description]
Native plan: [apps → files], FilmCraft assembles and exports (render_runtime: native)
Composition mode: [templated | atelier] — [why]
Duration: [X] seconds for [platform]
Reuse strategy: [N] unique scenes from [M] templates
Music: [source]
Estimated cost: [estimate] of [budget] budget
Approvals needed: [paid_mcp / external_asset_transfer / model_download / native fixes]
Blocked / not included: [anything the brief asked for that cannot be made natively]

Proceed? (approve / approve with changes / reject)
────────────────────────────────────────
```

**Critical rule:** The pipeline MUST NOT proceed past this stage without explicit approval.

### Step 9: Submit

Validate the `proposal_packet` artifact against `src/storytold_video/schemas/artifacts/proposal_packet.schema.json` and submit. Log `composition_mode` in `decision_log`.

## How This Connects Downstream

| Downstream Stage | What It Takes From proposal_packet |
|------------------|------------------------------------|
| Script Director | `selected_concept` (title, hook, key_points, animation_mode, narrative_structure) + research data |
| Scene Director | `selected_concept.animation_mode` + `reuse_strategy` + `production_plan.playbook` |
| Asset Director | the native plan — which app, local tool or admitted MCP capability makes each file |
| Edit Director | `render_runtime`, `renderer_family`, `composition_mode`, `delivery_promise` (carried unchanged) |
| Executive Producer | `cost_estimate` — initializes budget tracking |
| All stages | `approval.approved_budget_usd` — hard spending cap |

## Common Pitfalls

- **Not showing the Capability Scan**: The user must know what can run BEFORE seeing concepts. Don't hide blocked apps, unadmitted servers or missing approvals.
- **Ignoring approach feasibility**: If the app or capability an approach needs isn't ready, don't propose it without saying what it would take (the `native_app_status` fix, or which MCP capability is missing). Do not hardcode key names or setup steps — there is no key setup.
- **Offering a runtime choice**: `render_runtime` is always `native`; there is no runtime decision to present.
- **Pretending blocked work is possible**: equation animation and 3D scene rendering have no native route. Offer supplied plates or a shape-based native alternative and say what is lost.
- **Three versions of the same concept with different titles**: Structural diversity means different animation approaches, different narrative structures, different hooks.
- **Not leveraging native apps**: motion graphics, vector animation and diagram builds have no generation fee. If proposing expensive generated video, justify why native motion won't work.
- **Over-promising visual complexity**: 20 unique hand-crafted scenes is not realistic. Design reuse strategies that look varied but share underlying templates.
- **Skipping the approval gate**: This is the whole point of pre-production. No shortcuts.
- **Ignoring mathematical accuracy**: If the research brief flagged technical accuracy constraints, the concept MUST respect them. A beautiful but wrong animation is a failure.
- **Not distinguishing image_animation from clip_video**: Illustrated stills in motion (Approach A) are stills moved by FilmCraft motion keyframes and dissolves; generated clips (Approach B) are actual video from a video model. The user should understand this distinction clearly.
- **Silent downgrades**: If the user picked an approach and its maker fails or is blocked, STOP and tell them. Never silently fall back to text cards, diagram stills or a slideshow.

## When You Do Not Know How

If you encounter a generation technique, model behavior, or prompting pattern you are unsure about:

1. **Search the web** for current best practices — models and APIs change frequently, and the agent's training data may be stale
2. **Check `.agents/skills/`** for existing Layer 3 knowledge (model prompting packs such as `flux-best-practices`, usable when an admitted MCP server or a local route offers that model; animation-principle packs such as `gsap-*`, `framer-motion`, `lottie-bodymovin` as technique, not as a runtime)
3. **If neither helps**, write a project-scoped skill at `projects/<project-name>/skills/<name>.md` documenting what you learned
4. **Reference source URLs** in the skill so the knowledge is traceable
5. **Log it** in the decision log: `category: "capability_extension"`, `subject: "learned technique: <name>"`

This is especially important for:
- **Video generation prompting** — models respond to specific vocabularies that change with each version
- **Image model parameters** — optimal settings differ between models and evolve
- **Audio quirks** — voice, music generation and TTS each have model-specific best practices
- **Native app commands** — read them live (`command_list`, `anicraft_commands`, the EffectCraft tool list) instead of guessing ids

Do not rely on stale knowledge. When in doubt, search first.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
