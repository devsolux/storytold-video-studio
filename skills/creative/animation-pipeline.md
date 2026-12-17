# Animation & Motion Graphics Pipeline

> Sources: School of Motion curriculum, After Effects documentation, Disney's 12 Principles of
> Animation (Frank Thomas & Ollie Johnston), Motion Design School, The Animator's Survival Kit
> (Richard Williams)

## Native Route

Animation is authored in native apps that hand **files** to FilmCraft, which owns the timeline and
the final export (`render_runtime: "native"`). There is no second runtime to choose; the creative
choices are `composition_mode` (templated or atelier, its own proposal decision) and which app
authors each piece of motion:

| Motion | App | Hand-off |
|--------|-----|----------|
| Titles, simple text cards, standard transitions, clip motion (push-ins, pans) | FilmCraft `graphics.newText`, `sequence.applyVideoTransition`, motion `effects.setParam` / `effects.addKeyframe` | Directly on the timeline |
| Motion graphics, kinetic typography, layered compositions, keying | EffectCraft (`get_comp`, `set_property`, `add_keyframe`, `render_frame`, `renderQueue.*`) | Rendered movie → FilmCraft `timeline.place` |
| 2D vector animation: tweens with ease curves, motion paths, bones, cameras, frame-by-frame | AniCraft (`anicraft_run`, `anicraft_render`, `file.export_video` / `file.export_png_sequence`) | Movie → FilmCraft |
| Static vector artwork, diagrams, charts | VectorCraft (`draw_path`, `draw_shape`, `add_text`, `set_paint`, `export`) | SVG → AniCraft, PNG → FilmCraft |
| Generated motion | `video_selector` (local) or host MCP `video_generation` / `image_to_video` | Clip → FilmCraft |

Templated work stays inside FilmCraft recipes; atelier work authors fresh plates in EffectCraft,
AniCraft or VectorCraft (route through `skills/meta/taste-direction.md` and
`skills/meta/bespoke-composition.md`). EffectCraft, AniCraft and VectorCraft ids are
card-documented and need live confirmation in the `command_list` at preflight; read
`skills/native/apps/<app>.md` and `skills/native/cross-app-handoff.md` ("Vector artwork → animation
→ movie") before authoring. Math/LaTeX animation and 3D world renders are blocked natively (see
`skills/creative/data-visualization.md` and `skills/creative/cinematic.md`).

## Quick Reference Card

```
FRAME RATE:       30fps for web video | 24fps for cinematic feel | 60fps for UI/smooth motion
EASE DEFAULT:     easeInOutCubic (0.65, 0, 0.35, 1) — never use linear
TRANSITION:       0.5-1.0s between scenes
ANTICIPATION:     2-3 frames before main action
OVERSHOOT:        10-15% past target, settle back in 3-5 frames
HOLD FRAMES:      6-12 frames (0.2-0.4s) on key poses
COLOR:            Max 5 colors from playbook palette
PLATES:           author at the sequence fps and size; final export by FilmCraft
```

## Frame Rate Selection

| Style | FPS | When to Use |
|-------|-----|-------------|
| **Cinematic animation** | 24 | Film-like feel, character animation, organic motion |
| **Web/explainer standard** | 30 | Default for YouTube/web video. storytold-video default. |
| **Smooth UI animation** | 60 | Software demos, UI transitions, scrolling |
| **Stylized/limited** | 12-15 on 2s/3s | Deliberately choppy, artistic choice |

**Default:** 30fps. Create the AniCraft or EffectCraft document at the FilmCraft sequence rate — a
plate at another rate is conformed to the sequence frame grid and can judder. Animating "on twos"
inside a 30 fps document gives the limited look without a rate mismatch.

## Timing Principles (Applied to Motion Graphics)

### The 4 Most Important Principles

| Principle | Application | Timing |
|-----------|------------|--------|
| **Ease In/Out** | Every movement starts slow, ends slow | Use cubic or quart easing, never linear |
| **Anticipation** | Brief movement opposite to the main action | 2-3 frames (66-100ms at 30fps) |
| **Overshoot** | Object passes target, bounces back | 10-15% past target, settle in 3-5 frames |
| **Staging** | Only one thing moves at a time | Stagger animations by 3-6 frames |

### Easing Curves

