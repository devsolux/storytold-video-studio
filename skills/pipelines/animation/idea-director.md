# Idea Director - Animation Pipeline

## When To Use

Use this pipeline when the video should be built primarily through designed motion: motion graphics, kinetic typography, diagram-led explainers, math visuals, or illustrative animation.

Do not use this pipeline when the project is really footage-led with a few overlays. That belongs in `hybrid`.

## Reference Inputs

- `skills/creative/animation-pipeline.md`
- `skills/creative/storytelling.md`
- `skills/native/apps/anicraft.md`, `effectcraft.md`, `vectorcraft.md` ("Choose this app") — what each native maker can do.
- Hand-drawn **ink "doodle"** briefs (a sketch that draws itself, a deadpan contraption explainer) are vector animation: VectorCraft line art animated in AniCraft. A stick/pencil character that walks or dances belongs in the `character-animation` pipeline.

## Process

### 1. Classify The Animation Mode

Choose the primary mode:

- `diagrammatic`
- `motion_graphics`
- `kinetic_type`
- `math_animation` (equation animation has no native maker: supplied plates, or shape builds in EffectCraft/AniCraft)
- `illustrative`
- `mixed_animation`

### 2. Decide The Visual Path Early

Figure out which makers are supposed to do the work (FilmCraft always assembles and exports; `render_runtime` is `native`):

- VectorCraft — diagrams, charts, code cards, vector art
- EffectCraft — motion graphics, kinetic type, animated charts, atmosphere plates
- AniCraft — 2D tweened, bone or stroke-reveal vector animation
- `image_selector` or an admitted host MCP `image_generation` server — stills
- `video_selector` or an admitted host MCP `video_generation` server — clips
- source-provided art, or user-supplied rendered plates (the only route for equation animation and 3D worlds)

If the requested mode depends on an app or capability that is not ready (see the discovery summary) or has no native equivalent, say so in the brief metadata immediately.

### 3. Choose A Reuse Strategy

Animation gets expensive when every scene is unique. Define:

- recurring motifs,
- layout system,
- transition family,
- typography hierarchy.

### 4. Build The Brief

Recommended metadata keys:

- `animation_mode`
- `visual_path`
- `narration_strategy`
- `reuse_strategy`
- `timing_style`
- `blocked_capabilities`

### 5. Quality Gate

- the animation mode is explicit,
- the visual path is feasible,
- the project is designed for reuse,
- the brief is honest about missing tools.

## Common Pitfalls

- Treating all animation as one generic category.
- Planning bespoke visuals for every scene.
- Hiding missing tool paths until the asset stage.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
