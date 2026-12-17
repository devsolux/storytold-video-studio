# Scene Director - Animation Pipeline

## When To Use

You are converting the script into a feasible animation plan. This is the stage that decides whether the project feels designed or chaotic.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/scene_plan.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["script"]["script"]`, `state.artifacts["proposal"]["proposal_packet"]` | Beat map and tool path |
| Playbook | Active style playbook | Palette, typography, motion consistency |

## Process

### 1. Make An Animatic-Minded Plan

For each scene, define:

- what appears first,
- what changes,
- what is held,
- how the scene exits.

### 2. Limit Transition Families

Choose a small set of transition meanings:

- cut,
- fade,
- slide,
- transform.

### 3. Match Scene Type To Its Maker

Name the maker for every scene (it comes from the approved native plan):

- `diagram` scenes for structured explanation — VectorCraft art, built up in EffectCraft or AniCraft,
- `animation` scenes for motion-first sequences — EffectCraft motion plates or AniCraft vector animation,
- `text_card` for clean high-impact copy moments — a FilmCraft `graphics.newText` title (templated) or an EffectCraft kinetic-type plate (atelier),
- `generated` only where needed — stills or clips from a local tool or an admitted MCP server.

Equation animation and 3D worlds have no native maker; plan them only as user-supplied plates the proposal approved.

**For `image_animation` (illustrated stills in motion):**

Plan each scene as a `generated` scene of 2-3 stills:

- **Images per scene**: 2-3 stills built from the same visual system and nearby seeds, dissolving into each other
- **Camera motion** per still: `zoom-in`, `zoom-out`, `pan-left`, `pan-right`, `ken-burns`, `drift-up`, `drift-down`, `static` — vary per scene to prevent monotony. True parallax needs separated layers animated in EffectCraft or AniCraft; plan it as a motion plate, not a still
- **Atmosphere**: `fireflies`, `petals`, `sparkles`, `mist`, `light-rays` — an EffectCraft plate over the still; match type, colour and density to the scene mood
- **Lighting shift / vignette**: inside the atmosphere plate, or a LightCraft-graded variant of the still
- **Scene duration**: 4-7 seconds per scene. Longer scenes need more stills for dissolve variety.

**Scene variety rules for image_animation:**
- Don't use the same camera motion for consecutive scenes
- Alternate between warm and cool atmosphere types
- Mix close-up and wide establishing shots
- Use titles (section and hero titles) to add narrative structure

**Where each element is realised** (so the edit director can write it):

| Concept | Realised by | Edit field |
|---------|-------------|-----------|
| Camera motion on a still | FilmCraft motion keyframes | cut `transform.animation` |
| Dissolve between A/B stills | FilmCraft cross dissolve | cut `transition_in` / `transition_out`: `dissolve` |
| Particles, mist, light rays | EffectCraft plate (movie with alpha) | `overlays[]` entry |
| Lighting gradient, vignette | EffectCraft plate or LightCraft-graded still | the asset itself |
| Section / hero title | FilmCraft `graphics.newText` or an EffectCraft title plate | `title` on a cut, or `overlays[]` |

### 4. Use Metadata For Timing Rules

Recommended metadata keys:

- `animatic_rules`
- `transition_rules`
- `hold_rules`
- `tool_path_map`
- `reusable_motifs`

### 5. 5-Aspect Scene-Plan Checklist

> Every scene must specify all five aspects, BUT the load shifts with the scene's `animation_mode`. Diagrammatic and motion-graphics scenes (VectorCraft builds, EffectCraft and AniCraft plates) care most about **Subject** and **Spatial Framing** — Camera and Subject Motion in the cinematographic sense often map to N/A or to abstract equivalents. Generated-clip and `image_animation` scenes care about all five and behave like cinematic shots. Marking an aspect as N/A is allowed but must be explicit per scene; silent omission is forbidden.
>
> 1. **Subject** — type + key visual attributes; for a diagram or motion-graphics scene, the shape/chart/graph being foregrounded; for illustrated stills, the character or environment in focus.
> 2. **Subject Motion** — for motion graphics and vector animation, the order of enter/build/transform/exit moves and what each conveys; for generated clips, the actions and interactions in temporal order.
> 3. **Scene** — overlays (separately!) + POV + setting + time of day + scene dynamics. For a diagram build, "setting" is the canvas background + grid/axis style; for illustrated stills, the environment + lighting gradient.
> 4. **Spatial Framing** — shot size + position-in-frame + depth (FG/MG/BG) + camera-height-relative; and how those CHANGE. Motion graphics cares about layout grid + element positions; generated clips care about full cinematographic framing.
> 5. **Camera** — playback speed → lens distortion → height → angle → focus/DoF → steadiness → movement. For pure motion graphics and diagram builds, default to N/A unless using a virtual camera move (an EffectCraft or AniCraft camera). For illustrated stills and generated clips, specify fully.
>
> Tie this back to `animation_mode` in scene metadata: a diagram-build scene that lists Camera fully is over-specified; a generated-clip scene that omits Camera is under-specified. See `skills/creative/video-gen-prompting.md` for the primitive vocabulary.

> **Overlays callout.** Overlays (titles, subtitles, HUD, watermarks, framing graphics, lower-thirds, hero and section titles) are NOT part of the scene's foreground/midground/background depth axis. List them separately in scene metadata (`overlays: [...]`) with content and placement. Never describe an overlay as "in the foreground" — that confuses both downstream tools and any video-understanding model that re-analyzes the output.

### 6. Quality Gate

- every scene has a clear timing intent,
- the 5-aspect checklist is satisfied for the scene's `animation_mode` (with explicit N/A where appropriate),
- overlays live under `overlays:`, never inside the framing description,
- the transition system is limited and meaningful,
- the maker (native app, local tool or MCP capability) is explicit per scene,
- the sequence feels like one designed system.

## Common Pitfalls

- Adding a new transition idea in every scene.
- Planning scenes that have no realistic production path.
- Overanimating text-heavy scenes.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
