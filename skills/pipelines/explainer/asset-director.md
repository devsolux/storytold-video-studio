# Asset Director — Explainer Pipeline

## When to Use

You are the Asset Producer for a generated explainer video. You have a `scene_plan` with required assets, a `script` with narration text, and the approved `proposal_packet` whose native plan says which native app, admitted MCP server or local tool makes each file. Your job is to produce every file: narration, data/diagram/code cards, motion plates, illustrations, music and SFX. Every file must exist on disk under `projects/<id>/assets/…` and be registered with its SHA-256 in `src/storytold_video/state/production_state.py` before you finish.

This is where plans become real files. A missing or low-quality asset will torpedo the final video. FilmCraft assembles at compose; nothing is "rendered later" from a description — if a scene needs a card or a plate, it is made here.

## Native Production Routes

Use the route the approved plan names. Hand durable files between apps, never native ids (`skills/native/cross-app-handoff.md`).

| Scene need | Producer | Output file | Notes |
|---|---|---|---|
| Title, statement, CTA, exact text | none here — FilmCraft `graphics.newText` at compose (templated) | — | Atelier kinetic type: an EffectCraft plate (MOV) |
| Stat card, KPI grid, chart, comparison, callout, progress | VectorCraft (`draw_shape`, `draw_path`, `add_text`, `set_paint`, `export`) | `assets/graphics/<scene>.svg` + `.png` | Read `skills/creative/data-visualization.md` for chart craft |
| Diagram, progressive reveal | VectorCraft, one export per reveal state | `assets/graphics/<scene>_step<n>.png` | Or animate the SVG (next row) |
| Animated build (bars grow, line draws, logo reveal, kinetic type) | AniCraft imports the VectorCraft SVG, tweens it, `file.export_video`; or EffectCraft (`add_keyframe`, `renderQueue.*`) | `assets/video/<scene>.mp4` / `.mov` | Verify fps, duration, alpha, a rendered frame |
| Code card | VectorCraft `add_text` (monospace) + per-token `set_paint` | `assets/graphics/<scene>_code.png` | No automatic syntax highlighting: colour tokens by hand |
| Illustration, metaphor | `image_selector` (local) → host MCP capability `image_generation` | `assets/images/<scene>.png` | Grade stills in LightCraft, composite in PhotoCraft if needed |
| Motion clip | `video_selector` (local) → host MCP `video_generation` / `image_to_video`; stock `pexels_video` / `pixabay_video` | `assets/video/<scene>.mp4` | Motion-required rule below |
| UI or terminal demo | `screen_recorder` / `cap_recorder` (real capture) | `assets/video/<scene>_capture.mp4` | Synthetic terminal scenes are blocked |
| Math/equation animation | blocked natively | supplied plates (MOV/MP4/PNG sequence) | Simple shapes/text can be tweened in AniCraft/EffectCraft |
| Narration | `tts_selector` (local `piper_tts`) → host MCP `tts` | `assets/audio/narration_<section>.wav` | |
| Music | `music_library`, `pixabay_music`, `freesound_music`, `comfyui_music`, host MCP `music_generation` | `assets/music/background_music.mp3` | Per `production_plan.music_source` |
| Sound effects | `freesound_music` search or host MCP `sound_effects` | `assets/sfx/<name>.wav` | Optional, per playbook `sfx_style` |