| Curve | Cubic Bezier | Use For |
|-------|-------------|---------|
| **easeOutCubic** | `(0.33, 1, 0.68, 1)` | Objects entering the scene |
| **easeInCubic** | `(0.32, 0, 0.67, 0)` | Objects leaving the scene |
| **easeInOutCubic** | `(0.65, 0, 0.35, 1)` | Position changes within scene |
| **easeOutBack** | `(0.34, 1.56, 0.64, 1)` | Bouncy pop-in (playful) |
| **easeOutElastic** | spring simulation | Attention-grabbing reveals |
| **linear** | `(0, 0, 1, 1)` | **NEVER for motion** — only for opacity or color |

Set these as AniCraft ease curves on tweens or EffectCraft keyframe interpolation.

### Hold Frames

After a movement completes, **hold the pose** before the next animation:

| Context | Hold Duration |
|---------|--------------|
| Key information on screen | 1.0-2.0s (narration dependent) |
| Between animation beats | 0.3-0.5s (8-15 frames at 30fps) |
| After a reveal | 1.5-3.0s (let it register) |
| Quick transition | 0.1-0.2s (3-6 frames) |

## Scene Transitions

| Transition | Duration | When to Use |
|-----------|----------|-------------|
| **Hard cut** | Instant | Same topic, different angle/zoom |
| **Crossfade** | 0.5-1.0s | Topic change, gentle shift |
| **Wipe/slide** | 0.5-0.8s | Sequential steps, progression |
| **Zoom in** | 0.8-1.2s | Diving deeper into detail |
| **Zoom out** | 0.8-1.2s | Revealing bigger picture |
| **Match cut** | Instant | Same shape/position, different content |
| **Morph/transform** | 1.0-2.0s | Concept evolution, before/after |

Hard cuts and cross dissolves are FilmCraft transitions (`cross_dissolve` live-verified). Any other
name is looked up live with `effects.list` and blocks the plan if missing — so build wipes, zooms
and morphs inside the EffectCraft/AniCraft plate when they define the look.

### Transition Rules

1. **Consistent transitions** — pick 2-3 types and stick with them throughout the video
2. **Transition = meaning** — a wipe means "next step," a zoom means "deeper detail"
3. **Don't over-transition** — a hard cut is the most invisible and most professional transition
4. **Audio leads visual** — start transition sound 10-20ms before the visual change

## Composition for Motion Graphics

### Layout

- **Rule of thirds** — place focal elements on intersection points
- **Visual hierarchy** — largest/brightest element = most important
- **White space** — minimum 10% margin on all sides (within title-safe)
- **Direction of motion** — left-to-right = forward/progress, right-to-left = reverse/back

### Color

- **Max 5 colors** from the style playbook palette
- **1 accent color** for emphasis — used sparingly
- **Background** should be the least saturated color
- **Contrast** between foreground elements and background: minimum 3:1

### Stagger and Choreography

When multiple elements enter:
- Stagger entry by **3-6 frames** (100-200ms) between elements
- Enter from the same direction for grouped elements
- Offset each element's tween or keyframe start by 0.1-0.2 of its duration

## Hand-Drawn Ink Doodle Style (`ink-sketch`)

A minimalist **black-ink-on-white** world where a deadpan mascot *physically performs* an abstract
idea, often by operating an absurd low-tech contraption. It is a style id (no YAML playbook), not a
pipeline: illustration and contraption pieces run on the `animation` pipeline, a performing
character on `character-animation`. Technique credit: inspired by Ian's `小黑/Xiaohei` MIT skill.

**Native route:** draw the lines, mascot and props in VectorCraft (`draw_path` with round caps and
joins; vary stroke width for a brush feel) → `export` SVG → AniCraft `file.import` (tweens, motion
paths, bones, camera pan/push across one continuous page) → `file.export_video` → FilmCraft
`timeline.place`. Card-documented; this route has not been exercised end to end.

### The method (concept → moving scene)

1. **Abstract concept → one physical ACTION** — stuck, leaking, compounding, sorting, fermenting, pushing, sinking, unraveling.
2. **System → one low-tech OBJECT** — press, funnel, well, jar, conveyor, ladder, bridge, cabinet, boulder, gate, scale.
3. **Mascot PERFORMS the action on the object** — cranks, pushes, pumps, stamps, fishes out. *If you can delete the mascot and the metaphor survives, it's decoration — redo it.*

