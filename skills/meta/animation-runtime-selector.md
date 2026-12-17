# Animation Runtime Selector

Meta-skill that answers two questions:

1. **Which native maker should produce this motion?** FilmCraft's own titles and motion keyframes,
   EffectCraft, AniCraft, VectorCraft (static artwork to animate), PhotoCraft, LightCraft, or
   generation through an admitted host MCP server / local tool. Everything lands as a file that
   FilmCraft assembles and exports.
2. **Which technique pack should inform the motion design?** GSAP, framer-motion, Lottie, D3 and the
   character packs are animation-principle references, not runtimes.

There is no composition runtime to choose: every project is `render_runtime: "native"` (FilmCraft owns
the editable timeline and the final export). Read this before making any animated asset, at proposal
when you build the native plan, and whenever a scene needs motion that a plain cut cannot give.

> **Authoring mode comes first.** Before choosing a maker, decide *how* the piece is built:
> **templated** (documented native recipes: FilmCraft `graphics.newText` titles, standard
> transitions, caption import) vs **atelier** (bespoke art direction realised as fresh assets).
> Default to atelier for hero work and follow `skills/meta/bespoke-composition.md`, which starts
> from the `taste_profile` in `skills/meta/taste-direction.md`. "Does a house title fit?" is not a
> valid shortcut for a hero piece. See `docs/AGENT_GUIDE.md` -> "Composition Authoring Mode".

## When to use this skill

Apply when:
- **Proposal stage** builds the native plan: which app or capability makes which file, which needs
  are blocked, and what that costs in iteration and approvals
- A stage director (asset, edit, compose) needs an animated asset: titles, kinetic type, charts,
  diagrams, logo stings, character motion, doodles, transitions, camera moves on stills
- An agent is about to keyframe something and is unsure whether FilmCraft alone is enough

## Runtime: native only

`render_runtime` is `"native"`, the only value the schemas accept, and is carried unchanged from
proposal through `edit_decisions`. What the user approves is the native plan (which maker produces
which file); changing a maker in that plan needs a re-logged decision and the user's approval. Never
route silently.

Readiness is checked, not assumed: `native_app_status` / `video_compose` `preflight` report each
app's eligibility (reviewed binary by hash, registration, launch rules, connection, live
`command_list`). An app that is not eligible is a blocker with a fix proposal, never a reason to
switch maker silently.

## Maker matrix

Statuses: **live-verified** = in FilmCraft 0.20.1's live `command_list` (2026-12-16);
**card-documented** = documented in `skills/native/apps/<app>.md`, needs live confirmation at
preflight; **blocked** = no native equivalent (offer the alternative). Source:
`docs/CAPABILITY_MATRIX.md`.

