# Asset Director - Cinematic Pipeline

## When To Use

This stage prepares the usable media for the final cinematic edit: source selects, title-card assets, optional support inserts, music, ambience, and subtitle assets when needed.

## Native authoring for cinematic titles and overlays

Every asset here is a **file** FilmCraft will import (`skills/native/cross-app-handoff.md`). The `composition_mode` locked at proposal decides the route: templated uses FilmCraft's own recipes, atelier renders bespoke assets in the native apps (art direction from `skills/meta/bespoke-composition.md`). Cinematic pieces lean on a handful of high-craft motion patterns:

| Cinematic need | Templated | Atelier |
|---|---|---|
| Hero title with subtle reveal | FilmCraft `graphics.newText` card (placed at compose) | EffectCraft text comp with keyframed opacity/scale/tracking, rendered to a movie (alpha when it sits over footage) |
| Logo build / cinematic sting on SVG | — | VectorCraft SVG → AniCraft stroke/tween animation (`file.export_video`) or EffectCraft |
| Curved camera move across a wide still or plate | FilmCraft motion keyframes on the clip (resolved live) | EffectCraft camera/position keyframes on a motion path |
| Per-character title reveal (prestige / trailer style) | — | EffectCraft, one layer per character or the text animators the live schema offers |
| Cinematic easings (weighted, stuttering) | — | EffectCraft keyframe easing, checked with `render_frame` contact sheets (`times`) |
| Name plate lower-third with settle | FilmCraft `graphics.newText` on V2 | EffectCraft render with alpha |
| Film grain / particle texture | — | EffectCraft-rendered plate, baked into the shot or title render it belongs to |
| Color grade / LUT | FilmCraft colour effect at compose; stills via LightCraft `set_develop` / `apply_preset` / `export` | same |