Stage the result as beats on one continuous white page with a camera that pans or pushes between them.

### Archetypes (pick one, invent fresh specifics)

| Archetype | Mascot action | Motion recipe |
|---|---|---|
| **Contraption** | Operates a machine (crank/lever/pump) | Feed in → crank → machine works (steam/gauge) → output pops |
| **Before/after load-shift** | Crushed by chaos → relaxed after one key act | Left chaos → orange sweep → right structure assembles |
| **Journey / pitfalls** | Walks a path; falls in pits or hits nodes | Path draws on → walk → pit swallows / node pops → blue return loop |
| **One → many fan** | Splits/cuts one source | Source splits → arrows draw to N branches → each branch acts |
| **Push / momentum** | Shoves a boulder up, it rolls away | Slow strained climb (ease-in) → crest → fast roll (ease-in, accelerating) |
| **Well / extract** | Lowers a bucket into noise, scoops the gem | Bucket descends → scoop → pull up the one good bit |

### Colour grammar (strict)

- **Black** = structure and mascot · **orange** = flow and arrows ONLY · **red** = the problem or warning · **blue** = the good end state.
- Pure white paper, at least 35% negative space, subject at about 40-60% of the frame.
- Deadpan mascot (white-dot eyes), never cute.

### Motion craft

- Overshoot ease for pops, settle for arrivals, bounce for landings.
- **Line boil:** two or three slightly different drawings of each line swapped every 2-3 frames
  keep the page alive without moving the subject.
- **Self-drawing reveal:** no stroke-reveal command is documented. Look for one live
  (`anicraft_commands` with `filter` words such as `mask` or `tween`; EffectCraft effects). If none
  exists, approximate it with a mask tween or frame-by-frame stroke segments, or say at proposal
  that the reveal will be a pop/wipe instead.
- **Characters:** never hand-tune walk or dance cycles from sine curves. Plan with
  `character_spec_generator`, `svg_rig_builder`, `pose_library_builder` and
  `action_timeline_compiler`, animate the rig with AniCraft bones, and review with
  `character_animation_reviewer`. Vary the actions per beat — never loop one action (looping makes
  videos feel repetitive).
- **Speech balloons:** VectorCraft balloon shape plus text, tweened in with the character's line.
- **Handwriting font:** use the full font file, not a web subset (subsets miss characters and fall
  back silently to a serif); convert text to outlines in VectorCraft before handing SVG to AniCraft.

## Export Settings

| Target | Settings |
|--------|----------|
| Final deliverable | FilmCraft `file.exportMedia` through `video_compose` (H.264; quality via `export_overrides` `crf`, 18-20 for web) |
| Plate from AniCraft | `file.export_video` (.mp4/.webm) at the sequence size and fps, or a PNG sequence for EffectCraft (`sequence: true`) |
| Plate from EffectCraft | `renderQueue.*` movie at the sequence size and fps (read the available output formats live) |
| Transparent overlay | A plate format that keeps alpha (check with an independent reader before placing on V2) |
| GIF preview | AniCraft `file.export_gif`, 480px wide, 15fps |

Verify every plate before placement: frame count, dimensions, frame rate and a few rendered frames.

## Applying to storytold-video

When building animation/motion graphics content:

1. **Author at 30fps** (the default) at the sequence size — no rate conversions later
2. **Never use linear easing** — default to `easeInOutCubic` for all motion
3. **Stagger multi-element entrances** by 100-200ms — don't reveal everything at once
4. **Hold key frames** for 1.0-2.0s after reveals (synced to narration)
5. **Use 2-3 transition types** consistently — hard cut + cross dissolve covers most needs
6. **Audio leads visual** — SFX starts 10-20ms before transition (see sound-design.md)
7. **Max 5 palette colors** — enforce from the style playbook
8. **Anticipation + overshoot** on important movements for polish
9. **Plates are files** — EffectCraft/AniCraft render movies that FilmCraft places; the final export runs through `video_compose` `plan` / `preflight` / `verify`
10. **Blocked is said out loud** — math typesetting, 3D worlds and missing commands are stated at proposal with the alternative; never a slideshow in place of promised motion