| Motion need | Maker | File handed to FilmCraft | Status |
|---|---|---|---|
| Title card, section title, end card, plain lower-third text | FilmCraft `graphics.newText` + `timeline.place` on V2 | none (native) | live-verified |
| Push-in, drift, pan or scale on a clip or still; picture-in-picture; side by side | FilmCraft motion via `effects.setParam` (position, scale, rotation, anchor; names read with `sequence_inspect`), changes over time with `effects.addKeyframe` | none (native) | live-verified (`effects.addKeyframe` card-documented) |
| Cut, fade, cross-dissolve | FilmCraft `sequence.applyVideoTransition` (`cross_dissolve` exercised); other transitions looked up with `effects.list`, blocked if none matches | none (native) | live-verified |
| Kinetic typography, logo sting, stat reveal, layered motion graphics, light/particle effects, designed transitions | EffectCraft composition: `get_comp`, `set_property`, `add_keyframe`, stills with `render_frame`, movie with `renderQueue.*` | rendered movie | card-documented |
| Keying a green-screen speaker; mattes | EffectCraft Keylight (`set_property`, `renderQueue.*`); mattes from local `bg_remove`; FilmCraft V1 background + V2 keyed speaker | keyed movie | card-documented (placement live-verified) |
| Charts, diagrams, stat/KPI cards, code cards, icons, static illustration | VectorCraft `draw_shape`, `draw_path`, `add_text`, `set_paint`, `export` (no automatic syntax highlighting: colour tokens by hand) | SVG/PNG | card-documented |
| Chart or diagram that builds on screen | VectorCraft artwork per state, animated in AniCraft (tweens) or EffectCraft (keyframes); simple builds as stacked PNGs with FilmCraft opacity/motion | movie or PNGs | card-documented |
| 2D vector animation: shape and classic tweens, motion paths, bones, cameras, character rigs, draw-on / ink-style doodles | AniCraft (`anicraft_commands` to discover, `anicraft_run`; imports VectorCraft SVG with `file.import`; `file.export_video` or `file.export_png_sequence`) | MP4/WebM or PNG sequence | card-documented |
| Raster compositing, cut-outs, layered plates for parallax | PhotoCraft (`doc_place`, masks, `doc_export`, `doc_export_layers`), then motion in EffectCraft or FilmCraft | PNG / layer PNGs | card-documented |
| Developing and grading stills before they move | LightCraft `set_develop` / `apply_preset` / `export` | graded stills | card-documented |
| Real motion footage (generated) | Local `video_selector` (for example `wan_video`, `ltx_video_local`), or an admitted host MCP capability `video_generation` / `image_to_video` | movie | per inventory |
| Character planning (spec, rig, poses, action timeline, QA) | Local `character_spec_generator`, `svg_rig_builder`, `pose_library_builder`, `action_timeline_compiler`, `character_animation_reviewer`; animate the rig in AniCraft (or EffectCraft) | movie | card-documented |

### Blocked: say so at proposal and offer the alternative

| Need | Why blocked | Alternative |
|---|---|---|
| Math / LaTeX animation (equations transforming, plotted functions) | No reviewed native app renders equation animation | User-supplied rendered plates (MOV/MP4 or PNG sequence) placed with `timeline.place`; simple shapes and text tweened in AniCraft or EffectCraft |
| 3D worlds, fly-throughs, rendered 3D scenes | No reviewed native app renders 3D scenes | Supplied rendered plates (EXR/PNG sequence or MOV). Host MCP `3d_generation` makes assets, not scene renders; `3d_scene_rendering` only if a connected, admitted server offers it. EffectCraft 3D model layers with a camera are untested |
| Synthetic terminal / fake typed-command scenes | No native terminal animation | Record a real terminal with `screen_recorder` / `cap_recorder` and place it |
| Word-by-word animated captions (word pop, karaoke boxes) | FilmCraft imports and burns captions with its own styling only | Accept FilmCraft's caption look, or author caption plates in EffectCraft/AniCraft and place them on V2 |
| Automatic beat-synced cutting | No native beat detection | `audio_energy` finds energy sections, the agent proposes cut times, FilmCraft places them |

Never cover a blocked need with a still-image slideshow or a Ken Burns substitute. If the brief's
delivery promise depends on it, stop and let the user choose.

## Technique packs (principles, not runtimes)

Read the pack for the *idea*, then realise it in the chosen maker's own keyframes and ease curves.

