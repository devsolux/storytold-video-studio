# Bespoke Composition (Atelier Mode)

Meta-skill for **hand-authoring the look of a piece from scratch** instead of assembling documented
native recipes. This is the "hand-stitched every time" path: for hero pieces, every visual is made
fresh for this subject so no two videos share a visual language.

In storytold-video atelier work is realised as **fresh asset files** made in native apps or by
admitted MCP generation, then **assembled and exported by FilmCraft**:

| Maker | What it makes for atelier work | Hands FilmCraft |
|-------|--------------------------------|-----------------|
| EffectCraft | Motion-graphics and VFX compositions, keyframed layers, kinetic type, keyed plates | a rendered movie (`renderQueue.*`) or stills (`render_frame`) |
| VectorCraft | Vector graphics, diagrams, charts, cards, icons, illustration | SVG/PNG (`export`) |
| AniCraft | 2D vector animation: tweens, motion paths, bones, cameras, draw-on doodles | MP4/WebM (`file.export_video`) or a PNG sequence |
| PhotoCraft | Raster compositing, masks, cut-outs, layered plates | PNG / layer PNGs (`doc_export`, `doc_export_layers`) |
| LightCraft | Photo development and colour of stills | graded stills (`export`) |
| Admitted host MCP servers | Generated footage, images, music, voices (capabilities such as `video_generation`, `image_generation`) | files downloaded into `projects/<id>/assets/` |

Read this whenever atelier mode is chosen (see "When to use"). It does not hand you components; it
routes you to the *principles, app mechanics and handoffs* you need so that what you build is
correct, and distinct. `skills/meta/animation-runtime-selector.md` picks the app for each need.

> The single rule that governs everything below: **reuse app knowledge, never creative
> components.** How FilmCraft snaps a clip to the frame grid or how AniCraft numbers frames is app
> knowledge: reuse it freely. How a previous video looked is a creative decision: never reuse it.

## When to use this skill (authoring mode is a proposal decision)

Three axes are locked at proposal:

- `renderer_family`: creative grammar, carried into the edit.
- `render_runtime`: always `"native"` for new work (FilmCraft owns the timeline and export). There
  is no runtime to pick; atelier decides where the frames come from, not which engine renders.
- **`composition_mode`**: **templated** (documented native recipes: FilmCraft `graphics.newText`
  titles, standard transitions, caption import, house sequence settings) **vs. atelier** (bespoke
  art direction realised as fresh assets).

Pick **atelier** by default for marketing, launches, explainers that must impress, brand pieces,
anything single-deliverable where quality is the point. Pick **templated** for batch output,
localisation variants, quick drafts and low-stakes internal clips, where reliable sameness is fine
and bespoke cost is unjustified. Present the choice at proposal and log it in `decision_log`
(`category: "composition_mode"`, both options in `options_considered`).

In atelier mode, house title styles, stock graphic packs, preset motion templates and any asset
reused from an earlier project are **off-limits as the look of a scene**. FilmCraft's own titles and
transitions may still carry utility jobs (a legal card, a plain cut) when the art direction says so.

Every atelier scene ends up as a file that FilmCraft places: there is no separate composition
entry in `edit_decisions`. A scene is a cut whose `source` is the asset made for it, with
`cuts[].transform` for scale, position, crop or a still's motion, and `cuts[].title` for a FilmCraft
title card where the art direction calls for one.

## The construction route

Author in this order. Each step routes you to existing knowledge; do not skip the first one.

### 1. Commit to an art direction *for this subject* (the divergence engine)

Read **`skills/meta/taste-direction.md`** first and write the `taste_profile`: the design read,
`visual_variance`, `motion_intensity`, `information_density`, reference strategy and anti-patterns.
Then use the **`visual-style`** Layer 3 skill (CREATE mode) to lock palette, type personality, motion
character, layout system and **one signature device** unique to this piece. Write it down as
`projects/<id>/art-direction.md` and reference it from `proposal_packet.production_plan.art_direction`.
Working notes like this are convenience copies: if they disagree with a canonical artifact (script,
scene plan, edit decisions), the canonical artifact wins.
Difference between videos is guaranteed here: not by withholding recipes, but by forcing a fresh
direction each time.

Ask: *what visual metaphor belongs to this subject that I have not used before?* If the answer
resembles a past piece, you haven't found the direction yet.

### 1.5 Plan each scene as its own composition (no hero-component spine)

The most insidious form of templating sneaks back in at the *scene* level: pick one striking visual
(a candle, a browser frame, a score ring), then reuse it every scene with different text
underneath. The piece feels custom because the hero is custom, but every scene is mechanically the
same composition. That's branded slides, not a film. **Don't do that.**