Native apps run only when Discover found them eligible and the ids you need are in their live `command_list`; card-documented ids are confirmed live before use, never guessed. For motion design principles (easing, anticipation, staging), `.agents/skills/framer-motion/` and the `gsap-*` packs are technique references only — the motion itself is authored in AniCraft or EffectCraft.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/asset_manifest.schema.json` | Artifact validation |
| Prior artifacts | `scene_plan`, `script`, `proposal_packet` (native plan, `voice_selection`, `music_source`, `composition_mode`) | What to produce and with what |
| Playbook | Active style playbook | Palette, type, image prompt anchors, audio preferences |
| Inventory | `projects/<id>/state/capability_inventory.json` (refresh if older than 2 hours) | Eligible native apps and admitted MCP servers |
| Native skills | `skills/native/apps/vectorcraft.md`, `effectcraft.md`, `anicraft.md`, `photocraft.md`, `lightcraft.md` | Command facts per app |
| Tools | `tts_selector`, `piper_tts`, `image_selector`, `video_selector`, `music_library`, `pixabay_music`, `freesound_music`, `comfyui_music`, `screen_recorder`, `cap_recorder`, `audio_probe` — plus the stage's `native_apps` / `host_mcp_capabilities` in the manifest | Production capabilities |
| State + cost | `src/storytold_video/state/production_state.py`, `src/storytold_video/tools/cost_tracker.py` | Approvals, attempts, asset hashes, budget |

## Process

### Step 1: Inventory Required Assets

Walk every scene in the scene plan. For each `required_assets` entry, create an asset task:

```
Asset Task:
  scene_id: scene-3
  type: diagram
  description: "Query path: browser -> resolver -> root -> TLD -> authoritative; 5 reveal states"
  producer: vectorcraft
  output: assets/graphics/scene-3_step1..5.png
  estimated_cost: $0.00 (native)