| Animation idea | Realise it in | Read first |
|---|---|---|
| Fade / slide / scale with natural easing | FilmCraft motion and opacity keyframes | `.agents/skills/framer-motion` |
| Anticipation, overshoot, follow-through, squash and stretch | AniCraft tweens with ease curves; EffectCraft keyframes | `.agents/skills/framer-motion`, `.agents/skills/lottie-bodymovin` |
| Multi-step choreography with offsets and staggers | EffectCraft layer keyframes; AniCraft timeline | `.agents/skills/gsap-timeline` |
| Per-character / per-word kinetic type | EffectCraft text layers (one layer or range per unit); AniCraft text | `.agents/skills/gsap-plugins` (SplitText ideas) |
| Shape morph between two paths | AniCraft shape tween | `.agents/skills/gsap-plugins` (MorphSVG ideas) |
| Object or camera moving along a curve | AniCraft motion path; EffectCraft position keyframes | `.agents/skills/gsap-plugins` (MotionPath ideas) |
| Line drawing / stroke reveal, self-drawing doodle | AniCraft (draw-on from VectorCraft SVG) | `.agents/skills/gsap-plugins` (DrawSVG ideas), `.agents/skills/svg-character-animation` |
| Custom easing (elastic, stepped, bespoke bezier) | AniCraft ease curves; EffectCraft keyframe easing | `.agents/skills/gsap-plugins` (CustomEase ideas) |
| Data-driven chart grammar | VectorCraft artwork, built in AniCraft/EffectCraft | `.agents/skills/d3-viz`, `skills/creative/data-visualization.md` |
| Particles, weather, procedural texture | EffectCraft effects, or generated plates | `.agents/skills/canvas-procedural-animation` |
| Character rigs, poses, walk cycles | AniCraft bones and tweens | `.agents/skills/character-rigging`, `.agents/skills/pose-library-design`, `.agents/skills/character-animation-qa` |
| Palette, type and motion character for the piece | the art direction | `.agents/skills/visual-style` |

AniCraft can also write Lottie (`file.export_lottie`); for the video deliverable, hand FilmCraft a
movie or PNG sequence.

## The "keep it simple" bias

Before reaching for another app, ask: **do FilmCraft's own titles, transitions and motion keyframes
solve this in a few steps?** Fades, push-ins, picture-in-picture, a clean title: stay in FilmCraft.

Escalate to EffectCraft or AniCraft when the idea needs layered choreography, per-character type,
path animation, morphs, bones or effects. Every extra app adds a session, a handoff file, a format
decision and a verification step: worth it for the beats that carry the piece, not for every cut.

## Handoff discipline (every maker)

- Render at the sequence size and frame rate (from the plan's media profile), long enough for the
  cut plus transition handles.
- Verify the file in the maker (frame count, dimensions, frame rate, a rendered frame) before it
  leaves; AniCraft `"left_out": true` or a `warning` means an incomplete frame.
- Save under `projects/<id>/assets/...`, register it in `src/storytold_video/state/production_state.py` with its SHA-256,
  and reference it by asset id in `edit_decisions`. Exchange files, never native ids
  (`skills/native/cross-app-handoff.md`).
- Then the compose loop: `video_compose` `plan` -> `preflight` -> FilmCraft execution -> `verify`
  (`skills/native/filmcraft-composition.md`).

## Taste direction and distinctness

- The `taste_profile` dials set the maker mix: high `motion_intensity` justifies EffectCraft/AniCraft
  hero beats; low motion with high `information_density` favours stable VectorCraft builds and long
  holds in FilmCraft.
- In atelier mode each scene gets its own primary visual subject; the signature device appears in one
  or two beats only.
- Before the final export, answer the distinctness review: *could this be any other product's video?
  Does it reuse a look I've made before?* A yes sends you back to the art direction.

## Check against the pipeline's stage director

Every pipeline's asset-director has animation-specific guidance. If you're in:
- **animated-explainer** -> `skills/pipelines/explainer/asset-director.md` (kinetic type, diagrams, data builds)
- **animation** -> `skills/pipelines/animation/asset-director.md` (logo and motion-graphics work)
- **cinematic** -> `skills/pipelines/cinematic/asset-director.md` (title cards, name plates, camera moves)

The asset-director tells you *what* to build in the context of the pipeline. This selector tells
you *which maker* builds it and *which principles* shape it.

## Never do

- Invent a second runtime or route around FilmCraft for assembly or export.
- Change a maker in the approved native plan without a re-logged decision and the user's approval.
- Fake a blocked capability with stills, or quietly swap the approved maker for another.
- Guess a command, effect or parameter id: discover it live (`command_list`, `anicraft_commands`, `effects.list`, `sequence_inspect`).
- Hand another app a native document id or ask it to reopen another app's native file.
- Skip reading the matching technique pack when a principle is indicated.