The signature device appears in **one or at most two beats** (typically the climax), not as the
scaffolding of every scene. It earns its weight by being scarce.

For each scene, answer concretely *before* making any asset:

- **What is this scene's primary visual subject?** It must differ from the previous scene's: a
  character, a diagram, a piece of evidence, a landscape, a typographic moment, the signature
  device, a void.
- **Why does this beat exist?** If two scenes collapse into one without losing meaning, merge them.
- **How does it differ visually from its neighbours?** Composition (thirds, centred, split), scale
  (intimate vs wide), motion register (still vs busy), palette emphasis, type treatment.
- **If you removed the signature device from this scene, would it still work?** If yes, the device
  is filler there. Cut it.
- **Which app makes it, and what file comes out?** (route with `skills/meta/animation-runtime-selector.md`)

The per-scene plan is a first-class artifact: write it in `art-direction.md` or a sibling
`scenes.md` before making assets. The reviewer enforces it as a `scene_distinctness` check
(`skills/meta/reviewer.md` -> Composition Authoring Mode Review): two scenes sharing their primary
visual subject is CRITICAL.

### 2. Decide the motion language: principles, not presets

Reach for **principle** skills, never finished animations:

- **`framer-motion`** and **`lottie-bodymovin`**: Disney's 12 principles (anticipation, staging,
  follow-through, slow-in/out, arcs, timing, exaggeration, appeal).
- **`gsap-core`, `gsap-timeline`, `gsap-plugins`**: vocabulary for easing, staggers, per-character
  reveals, path morphs, stroke draw-on and motion paths. These are technique packs: translate the
  idea into keyframes and ease curves in EffectCraft, AniCraft or FilmCraft; nothing runs GSAP.
- **`d3-viz`** for chart grammar, **`canvas-procedural-animation`** for particle and weather ideas,
  **`character-rigging`** / **`svg-character-animation`** / **`pose-library-design`** for characters.

Doctrine that survives any app: compose 2-4 distinct motion ideas per beat, use at least three
different easings across the piece, keep the boldest effects (bloom, shatter, liquid, portal-style
transitions) for 1-3 hero beats, and keep every animation bounded: it resolves inside its scene.

### 3. Choose the maker per scene, then the handoff

Use the selector to pick EffectCraft, VectorCraft, AniCraft, PhotoCraft, LightCraft, FilmCraft's own
motion keyframes, or admitted MCP generation for each scene. Escalate only when the idea demands it:
every extra app is another handoff, file and verification. Some needs have no native route
(equation/math animation, 3D scene rendering, synthetic terminal animation, word-by-word animated
captions): say so at proposal and offer the alternatives from `docs/CAPABILITY_MATRIX.md`. Never fake
them with a slideshow.

### 4. Get the app mechanics right (the gotcha codex)

The only place you "reuse": facts about how the apps work, not looks. Read the app card's
"Discover before execution" and "Durable verification" sections (`skills/native/apps/<app>.md`)
and discover ids live (`command_list`, `anicraft_commands`, `effects.list`); never guess an id.

- **Durable files, not native ids.** Apps exchange exported files; none reopens another's native
  document (`skills/native/cross-app-handoff.md`). Register every asset in `src/storytold_video/state/production_state.py`
  with its SHA-256 before it is placed.
- **Match the sequence.** Render motion assets at the sequence size and frame rate from the plan's
  media profile. A 25 fps plate on a 30 fps timeline judders; a smaller plate scaled up goes soft.
- **Frame budget.** Timing is exact integer frames (FilmCraft: 254,016,000,000 ticks per second;
  clips snap to the frame grid). Make each scene asset as long as its cut plus transition handles,
  never shorter: `plan` blocks a source range longer than the file. Each scene animates against
  its own duration, not the length of the whole piece.
- **Frame numbering.** AniCraft params are 0-based while its CLI `--frame` flags are 1-based;
  EffectCraft and FilmCraft count against their own composition/sequence rates. Convert explicitly.
- **Alpha.** Decide per asset whether it needs transparency (lower thirds, caption plates, keyed
  speakers). The app cards do not document an alpha-carrying movie format that FilmCraft imports:
  confirm the live export options and test one placed asset with `render_frame` over its background
  before planning on transparency. Otherwise bake the background into a full-frame plate, or use
  transparent PNG stills animated with FilmCraft motion.
- **Partial renders.** An AniCraft result with `"left_out": true` or a `warning` drew a frame only in
  part; it is not a deliverable. EffectCraft `batch` rolls back on failure, `command_batch` does not.
