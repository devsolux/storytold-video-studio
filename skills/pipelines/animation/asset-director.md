# Asset Director - Animation Pipeline

## When To Use

This stage prepares the actual animated ingredients as finished files: narration, diagrams, motion-graphics plates, vector animation, stills, code visuals, music, and reusable type or layout systems. Each file is made by the maker the approved native plan names — a native app, a local tool, or an admitted host MCP capability — written under `projects/<id>/assets/`, and registered with its SHA-256 in `src/storytold_video/state/production_state.py`. FilmCraft assembles them at compose; nothing here is assembled into the final video.

## Motion Technique → Native Maker

Read `skills/meta/animation-runtime-selector.md` for technique routing and the native app cards (`skills/native/apps/effectcraft.md`, `anicraft.md`, `vectorcraft.md`) before authoring motion. The Layer 3 packs `gsap-*`, `framer-motion` and `lottie-bodymovin` still teach the animation principles (easing, staging, stagger, overlap); here they are technique references, not a runtime — the motion is keyed in EffectCraft or AniCraft and rendered to files.

| Motion type | Native maker | Technique reference |
|---|---|---|
| Logo or shape morph between two forms | AniCraft shape tween between two VectorCraft SVGs | `.agents/skills/gsap-plugins/SKILL.md` (morph principles) |
| Line drawing / stroke reveal, ink-style self-drawing doodle | AniCraft (frame-by-frame or shape-tween reveal of VectorCraft line art; read the commands live with `anicraft_commands`) | `.agents/skills/gsap-plugins/SKILL.md` (draw-on principles) |
| Object following a curved path | AniCraft motion path, or EffectCraft position keyframes | `.agents/skills/gsap-plugins/SKILL.md` (motion paths) |
| Per-character / per-word title reveals | EffectCraft text layers + keyframes (read the layer/property schema live); a plain title is a FilmCraft `graphics.newText` at edit | `.agents/skills/gsap-plugins/SKILL.md` (split-text staging) |
| Custom bezier or elastic easing | AniCraft ease curves, EffectCraft keyframe interpolation | `.agents/skills/framer-motion/SKILL.md` |
| Layout-to-layout element flight | EffectCraft position/scale keyframes | `.agents/skills/gsap-plugins/SKILL.md` (FLIP) |
| Multi-step sequence across many elements | one EffectCraft composition or AniCraft scene timeline | `.agents/skills/gsap-timeline/SKILL.md` |
| Particle overlay / background motion | EffectCraft plate rendered with alpha, placed on V2 | `.agents/skills/canvas-procedural-animation/SKILL.md` |
| Charts, KPIs, diagrams, code cards | VectorCraft art; build animation in EffectCraft or AniCraft | `skills/creative/data-visualization.md` |
| Ghibli / anime-style still-driven scene | stills from `image_selector` or host MCP `image_generation`, LightCraft colour; camera moves applied by FilmCraft at compose | `.agents/skills/flux-best-practices/SKILL.md` when the offered model is FLUX |
| Mathematical animation (equations, plotted functions) | **Blocked** — no native equivalent. Supplied rendered plates, or simple shapes and text tweened in AniCraft/EffectCraft (no LaTeX) | — |
| 3D environment or fly-through | **Blocked** — supplied rendered plates (EXR/PNG sequence or MOV). Host MCP `3d_generation` makes models, not scene renders | — |

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/asset_manifest.schema.json` | Artifact validation |
| Prior artifacts | `scene_plan`, `script`, `proposal_packet` | Native plan, maker per scene, beat map |
| Manifest | the stage's `native_apps` / `host_mcp_capabilities` in `src/storytold_video/resources/pipelines/animation.yaml` | Which apps and capabilities this stage may use |
| Native apps | EffectCraft, AniCraft, VectorCraft, PhotoCraft, LightCraft (cards in `skills/native/apps/`) | Motion plates, vector animation, vector art, stills |
| Local tools | `tts_selector`, `image_selector`, `video_selector`, `music_library`, `pixabay_music`, `freesound_music`, `comfyui_music`, `audio_energy`, `frame_sampler` | Narration, stills, clips, music, checks |
| Host MCP | admitted servers for `tts`, `image_generation`, `video_generation`, `image_to_video`, `music_generation` (per the capability inventory) | Remote generation, when approved |
| Playbook | Active style playbook | Visual consistency |

## Process

### 1. Start With Deterministic Assets

Prefer the lowest-variance useful path:

- VectorCraft diagrams before generic image generation for structured diagrams,
- VectorCraft code cards for code scenes (monospace `add_text`, tokens coloured by hand with `set_paint` — there is no automatic syntax highlighting),
- EffectCraft or AniCraft for designed motion,
- provided artwork before new generation.

Math animation and 3D worlds are blocked natively. If the proposal approved supplied plates, check them like any other footage (frame rate, duration, alpha, a visual frame) and register them; if they are missing, report the blocker — never substitute stills.

### 1b. Sample Preview (Prevents Wasted Spend)

Before batch-producing assets, produce one sample of each expensive or uncertain type and show the user:

1. **TTS sample** (if narration-led): Generate `script.voice_performance.sample_section_id` when present; otherwise choose the section with the strongest emotional or pacing change. Confirm voice, pace, pauses, emphasis, and tone before batching.
2. **Visual sample**: Generate one representative scene visual (a diagram, a still, an EffectCraft plate or a short AniCraft shot). Confirm style and quality before batching the rest.

If rejected, adjust parameters and retry (max 3 iterations). Do not batch until approved.

### 1c. Multi-Image Stills for Illustrated Stills in Motion (`image_animation`)

Each scene needs **2-3 related stills** that FilmCraft dissolves between while the camera drifts. This is what makes stills read as movement.

1. **Define a VISUAL SYSTEM** — a reusable set of anchors used across all images in the project. This ensures visual coherence without flattening every shot into the same prompt. Store it as reusable metadata.
   ```
   Example: "Hand-painted nature fantasy, warm moss-and-amber palette,
   soft diffused light, painterly foliage textures, gentle wonder."
   ```
   Then adapt it per scene:
   - Scene 1: wide establishing forest valley, mist, sunrise
   - Scene 2: close character beat, lantern glow, drifting spores
   - Scene 3: abstract magical energy reveal, brighter accent contrast

2. **Use seed management** — for each scene, use nearby seed values (e.g., seed 100 and 101) for the A/B variants. Same prompt + different seed = same composition with subtle differences = natural dissolve motion.

3. **Generate one test image first** — render a single scene at the sequence size (e.g. 1920×1080) to verify the visual system before batch generating.

4. **Batch generation** — generate all scene images. Skip any that already exist on disk with the registered hash (idempotent).

5. **Colour pass** — when stills from different runs drift, unify them in LightCraft (`set_develop` / `apply_preset` / `export`) before they are registered.

6. **Atmosphere plates** — particles, mist and light rays are EffectCraft compositions rendered to movie files with alpha where they sit over a still. Verify the alpha survives on a test frame.

7. **Record the camera intent** per still in metadata (`zoom-in`, `pan-left`, `ken-burns`, `drift-up`, `static` …); the edit director writes it as the cut's `transform.animation` and FilmCraft applies it as motion keyframes.

**Cost estimation:** 2-3 images per scene × the per-image cost from the routed tool's `estimate_cost` or the MCP server's reported cost.

### 1d. Making Native Motion Files

For EffectCraft and AniCraft work (and VectorCraft art feeding them):

- **Inspect before editing** (`get_project` / `get_comp` in EffectCraft, `anicraft_document` in AniCraft, `doc_inspect` in VectorCraft), and read command ids live — never guess.
- **Stay inside each app's roots**: stage inputs into its read root, export into its write root, then copy the export into `projects/<id>/assets/` (e.g. `assets/motion/`, `assets/animation/`, `assets/diagrams/`). Keep the native source document (`.anicraft`, the EffectCraft project, the VectorCraft document) next to it for revisions; FilmCraft only ever receives the exported media.
- **Look before exporting**: EffectCraft `render_frame` (with `times` for a contact sheet), AniCraft `anicraft_render` at the frames that matter.
- **Export to a movie file** at the sequence size and frame rate: EffectCraft `renderQueue.*`; AniCraft `file.export_video` — it runs an ffmpeg child process inside the app and needs the user's explicit approval. Without that approval, export a PNG sequence (`file.export_png_sequence` into a new folder), import it into EffectCraft (`file.import` with `sequence: true`) and render it to a movie with `renderQueue.*`.
- **Verify the file**: frame count, dimensions, frame rate, duration and alpha, plus a few rendered frames (`frame_sampler`). A result with `"left_out": true` or a `warning` drew a frame only in part — not a deliverable.
- Statuses: these routes are card-documented and need live confirmation; AniCraft is early alpha upstream. If an app is not eligible or a command is missing from its live list, stop and report the blocker — do not swap makers without approval.

### 1e. Remote and Local Generation

`image_selector`, `video_selector` and `tts_selector` rank local tools only. When nothing local fits they return `{"route": "host_mcp", "capability": ...}` with `success: false` — then pick an admitted server for that capability from the capability inventory (`skills/meta/hosted-route-selection.md`). For generated clips the model is the one the user picked from the three verified choices, checked with `selection_blockers` before each sample, batch or retry. Before any paid or consequential call, announce the tool or server, model, reason, and whether it is a sample or a batch. Paid MCP use needs a `paid_mcp` approval, sending user assets to a remote server needs `external_asset_transfer`, local weights that are not cached need `model_download`. Read the Layer 3 prompting pack for the model actually offered.

### 2. Build Reusable Systems

Create once:

- typography treatments (an EffectCraft composition template or AniCraft library symbols),
- lower-third or label styles,
- repeated motif assets,
- background containers (VectorCraft layouts, graded background stills).

### 3. Narration Is Optional, But The Plan Must Be Explicit

If the project is narration-led, produce or source narration. Read
`skills/meta/voice-performance-director.md`, then apply `script.voice_performance`
and each section's `delivery_cues` when building TTS requests. Use
`provider_text` when present, map cues to the voice controls the chosen tool or server offers, and record the
applied settings on each narration asset. If it is text-led or music-led, say so
clearly in metadata.

### 4. Music

Follow the music plan approved at proposal (`production_plan.music_source`): a `music_library/` track, a stock track (`pixabay_music`, `freesound_music`), local `comfyui_music`, an admitted host MCP `music_generation` server, a user-supplied track, or none. Then find the strongest section:

```python
from storytold_video.tools.analysis.audio_energy import AudioEnergy
result = AudioEnergy().execute({
    "input_path": "projects/<id>/assets/music/track.mp3",
    "video_duration_seconds": 30,  # your video duration
})
data = result.data
print(data["recommended_offset_seconds"], data["offset_reason"], data["needs_loop"])
```

Ambient tracks often have quiet intros (10-30 s) before the main melody. Put the recommended offset in the edit as `audio.music.source_in_seconds` (FilmCraft starts the bed there). When `needs_loop` is true, extend the bed in SoundCraft (`clip.loop`, `bounce_mix`) and register the bounced file: the planner refuses `loop` and never pads. Record the offset reasoning in metadata.

### 5. Use Metadata For Feasibility Truth

Recommended metadata keys:

- `tool_path_map` (maker per asset: app, local tool or MCP capability)
- `reusable_assets`
- `narration_assets`
- `voice_performance`: sample approval path, voice settings, and whether delivery cues were applied
- `scene_asset_index`
- `native_source_documents`
- `blocked_assets`

### 6. Quality Gate

- the asset path is explicit per scene,
- reusable assets are actually reused,
- missing or blocked capabilities are surfaced honestly,
- every referenced file exists and is registered with its SHA-256,
- motion was promised → motion files exist (no stills quietly standing in for motion),
- narration-led assets apply the approved voice-performance settings.

### Mid-Production Fact Verification

If you encounter uncertainty during asset generation:
- Use `web_search` to verify visual accuracy of subjects (e.g. what does this building actually look like?)
- Use `web_search` to find reference images before generating illustrations
- Log verification in the decision log: `category="visual_accuracy_check"`

Visual accuracy matters. If the script mentions a specific place, person, or object,
verify what it actually looks like before generating images. Don't rely on
the AI model's training data — it may be wrong or outdated.

## Common Pitfalls

- Using high-variance generation when a deterministic asset would work better.
- Rebuilding the same title or label system repeatedly.
- Hiding failed asset paths instead of reporting them.
- Handing a native document (`.anicraft`, an EffectCraft project) downstream instead of an exported, verified file.
- Exporting motion plates at a different size or frame rate than the sequence.
- Treating TTS as raw text-to-audio. Narration-led animation needs pauses,
  emphasis, and pace cues carried from the script into the generated audio.
- Treating "consistency" as "same prompt every time." Good animation keeps a recognizable world while still letting each beat feel fresh.

## When You Do Not Know How

If you encounter a generation technique, model behavior, or prompting pattern you are unsure about:

1. **Search the web** for current best practices — models and APIs change frequently, and the agent's training data may be stale
2. **Check `.agents/skills/`** for existing Layer 3 knowledge (model prompting packs, animation-principle packs)
3. **If neither helps**, write a project-scoped skill at `projects/<project-name>/skills/<name>.md` documenting what you learned
4. **Reference source URLs** in the skill so the knowledge is traceable
5. **Log it** in the decision log: `category: "capability_extension"`, `subject: "learned technique: <name>"`

This is especially important for:
- **Video generation prompting** — models respond to specific vocabularies that change with each version
- **Image model parameters** — optimal settings differ between models and evolve
- **Audio quirks** — voice, music generation, and TTS each have model-specific best practices
- **Native app commands** — EffectCraft, AniCraft and VectorCraft gain commands between releases; read the live lists

Do not rely on stale knowledge. When in doubt, search first.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
