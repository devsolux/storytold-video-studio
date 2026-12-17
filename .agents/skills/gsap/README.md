# GSAP Skills in storytold-video

> **Scope:** This directory has no `SKILL.md` — it is **not** a loadable skill. This file is a navigation map for the eight loadable `gsap-*` skills that live in sibling directories (`gsap-core`, `gsap-timeline`, …). Read it to find the right `gsap-*` skill; the agent loads those, not this README.

Eight Layer 3 skills teaching the agent correct GSAP (GreenSock Animation Platform) usage. Sourced from [greensock/gsap-skills](https://github.com/greensock/gsap-skills), MIT licensed.

## Why GSAP is in this repo

Nothing in storytold-video runs GSAP to render video. Motion is built in native apps (EffectCraft layer keyframes, AniCraft tweens and motion paths, FilmCraft motion keyframes) and FilmCraft owns the timeline and the export (`skills/native/filmcraft-composition.md`). GSAP stays relevant in two concrete scenarios:

1. **Motion-design vocabulary.** GSAP's plugin family (SplitText, MorphSVG, DrawSVG, MotionPath, CustomEase) and its timeline model (positions, offsets, staggers, eases) are a precise way to think about choreography. Design the motion with these ideas, then translate it into keyframes and ease curves in EffectCraft, AniCraft or FilmCraft. `skills/meta/animation-runtime-selector.md` maps each technique to the native app that builds it.
2. **Character rig data.** `svg_rig_builder` and `action_timeline_compiler` describe rigs and action timelines with GSAP-style timeline semantics (they advertise `gsap-core` / `gsap-timeline` as Layer 3 packs). The data is planning input; the rendered motion comes from AniCraft or EffectCraft.

## When to read which

| You're doing… | Read first |
|---|---|
| Any GSAP animation, starting from zero | [`gsap-core`](../gsap-core/SKILL.md) |
| Multi-step sequence or choreography | [`gsap-timeline`](../gsap-timeline/SKILL.md) |
| Per-word or per-character text animation | [`gsap-plugins`](../gsap-plugins/SKILL.md) (SplitText section) |
| SVG shape morph | [`gsap-plugins`](../gsap-plugins/SKILL.md) (MorphSVG section) |
| Object following a curved path | [`gsap-plugins`](../gsap-plugins/SKILL.md) (MotionPath section) |
| Custom bezier easing | [`gsap-plugins`](../gsap-plugins/SKILL.md) (CustomEase section) |
| GSAP inside a React component (web previews only) | [`gsap-react`](../gsap-react/SKILL.md) |
| Math helpers (clamp, mapRange, interpolate, random) | [`gsap-utils`](../gsap-utils/SKILL.md) |
| Debugging slow animations | [`gsap-performance`](../gsap-performance/SKILL.md) |
| Scroll-driven animation (web preview only, not video render) | [`gsap-scrolltrigger`](../gsap-scrolltrigger/SKILL.md) |
| Vue / Svelte / non-React host | [`gsap-frameworks`](../gsap-frameworks/SKILL.md) |

## How to discover these from Layer 2

These skills don't fire automatically. Trigger points:

- **`skills/meta/animation-runtime-selector.md`** — the dispatcher meta skill. When authoring any animated scene, read this first; it routes you to the right Layer 3 skill based on what kind of motion you need.
- **Pipeline asset-director skills** — `animated-explainer`, `animation`, and `cinematic` pipelines reference these skills where applicable (SplitText ideas for text, MorphSVG ideas for logos, MotionPath ideas for camera moves).
- **`svg_rig_builder`, `action_timeline_compiler`, `pose_library_builder`** — declare `gsap-*` packs in `agent_skills` so the agent reads them before authoring rig and action-timeline data.

## Translating GSAP ideas into native keyframes

- A paused GSAP timeline is a list of keyframes at absolute times: write each tween's start and end as keyframes on the matching EffectCraft/AniCraft property.
- Staggers become per-layer (or per-character layer) offsets; `stagger: 0.05` at 30 fps is 1.5 frames per unit.
- Eases become the app's ease curve; a CustomEase bezier maps to a bezier keyframe ease where the app exposes one. Read the live command list for the exact parameter names.
- Use `gsap.utils` math (clamp, mapRange, interpolate) only to compute values for those keyframes; never as a render loop.

## Attribution

Source: https://github.com/greensock/gsap-skills
License: MIT
Copied: 2026-04-16 (at commit `{{source_commit}}` — see upstream for latest)