- **Text is real text.** Titles and labels are typed (`graphics.newText`, VectorCraft `add_text`,
  EffectCraft text layers), never baked into a generated image. Check that the chosen font actually
  rendered: a missing font falls back silently, so look at a rendered frame.
- **Source resolution.** Probe stock and generated footage before planning (`skills/core/ffmpeg.md`):
  scale to cover and crop, never fit-and-pad a low-resolution clip into a black box.
- **Legibility over footage.** Don't just lower the footage opacity. Dim and desaturate the plate a
  little, put a local scrim (a soft gradient sized to the text block, made in VectorCraft or
  EffectCraft) behind the type, and give the type a soft shadow halo. The footage stays alive and the
  text reads on any frame.
- **Captions vs on-screen text: one role per line.** Decide once per piece whether captions add
  meaning the narration can't carry (a number, a name, a translation) or are accessibility
  subtitles. Never show a caption that repeats the on-screen line being read at the same moment.

### 5. Timing habits (engine-independent)

- Scenes of 4-6 seconds read well for data-led pieces; 8-10 scenes make a 45-50 second video.
- A chart or diagram build needs at least 4 seconds to land; a hero title needs about 4.
- Transitions overlap neighbouring scenes: account for the overlap so no content is cut off.
- Narration longer than the planned picture is a plan error: shorten the script or extend the last
  scene before composing. Music must cover the whole piece or end on a planned fade
  (`audio_energy` finds a strong offset; `audio_probe` gives real durations).
- One background family per piece, 4-5 accent colours used consistently across every chart and
  overlay, numbers formatted for humans ("8.1 billion", not a raw 10-digit value).
- Sparse section markers ("THE CRISIS", "THE DATA") group scenes narratively; a floating stat over
  a chart can carry the beat. Both are overlays with a job, never decoration.
- Look before you export: `render_frame` at least one frame per chapter, especially scenes where
  footage should dominate. Soft or boxed footage, off-screen lower thirds and fallback fonts are a
  two-second check on a frame and a full re-export later.
- Text contrast is checked on frames against the real background (4.5:1 for body text,
  `skills/core/color-grading.md`), including over moving footage.

### 6. Hand off to FilmCraft (the compose loop)

Atelier assets enter the edit like any other media: `cuts[].source` and `overlays[].asset_id`
reference their asset ids; `render_runtime` stays `"native"` and `composition_mode` stays
`"atelier"`. Then run the loop by name (`skills/native/filmcraft-composition.md`): `video_compose`
`plan` -> `preflight` -> the host executes the steps through FilmCraft (preview with `render_frame`,
`file.saveAs`, `media.findMissing` empty, `file.exportMedia` with `wait: true`, reopen and inspect)
-> `verify`. Only `verified` is a finished export; offline media is a failed export.

## Guardrails so this doesn't backfire

- **Distinctness review (replaces conformance review).** Before the final export, ask: *could this
  be any other product's video? Does it reuse a look I've made before?* If yes, the art direction
  failed: return to step 1. Record the answers in the review.
- **No silent fallback to templated.** "Keep it simple" applies to *mechanics* (two keyframes are
  fine), never to *design* (simple is not a stock title over a stock clip). If you catch yourself
  reaching for a house title style as the look of a hero scene, stop.
- **Cost honesty.** Atelier costs more iteration, app sessions and agent time than templated, and
  paid MCP generation multiplies with every revision. Say so at proposal so the user opts in
  knowingly. Quality varies more without a recipe baseline: mitigate with principle skills and the
  distinctness review, not by reintroducing reuse.
- **Checkpoint cadence.** Follow `skills/meta/checkpoint-protocol.md`: script and scene plan approved
  BEFORE making assets, then the **assets gate**, then the compose stage. Do not batch-generate ahead
  of sign-off, and **do not export a draft movie to earn the assets review**.
- **Populate the filmstrip with per-scene stills at the assets gate.** A motion asset that is still a
  project in its app is not thumbnailable. Render one still per scene at a representative frame
  from the app itself (EffectCraft `render_frame`, AniCraft `anicraft_render`, VectorCraft or
  PhotoCraft `render_preview` / an exported PNG) into `projects/<id>/snapshots/<scene_id>.png`,
  refresh `metadata.partial_progress`, then STOP at the gate. Assembly and export are the compose
  stage, after approval.

**Do not reproduce any earlier piece's visual language**: the next piece must look nothing like the
last one. Study earlier work only for *process* (decisions, ordering, gates, verification).

See also: `skills/meta/animation-runtime-selector.md` (which app makes which motion),
`skills/meta/taste-direction.md` (the taste profile this skill starts from), `docs/AGENT_GUIDE.md` ->
"Composition Authoring Mode", `skills/native/filmcraft-composition.md` (assembly and export).