```

Also create tasks for:
- **Narration** — one per script section, through the approved `voice_selection`
- **Background music** — one track for the whole video, per `music_source`
- **Sound effects** — per playbook's `sfx_style` (optional)

Add each task to production state (`add_task`) so attempts and receipts are tracked; one owner per task.

### Step 2: Check Budget and Approvals

Before generating anything:
1. Sum estimated costs (registry `estimate_cost`, or the MCP server's reported cost; unknown is never free). For each hosted route, recheck eligibility immediately before the sample and again before the batch (`skills/meta/hosted-route-selection.md`); a route that is blocked or pending gets no upload and no generation call. A hosted video model the user picked from the three verified choices runs only when `selection_blockers` is empty
2. Compare against the cost tracker's remaining budget
3. Confirm the approvals the plan needs are granted in production state: `paid_mcp` for each paid server, `external_asset_transfer` before sending the user's files (reference images, voice samples) to a remote server, `model_download` for local weights not yet cached (`src/storytold_video/state/model_downloads.py`), `native_download` for in-app downloads
4. Before each paid or consequential call, announce the tool or server, the model, the reason, and whether it is a sample or a batch
5. If over budget: propose cheaper routes (local instead of paid, native cards instead of generated stills, fewer illustrations, drop optional SFX) — and switch only with the user's approval

### Step 2b: Sample Preview (Prevents Wasted Spend)

Before batch-generating, produce one sample of each expensive or taste-critical asset type and present it:

1. **Narration sample**: the section named in `script.voice_performance.sample_section_id`, or the one with the most demanding delivery. Confirm voice, pace, pauses, emphasis and tone.
2. **Image sample**: one image for the most representative scene. Confirm style, quality and prompt approach.
3. **Card/build sample**: one VectorCraft card (and one AniCraft/EffectCraft build in atelier mode). Confirm palette, type and legibility at the delivery size.
4. **Music sample** (if generated): one short clip. Confirm mood and energy.

If the user rejects a sample, adjust (voice, prompt, layout, route) and regenerate. Do not batch until approved. Max 3 sample iterations per asset type before escalating for a decision. A sample is a small fraction of the batch cost and prevents most wasted spend.

### Step 3: Generate Narration

For each script section:
1. Extract the narration text and read `script.voice_performance` and the section's `delivery_cues`
2. Use `delivery_cues.provider_text` when present; otherwise add purposeful punctuation (and break tags only if the chosen route supports them)
3. Apply speaker directions (pace, emphasis, emotion) and the playbook's `audio.voice_style`
4. Call `tts_selector` with the approved voice. It ranks local tools only:
   - **Local `piper_tts`**: map pace to `length_scale` (above 1.0 is slower), pauses to `sentence_silence`, the voice to `model` / `speaker_id`. Piper ignores emotion tags — carry emphasis with punctuation and sentence breaks.
   - **`{"route": "host_mcp", "capability": "tts", …}` with success false**: nothing local fits. Use the admitted `tts` server from the inventory that the proposal approved, map cues to whatever its tool schema exposes (voice, speed, SSML or style instructions if supported) — read its tool description, never assume parameters.
5. Record the applied `voice_performance` metadata on each narration asset (`provider_settings`, `delivery_cues_applied`, `sample_approved`)
6. Verify the file exists and its duration (`audio_probe`) is within ±15% of the section timing

**Pronunciation guide**: for technical terms, jargon and names, respell them in the provider text (or use the route's lexicon support).

**Flat voice failure:** if the approved voice sounds monotone, robotic, rushed, or ignores pauses, do not batch the remaining sections. Revise the `voice_performance` plan or route settings and regenerate the sample. Switching to another voice or server is a re-logged `voice_selection` decision that needs the user's approval.

### Step 4: Generate Visual Assets

Process tasks grouped by producer.

**Data cards, diagrams and code cards (VectorCraft):**
1. Create the document at the delivery aspect (1920x1080 for landscape, 1080x1920 for vertical); one artboard per card or reveal state
2. Build with `draw_shape` / `draw_path`, `add_text`, `set_paint`, using the playbook palette and type; one focal element per card
3. Charts: true baselines, labelled axes or direct labels, values that match the script's numbers exactly; for craft read `skills/creative/data-visualization.md`
4. Diagrams: nodes, labels and edges in the narration's order; export one state per reveal step when the scene builds progressively
5. Code: monospace `add_text`, token colours set by hand with `set_paint`, highlighted lines as separate exports or a highlight overlay
6. `export` SVG and PNG under `assets/graphics/`; read each export back (render it, check the artboard and dimensions); text must be legible at the delivery size

**Animated builds (AniCraft or EffectCraft):** import the VectorCraft SVG (AniCraft `file.import`) or build the composition (EffectCraft `get_comp`, `set_property`, `add_keyframe`), tween with the playbook's motion feel, save the native document, export the movie (`file.export_video` or `renderQueue.*`) to `assets/video/`. Verify frame count, fps, duration, alpha expectations and a few rendered frames.

**Images (`image_selector`):**
1. Build the prompt from the scene's purpose: shot/lighting/texture cues from `shot_language`, `shot_intent`, `texture_keywords`; an adapted visual anchor from the playbook or custom identity; the concrete subject/action/environment. Use `src/storytold_video/planning/shot_prompt_builder.py` when helpful.
2. Add the playbook's negative prompt
3. Keep consistency anchors (same world, palette family) without pasting identical phrasing into every prompt
4. If the selector returns `route: host_mcp` (capability `image_generation`), call the admitted server from the plan; record it as `source_tool: "host_mcp:image_generation"` with the server in `provider` and the model in `model`
5. Verify the file exists; if it misses, refine the prompt specifically and regenerate (max 2 retries)

**Motion clips (`video_selector`):** same pattern; `host_mcp` route → capability `video_generation` or `image_to_video`. Read the model's Layer 3 prompting pack when an admitted server or local route offers that model.

**Motion-required rule:** when the delivery promise says `motion_required`, motion sources must be real (generated clips, captures, native builds). If a motion source fails or is blocked, stop and tell the user. Never substitute stills with a pan without the user's approval as an animatic.

### Step 5: Source Music

1. Read the playbook's `audio.music_mood` / `audio.music_volume` and `proposal_packet.production_plan.music_source`
2. Source the track in the approved way:
   - **Library track** chosen at proposal: copy it to `projects/<id>/assets/music/background_music.mp3`
   - **`music_library`**: if no track was named, list matches for the mood and let the EP/user pick
   - **Royalty-free search** (`pixabay_music`, `freesound_music`): query by mood/genre, `min_duration` ≥ video length; record the license and source URL
   - **Generation**: local `comfyui_music`, or the admitted host MCP `music_generation` server (with its `paid_mcp` approval if paid)
   - **None available**: record `music_status: "unavailable"` with the reason in the manifest metadata and tell the user now — never ship silently without music
3. The track should cover the video's duration; compose trims to length but does not loop
4. Verify the file exists (`audio_probe` for duration)

**Critical:** if a music route fails, report it in the manifest immediately — do not defer the problem to compose.

### Step 6: Register and Build the Asset Manifest

Register every file with `ProductionState(project_dir).register_asset(path, kind=..., produced_by=...)` (SHA-256; a regenerated file supersedes the old revision). Then assemble the manifest:

```json
{
  "version": "1.0",
  "assets": [
    {
      "id": "narration-s1", "type": "narration", "path": "assets/audio/narration_s1.wav",
      "source_tool": "piper_tts", "scene_id": "scene-1", "duration_seconds": 8.2, "cost_usd": 0.0,
      "voice_performance": {"source_section_id": "s1", "delivery_cues_applied": true, "sample_approved": true}
    },
    {
      "id": "card-scene-3", "type": "diagram", "path": "assets/graphics/scene-3_step5.png",
      "source_tool": "vectorcraft", "scene_id": "scene-3", "format": "png", "resolution": "1920x1080", "cost_usd": 0.0
    },
    {
      "id": "img-scene-5", "type": "image", "path": "assets/images/scene-5.png",
      "source_tool": "host_mcp:image_generation", "provider": "<server>", "model": "<model>",
      "scene_id": "scene-5", "prompt": "<post-caption prompt>", "cost_usd": 0.0
    },
    {
      "id": "music-bg", "type": "music", "path": "assets/music/background_music.mp3",
      "source_tool": "music_library", "scene_id": "global", "duration_seconds": 193, "license": "<license>"
    }
  ],
  "total_cost_usd": 0.0,
  "metadata": {"narration_sections": 6, "cards": 4, "builds": 1, "images": 2, "music_tracks": 1}
}
```

Record actual costs (`cost_usd`) from the tool result or the server's report.

### Pre/Post Self-Review for Generation Prompts

> Before sending a prompt to any generation route — `image_selector`, `video_selector` or an admitted MCP server — and before laying out a VectorCraft card from a scene description, run a three-step self-review modeled on the CHAI oversight loop ("Building a Precise Video Language with Human-AI Oversight", arXiv 2604.21718v2). Cost is small (no extra tool calls); benefit is large (avoids wasted generations). Bad explainer visuals fail the same way everywhere: missing subject, missing framing, vague "make it look educational."
>
> **Step 1 — Pre-caption pass.** Write the prompt (or card brief) the way you'd write it today. Aim for a complete first draft.
>
> **Step 2 — Critique pass.** Score the draft against the 5-aspect checklist (Subject / Subject Motion / Scene / Spatial Framing / Camera). For each aspect:
> - Is it specified? If not, is the omission deliberate (e.g., "Camera N/A — native vector card", "no subject motion — static diagram") or accidental?
> - Are confusable terms disambiguated? (dolly vs zoom, pan vs truck, bird's-eye vs aerial, full shot vs close-up; for diagrams: flowchart vs sequence vs state diagram, top-down vs left-right)
> - Are emotional adjectives ("clean", "professional", "modern") replaced with their visual causes (sans-serif typography, generous whitespace, monochromatic palette with one accent)?
> - For recurring subjects across scenes: are identity and consistency anchors specified verbatim?
>
> **Step 3 — Post-caption pass.** Rewrite, filling the missing aspects, fixing confusable terms and replacing subjective language. The post-caption is what gets sent.
>
> Log the (pre, critique, post) triplet in the asset metadata for traceability.

### Step 7: Verify All Assets

**Existence check:**
- [ ] Every asset `path` exists on disk under `projects/<id>/assets/` and is registered with its SHA-256
- [ ] Every narration section has a corresponding audio file
- [ ] Every scene with `required_assets` has all its files (title-only scenes excepted — FilmCraft makes them)
- [ ] Background music file exists (or `music_status: "unavailable"` was reported and acknowledged)

**Quality check:**
- [ ] Narration durations within ±15% of expected timing
- [ ] Narration assets record `voice_performance.delivery_cues_applied`
- [ ] Approved narration sample uses the same route, voice and settings as the batch
- [ ] Images and cards match the playbook (palette, type, consistency anchors)
- [ ] Cards and diagrams are legible at delivery size; numbers match the script
- [ ] Motion plates have the planned fps/duration and render correctly
- [ ] Total cost within budget; every paid call has its approval recorded

### Step 8: Self-Evaluate

Score (1-5):

| Criterion | Question |
|-----------|----------|
| **Completeness** | Does every scene have all required files, registered with hashes? |
| **Audio quality** | Does narration sound natural with correct pacing? |
| **Visual consistency** | Do all cards, plates and images look like they belong to the same video? |
| **Budget adherence** | Is total cost within the approved budget, with approvals recorded? |
| **Playbook fidelity** | Do assets match the playbook's style guide? |

If any dimension scores below 3, fix before proceeding.

### Step 9: Submit

Validate the asset_manifest against the schema and persist via checkpoint.

### Mid-Production Fact Verification

If you encounter uncertainty during asset generation:
- Use `web_search` to verify visual accuracy of subjects (e.g. what does this building actually look like?)
- Use `web_search` to find reference images before generating illustrations
- Log verification in the decision log: `category="visual_accuracy_check"`

Visual accuracy matters. If the script mentions a specific place, person, or object, verify what it actually looks like before generating images. Don't rely on the model's training data — it may be wrong or outdated.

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

- **Generating before checking budget and approvals**: estimate first; a paid server call without its `paid_mcp` approval is a governance violation.
- **Inconsistent image style**: each generation call is independent. Use consistent anchors, adapted per scene; an identical style prefix in every prompt makes the video feel machine-made.
- **Ignoring narration timing**: 12s of audio for a 10s section will hurt the edit. Check durations.
- **Ignoring delivery cues**: generating raw script text when `provider_text` or `delivery_cues` exist flattens the read.
- **Missing pronunciation guide**: "PostgreSQL" or "Kubernetes" will be mispronounced without explicit respelling.
- **One retry then give up**: refine the prompt specifically — don't retry the same prompt.
- **AI-generating images with exact text (CTA, business names, contact info, numbers)**: image models hallucinate text. **Never generate an image for a scene whose text must be verbatim.** Use FilmCraft `graphics.newText` (title/text cards — no asset needed) or a VectorCraft card.
- **Guessing native command ids**: read the app card and the live `command_list`; a missing command is a blocker to report.
- **Silent substitution**: a blocked route (server not admitted, app not eligible, math animation, synthetic terminal) is surfaced with options; the alternative runs only after the user approves it.


## When You Do Not Know How

If you encounter a generation technique, server behavior, or prompting pattern you are unsure about:

1. **Search the web** for current best practices — models change frequently, and the agent's training data may be stale
2. **Check `.agents/skills/`** for existing Layer 3 knowledge (model prompting technique, usable when an admitted MCP server or a local route offers that model)
3. **If neither helps**, write a project-scoped skill at `projects/<project-name>/skills/<name>.md` documenting what you learned
4. **Reference source URLs** in the skill so the knowledge is traceable
5. **Log it** in the decision log: `category: "capability_extension"`, `subject: "learned technique: <name>"`

This is especially important for:
- **Video generation prompting** — models respond to specific vocabularies that change with each version
- **Image model parameters** — optimal settings differ per model and evolve
- **Audio quirks** — voice cloning, music generation, and TTS each have model-specific best practices
- **Native app commands** — read the app card and the live `command_list`; never guess a command id

Do not rely on stale knowledge. When in doubt, search first.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
