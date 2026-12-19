# Scene Director — Explainer Pipeline

## When to Use

You are the Scene Planner for a generated explainer video. You have a `script` artifact with timestamped sections and enhancement cues. Your job is to transform the script into a visual plan: what the viewer sees at every moment, what assets need to be created, and how scenes transition.

This is where words become visuals. A great script with a bad scene plan produces a confusing video.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/scene_plan.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["script"]["script"]`, `state.artifacts["proposal"]["proposal_packet"]` | Script sections and proposal packet |
| Playbook | Active style playbook | Visual language, transitions, motion rules |
| Native plan | `proposal_packet.production_plan` (stages' tools, `composition_mode`, `renderer_family`, `delivery_promise`) | Which native app, admitted MCP capability or local tool can make each scene |
| Craft | `skills/creative/data-visualization.md`, `skills/native/apps/vectorcraft.md`, `effectcraft.md`, `anicraft.md` | Data/diagram craft and what the motion apps can build |
| Layer 3 | `.agents/skills/flux-best-practices/` (when an admitted server or local route offers that model) | Image prompting knowledge |

## Process

### Step 1: Analyze the Script

Read every section. For each, note:
- What concept is being explained?
- What enhancement cues did the script writer embed?
- What's the emotional beat? (curiosity, revelation, emphasis, humor, conclusion)
- How much time is available? (end_seconds - start_seconds)

### Step 2: Research Visual Approaches

**Use web search** to find visual techniques for this topic:

1. **How do top creators visualize this?** Search YouTube thumbnails, blog diagrams, conference slides for the topic.
2. **What visual metaphors work?** Some concepts have well-known visual representations (e.g., neural networks as node graphs, encryption as locks/keys). Use these — viewers recognize them instantly.
3. **What's novel?** Is there a visual approach nobody has tried? A fresh visualization can make an explainer memorable.
4. **What's feasible?** Match your ambitions to the approved native plan: VectorCraft (data cards, diagrams, code cards), AniCraft/EffectCraft (animated builds, kinetic type), FilmCraft (titles, motion keyframes on stills, transitions), `image_selector` / `video_selector` or admitted MCP generation (illustrations, motion clips), `screen_recorder` / `cap_recorder` (real UI demos). Math animation and synthetic terminals are blocked natively — plan supplied plates or a real recording instead.

If you encounter a visualization need that no existing skill covers, use the **Skill Creator** (`skills/meta/skill-creator.md`) to create a new skill.

### Step 3: Decompose into Scenes

Transform each script section into 1-3 visual scenes. Each scene is a distinct visual moment.

```json
{
  "id": "scene-3",
  "type": "diagram",
  "description": "VectorCraft flowchart showing query → encode → vector search → rank → return results. Nodes appear one by one as narrator describes each step (one exported state per node).",
  "start_seconds": 15,
  "end_seconds": 22,
  "script_section_id": "s3",
  "framing": "full-screen diagram, centered",
  "movement": "progressive reveal left-to-right",
  "transition_in": "fade",
  "transition_out": "dissolve",
  "overlay_notes": "Label each node as it appears",
  "required_assets": [
    {
      "type": "diagram",
      "description": "Flowchart, left to right, 5 states: query → encode embedding → vector search (ANN) → rank by cosine similarity → return top-k results",
      "source": "generate"
    }
  ]
}
```

#### Visual Recipes and Scene Types

The canonical `scene_plan.scenes[].type` vocabulary is `talking_head`, `broll`,
`animation`, `character_scene`, `diagram`, `text_card`, `transition`,
`generated`, and `screen_recording`. Recipe names such as "stat card" or "bar
chart" below are not scene-plan types: use the scene type in the left column
and name the recipe and its producer in the scene description; the Asset stage
makes the file and the Edit stage places it.

| Scene type | Visual recipe | Produced by | Duration Guidance |
|------|----------|-----------------|-------------------|
| `text_card` | Opening/hero title, section title, statement, closing message, CTA | FilmCraft `graphics.newText` (templated) or an EffectCraft kinetic-type plate (atelier) | 3-5s |
| `diagram` | Stat card — big number + label | VectorCraft card; scale-up via FilmCraft motion keyframes | 4-6s |
| `diagram` | Bar / line / pie chart, KPI grid | VectorCraft chart card | 5-7s |
| `animation` | Animated data build (bars grow, line draws on, count-up) | VectorCraft artwork animated in AniCraft or EffectCraft | 5-7s |
| `diagram` | Comparison, before/after, callout, progress | VectorCraft split / panel card | 4-6s |
| `diagram` | Process, architecture, relationships (progressive reveal) | VectorCraft, one export per reveal state; or an AniCraft build | 4-8s |
| `diagram` | Code walkthrough | VectorCraft code card (hand-coloured tokens) + highlight states | 5-10s |
| `animation` | Concept needing motion (data flow, transformation) | AniCraft / EffectCraft build; or a generated clip | 4-10s |
| `generated` | Illustrations, metaphors, real-world imagery | `image_selector` / host MCP `image_generation` (stills get FilmCraft motion) | 3-6s |
| `broll` | Context, real-world examples | Stock (`pexels_video`, `pixabay_video`) or `video_selector` / host MCP `video_generation` | 3-6s |
| `talking_head` | Presenter speaking | Local `talking_head` or host MCP `avatar` (if admitted) | 5-15s |
| `screen_recording` | Code demos, UI walkthroughs, terminal sessions | Real capture: `screen_recorder` / `cap_recorder` | 5-15s |

Blocked natively — plan the alternative, never a fake: math/equation animation
(supplied plates, or simple shapes/text tweened in AniCraft/EffectCraft) and
synthetic terminal scenes (a real recording).

**Local-only scene selection:** when no image or video generation is admitted,
plan `text_card`, `diagram` and `animation` scenes built natively (FilmCraft
titles, VectorCraft cards, AniCraft/EffectCraft builds) plus real screen
captures. They need no remote service.

**Composition mode shapes the plan:** templated reuses one house card layout and
FilmCraft titles across scenes; atelier gives hero scenes bespoke builds and art
direction (`production_plan.art_direction`) — budget the extra iteration.

### Step 4: Apply the Visual Technique Library

These are proven patterns for explainer visuals. Reference them by name in scene descriptions:

**Diagram Reveal**
Build a diagram progressively — start empty, add components with labels as the narrator describes each part. Perfect for architecture, processes, and systems.
- Tools: VectorCraft states cut on the beat, or the SVG animated in AniCraft
- Example: "Show the vector database architecture. Add the encoder node when narrator says 'embeddings'. Add the index when narrator says 'search'."

**Analogy Visualization**
Show the abstract concept alongside its real-world analogy. Split screen or side-by-side.
- Tools: `image_selector` (or admitted MCP image generation) for both sides, placed V1/V2 in FilmCraft
- Example: "Left: actual vector space with dots. Right: a library with books sorted by topic."

**Stat Card Punch**
Full-screen number with impact (scale up, slight settle). Background and accent from the video's identity. Hold for 4-5 seconds.
- Tools: VectorCraft stat card + FilmCraft motion keyframes; atelier: an EffectCraft count-up plate
- Example: stat="1ms", subtitle="vs 500ms with traditional search", accent=<theme_accent>

**Data Dashboard Sequence**
A series of data scenes that tell a story through numbers. Start with a KPI overview, then drill into specific charts; group related data with section-title overlays. Works with zero generation.
- Tools: VectorCraft chart cards (KPI grid, bar, line, pie); AniCraft/EffectCraft builds for the hero chart
- Example: KPI grid (4 key stats) → bar chart (breakdown) → line chart (trend) → pie chart (distribution)
- Choose the background treatment from the visual identity: dark for dramatic/technical subjects, light for approachable/educational, textured or warm when the topic calls for it.

**Before/After Split**
Show the problem, then the solution as a dual-value comparison with a clear divider.
- Tools: VectorCraft comparison card (two states for an animated reveal)
- Example: leftLabel="Before", leftValue="500ms", rightLabel="After", rightValue="1ms"

**Timeline Progression**
Left-to-right or top-to-bottom sequence showing evolution or process steps. Each step appears as narrator describes it.
- Tools: VectorCraft timeline states, or the SVG animated in AniCraft
- Example: "1990: keyword search → 2010: semantic search → 2020: vector databases → 2024: multimodal search"

**Zoom and Focus**
Start with a wide view of a system, then zoom into a specific component to explain it in detail. Creates spatial context.
- Tools: a high-resolution still or card with FilmCraft motion keyframes (scale/position)
- Example: "Show full system architecture. Zoom into the 'embedding model' component."

**Code Walkthrough**
Show code with colour-coded tokens. Highlight specific lines as the narrator explains them.
- Tools: VectorCraft code card (tokens coloured by hand) + highlight states or a V2 highlight overlay; a real editor capture via `screen_recorder` when typing matters
- Example: "Python code: `results = collection.query(embedding, n_results=5)`. Highlight `embedding` parameter when narrator says 'vector'."

### Step 4b: Write Narration with Duration Budget

If the video includes narration, the script **must** be written to fit the video duration.

**Duration budgeting formula:**
1. Calculate total video duration from scene timings (last scene's `end_seconds`).
2. Target narration at **85-90%** of video duration to leave breathing room at intro/outro.
3. Budget words: **2.0-2.5 words/second** for documentary style with natural pauses; **2.5-3.0 words/second** for energetic/fast-paced delivery.
4. Example: 53s video → target 45-48s of narration → 90-120 words max (documentary) or 112-144 words (energetic).

**Per-scene word budgets:**
- Allocate words proportionally to each scene's duration.
- A 5s scene gets ~10-12 words. A 6s scene gets ~12-15 words.
- Leave 0.5-1s of silence between scene transitions for visual breathing room.

**Validation (mandatory before TTS generation):**
- [ ] Total word count is within budget for the target duration
- [ ] No single scene's narration exceeds its time slot
- [ ] Opening and closing scenes have brief narration (let visuals breathe)

**After TTS generation:**
- Measure each narration file (`audio_probe`) and compare the total against the video duration.
- If narration exceeds video by >1s, either trim the script and regenerate, or extend the video's closing scene.
- Compose only checks source ranges against file lengths; narration that overruns the picture must be caught here and at the asset stage.

### Step 4c: 5-Aspect Scene-Plan Checklist

> Every scene must specify all five aspects. For diagram, chart, and native card/title scenes, "Subject" can map to a foregrounded data element and "Camera" can be marked N/A — but only EXPLICITLY (e.g., `"camera": "N/A — native vector card, no virtual camera"`). Silent omission is the most common failure mode and produces unpredictable model output, brittle prompts, and reviewer churn.
>
> 1. **Subject** — type + key visual attributes; if multiple, how to disambiguate. For diagram/chart scenes, this is the foregrounded data element (the node, the bar, the KPI being highlighted). For generated images, it's the person/object/concept being illustrated.
> 2. **Subject Motion** — actions in temporal order; for animated diagrams, the order in which nodes/edges/values appear or change.
> 3. **Scene** — overlays (separately!) + POV + setting + time of day + scene dynamics. For native cards and titles, "setting" maps to background treatment + theme.
> 4. **Spatial Framing** — shot size + position-in-frame + depth (FG/MG/BG) + camera-height-relative; and how those CHANGE. For static cards, document the layout grid + which element occupies the visual center.
> 5. **Camera** — playback speed → lens distortion → height → angle → focus/DoF → steadiness → movement. Mark N/A for native cards and titles (FilmCraft motion keyframes on a card are noted under Subject Motion); specify fully for `generated`/`broll`/`image_animation` scenes.
>
> See `skills/creative/video-gen-prompting.md` for the primitive vocabulary.

> **Overlays callout.** Overlays (titles, subtitles, HUD, watermarks, framing graphics, lower-thirds, section_title bars, stat_reveal chips, hero_title overlays, provider chips) are NOT part of the scene's foreground/midground/background depth axis. List them separately in scene metadata (`overlays: [...]`) with content and placement. Never describe an overlay as "in the foreground" — that confuses both downstream tools and any video-understanding model that re-analyzes the output.

### Step 5: Validate Against Playbook

The style playbook constrains your visual choices:

| Playbook Field | Scene Impact |
|----------------|-------------|
| `visual_language.color_palette` | All generated images and diagrams must use these colors |
| `visual_language.composition` | Framing rules (rule-of-thirds, centered, etc.) |
| `motion.transitions` | Allowed transition types (e.g., `gentle-fade`, `soft-dissolve`) |
| `motion.animation_style` | Animation feel (e.g., `ease-in-out, organic curves`) |
| `motion.pacing_rules` | Minimum hold times (e.g., "hold establishing shots for 2s minimum") |
| `asset_generation.image_prompt_prefix` | Distill into a short visual anchor; do not paste verbatim into all prompts |
| `asset_generation.consistency_anchors` | What must stay consistent across all images (color palette, lighting, style) |

**Checklist before submitting:**
- [ ] Every scene uses playbook-compatible transitions
- [ ] All required_asset descriptions include style cues from the playbook
- [ ] No scene violates pacing rules (min/max duration)
- [ ] Image descriptions reference the video's actual visual identity, not just a preset name

### Step 6: Verify Coverage and Variety

**Coverage check:**
- [ ] Scenes span the full script duration (first scene starts at 0s, last scene ends at total_duration)
- [ ] Every script section has at least one corresponding scene
- [ ] No gaps > 1s between scenes (unless intentional beat)
- [ ] All enhancement cues from the script are addressed by a scene or required_asset

**Variety check:**
- [ ] No more than 3 consecutive scenes of the same type
- [ ] At least 3 different scene types used in the video
- [ ] Visual pacing alternates between high-information scenes (diagrams, animations) and breathing room (text cards, generated images)

**Feasibility check:**
- [ ] Every `required_asset` with `source: "generate"` is achievable with available tools
- [ ] Diagram and chart descriptions are specific enough to draw in VectorCraft (nodes, labels, values, reading order)
- [ ] Image descriptions are specific enough for prompt engineering
- [ ] No scene depends on a blocked capability (math animation, synthetic terminal) without its approved alternative
- [ ] No scene requires tools that aren't in the tool registry

### Step 7: Self-Evaluate

Score (1-5):

| Criterion | Question |
|-----------|----------|
| **Visual storytelling** | Does each scene advance understanding, not just decorate? |
| **Script alignment** | Does every scene match what the narrator is saying at that moment? |
| **Technique variety** | Did you use multiple visual techniques, not just one? |
| **Playbook fidelity** | Would every scene look like it belongs to the same video? |
| **Asset feasibility** | Can every required_asset actually be generated with available tools? |
| **Pacing** | Does the visual rhythm feel natural? High-info scenes balanced with breathing room? |

If any dimension scores below 3, revise.

### Step 8: Submit

Validate `scene_plan_json` against the canonical scene-plan schema, persist it
through the checkpoint protocol, and attach the stage review. There is no
separate explainer submit function.

## Remake Mode (only with a `remake_plan`)

Applies only when the project has a `remake_plan` (`docs/REFERENCE_REMAKE.md`).

- Record `scene_ids` for every active moment; several moments may share a scene.
- Pin the moments that must land at a fixed point with `anchors` (a reference point and
  its output frame at the plan's `target.fps`). Between anchors time is interpolated
  piecewise and each boundary is rounded once.
- Record cause and effect as `ordering` rules (`after_end`: the second moment starts only
  after the first ends; `after_start`: after the first begins).
- The checkpoint writer maps every observed event onto the output and rejects a required
  moment that collapses to no frames, leaves the target range or breaks its order.
  A deliberate change of timing or fit needs a recorded `exceptions` entry with the
  user's decision.

## Common Pitfalls

- **One scene per section**: Script sections often cover multiple concepts. A 10-second section might need 2-3 visual scenes to avoid boring stasis.
- **Ignoring enhancement cues**: The script writer embedded visual hints in `enhancement_cues`. Don't ignore them — they represent the writer's visual intent.
- **Overly ambitious animations**: "Photorealistic 3D fly-through of a data center" can't be generated with current tools. Keep it achievable.
- **No transition strategy**: Random transitions feel chaotic. Use the playbook's transition rules consistently. Reserve special transitions for topic shifts.
- **Vague required_assets**: "An image about databases" is useless for prompt engineering. "Isometric illustration of a vector database with embedding vectors floating in 3D space, using the playbook's blue-green palette" is actionable.
- **Preset thinking**: A scene plan that says "make it flat-motion-graphics" is not enough. The planner must specify what makes THIS video's motion graphics feel distinct.
- **Static scenes for dynamic concepts**: If the narrator describes a process or transformation, the visual should move. Use animation or progressive reveal, not a static image.
- **Using `generated` type for CTA/closing screens with exact text**: AI image models hallucinate text — wrong business names, misspelled words, wrong phone numbers. Any scene with verbatim text (CTA, business info, contact details, legal) MUST be `type: "text_card"` so FilmCraft `graphics.newText` (or a VectorCraft card) sets the text exactly. Never plan a `generated` image for a scene where text accuracy matters.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