Restraint still rules: a fade-in title does not need a bespoke comp. Check every render (frame rate, duration, alpha, a looked-at frame) before it enters the manifest. EffectCraft, AniCraft, VectorCraft and LightCraft ids are card-documented: confirm them in the live `command_list` first.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/asset_manifest.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]`, `state.artifacts["proposal"]["proposal_packet"]` | Scene intent and beat plan |
| Local tools | `video_selector`, `image_selector`, `tts_selector` (rank local tools only), `subtitle_gen`, `pixabay_music` (free, default), `freesound_music` (free), `music_library`, `comfyui_music` | Support assets, music, cues |
| Host MCP | admitted `video_generation`, `image_to_video`, `image_generation`, `music_generation`, `sound_effects` servers from the capability inventory | Remote generation, only as approved at proposal |
| Native apps | EffectCraft, VectorCraft, AniCraft, LightCraft, SoundCraft (`audiosuite.process` + `bounce_mix` for clean-up and loudness) | Titles, plates, stills, audio prep |
| Playbook | Active style playbook | Brand and typography consistency |

When a selector returns `{"route": "host_mcp", "capability": ...}` (success false), nothing local fits: use the admitted server the proposal approved for that capability, or stop and ask. Recheck that route's eligibility (`skills/meta/hosted-route-selection.md`) immediately before the sample and again before the batch; any provider, model, account or setting change goes back to the user. For hosted video clips, run the model the user picked from the three verified choices, and send a sample, batch or retry only when `selection_blockers` is empty (fresh quote, same route and settings, approvals in place). Every file lands under `projects/<id>/assets/…` and is registered with its SHA-256 in `src/storytold_video/state/production_state.py`.

## Process

### 3D worlds are blocked

No reviewed native app renders 3D scenes. A continuous 3D world fly-through needs **supplied rendered plates** (EXR/PNG sequence or MOV) that FilmCraft places. A host MCP `3d_generation` server makes assets, not scene renders; a `3d_scene_rendering` server counts only if one is connected and admitted. If the approved promise depends on a world render and no plates exist, stop and escalate — never fake the camera with pan/zoom over stills.

### 1. Prioritize Source Selects

Start with:

- source footage selects,
- stills,
- title-card backgrounds,
- any approved provided music or ambient beds.

These are the primary materials. Everything else is support.

If `proposal_packet.metadata.motion_required = true`, actual moving footage or generated video clips are mandatory. In that case:

- stills may be used only as reference material or backing elements inside a larger motion composition,
- stills may not replace the planned motion shots,
- a still-image teaser is not an acceptable fallback unless the user explicitly approves an animatic.

### 1b. Sample Preview (Prevents Wasted Spend)

Before batch-generating support assets, produce one sample of each expensive generated type and show the user:

1. **Generated insert sample** (local `video_selector` / `image_selector`, or the approved host MCP server): Generate one representative visual. Confirm it complements the source footage before batching.
2. **Music sample** (try `pixabay_music` first — free, searchable by mood/BPM; fall back to `freesound_music` for cues and ambience; only reach for generation — local `comfyui_music` or the approved host MCP `music_generation` server — when the search tools miss the brief): sample or retrieve a short clip. Confirm mood and energy match the beat plan.

If `motion_required = true`, the representative visual must be a video clip sample, not a still image sample.

If rejected, adjust parameters and retry (max 3 iterations). Do not batch until approved.

Before the sample is generated, tell the user exactly which generation path will be used:

- tool or MCP server,
- where it runs and what it costs (registry / `estimate_cost` / the server's own report; unknown is never free),
- model or variant,
- generation mode,
- why it was selected.

Paid MCP use needs its `paid_mcp` approval, sending the user's footage or images to a remote server an `external_asset_transfer` approval, and uncached local weights a `model_download` approval — all recorded in `src/storytold_video/state/production_state.py` before the call.

If that path fails, stop and ask before trying a different server, model, or generation mode.

### 2. Generate Support Assets Only Where Needed

Optional generated assets should fill clear gaps:

- missing transitional b-roll,
- concept-led inserts,
- texture or atmosphere cards,
- simple textural motion backgrounds.

For motion-required jobs, generated shots come from local video models (`video_selector`) or the approved host MCP `video_generation` / `image_to_video` server; native motion (EffectCraft renders) also counts. `image_selector` may support look development, concept frames, or embedded design layers, but it does not satisfy the motion requirement by itself.

### 3. Prepare A Real Audio Plan

Store:

- chosen music track or prompt,
- ambience layers,
- impact or transition sounds,
- subtitle assets if dialogue or narration is present (`subtitle_gen` writes SRT/VTT for FilmCraft `captions.import`).

Noisy source dialogue is cleaned in SoundCraft (`audiosuite.process`, then `bounce_mix` with `normalize`) and the result saved as a new asset; the original stays untouched. Beat-aware cutting starts here: run `audio_energy` on the chosen track and store its energy sections for the edit.

### 4. Use Metadata For Rights And Intent

Recommended metadata keys:

- `source_selects`
- `music_plan`
- `ambience_plan`
- `title_assets`
- `generated_support_assets`
- `rights_notes`

### Pre/Post Self-Review for Generation Prompts

> Before sending a prompt to any image or video generation tool, run a three-step self-review modeled on the CHAI oversight loop ("Building a Precise Video Language with Human-AI Oversight", arXiv 2604.21718v2). Cost is small (no extra tool calls); benefit is large (avoids wasted generations). For cinematic, this matters most for **hero-frame prompts** — one bad hero frame ruins the piece, and hero frames are the most expensive shots to regenerate.
>
> **Step 1 — Pre-caption pass.** Write the prompt the way you'd write it today. Do not over-edit; aim for a complete first draft.
>
> **Step 2 — Critique pass.** Score the draft against the 5-aspect checklist (Subject / Subject Motion / Scene / Spatial Framing / Camera). For each aspect:
> - Is it specified? If not, is the omission deliberate (e.g., "no subject — scenery shot") or accidental?
> - Are confusable terms disambiguated? (dolly vs zoom, pan vs truck, bird's-eye vs aerial, fisheye vs barrel, full shot vs close-up)
> - Are emotional adjectives ("epic", "moody", "cinematic") replaced with their visual causes (low-key lighting, slow push-in, anamorphic flare, deep shadows)?
> - For multi-shot prompts and identity-anchored hero frames: is identity anchored verbatim across shots?
>
> **Step 3 — Post-caption pass.** Rewrite filling the missing aspects, fixing confusable terms, and replacing subjective language. The post-caption is what gets sent to the generation tool.
>
> Log the (pre, critique, post) triplet in the asset metadata for traceability. This mirrors the CHAI workflow and creates a record the reviewer can audit.

### 5. Quality Gate

- source and support assets are clearly distinguished,
- generated inserts are limited and purposeful,
- audio plan matches the beat map,
- every referenced file exists and is registered with its SHA-256.
- if motion is required, the asset set contains actual video clips for the motion-led beats.

### Mid-Production Fact Verification

If you encounter uncertainty during asset generation:
- Use your own web research (or an admitted host MCP `research` server) to verify visual accuracy of subjects (e.g. what does this building actually look like?)
- Find reference images the same way before generating illustrations
- Log verification in the decision log: `category="visual_accuracy_check"`

Visual accuracy matters. If the script mentions a specific place, person, or object,
verify what it actually looks like before generating images. Don't rely on
the AI model's training data — it may be wrong or outdated.

## Remake Mode (only with a `remake_plan`)

Applies only when the project has a `remake_plan` (`docs/REFERENCE_REMAKE.md`).

- Record `asset_ids` for every active moment (an empty list says the moment is made in
  FilmCraft without a file, such as a title).
- Every asset is original, generated, or one of the user's deliverable sources. The
  checkpoint writer rejects an asset that is the reference or has its content: analysing
  the reference grants no permission to reuse it. Only when the user owns the reference
  and wants its footage used is it listed again in `inputs` as a `deliverable_source`
  with its authorization (and reviewed with `source_media_review`).
- When one moment is revised later, regenerate only the assets that moment lists and
  keep every other asset id unchanged.

## Common Pitfalls

- Generating extra shots before proving the source edit works.
- Treating music as a single loop instead of a beat-aware element.
- Forgetting rights or provenance notes for supplied assets.
- Quietly downgrading from video clips to still images because one server, model or native app failed.
- Quietly switching servers or models after the user approved a generation path.


## When You Do Not Know How

If you encounter a generation technique, model or server behavior, or prompting pattern you are unsure about:

1. **Search the web** for current best practices — models and APIs change frequently, and the agent's training data may be stale
2. **Check `.agents/skills/`** for existing Layer 3 knowledge (model-specific prompting guides, native app notes)
3. **If neither helps**, write a project-scoped skill at `projects/<project-name>/skills/<name>.md` documenting what you learned
4. **Reference source URLs** in the skill so the knowledge is traceable
5. **Log it** in the decision log: `category: "capability_extension"`, `subject: "learned technique: <name>"`

This is especially important for:
- **Video generation prompting** — models respond to specific vocabularies that change with each version
- **Image model parameters** — optimal settings differ per model (use model-specific guidance only when an admitted MCP server or a local route offers that model)
- **Audio quirks** — voice cloning, music generation, and TTS each have model-specific best practices
- **Native app commands** — read ids and parameters live (`command_list`, `get_property`, `sequence_inspect`); never guess them

Do not rely on stale knowledge. When in doubt, search first.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
