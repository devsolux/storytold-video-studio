# Asset Director - Clip Factory Pipeline

## When To Use

This stage builds the shared visual and audio kit for the entire clip batch. The key is reuse, not bespoke design per clip.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/asset_manifest.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]`, `state.artifacts["idea"]["brief"]` | Clip plans and rankings |
| Tools | `subtitle_gen`, `face_tracker` | Batch-ready captions and reframe data |
| Native apps | SoundCraft (cleanup, loudness), VectorCraft (brand frame, watermark, lower third), EffectCraft (atelier hook plates only) | Shared files handed to FilmCraft |
| Playbook | Active style playbook | Subtitle and overlay consistency |

Every asset is a file under `projects/<id>/assets/…`, registered with its SHA-256 in `src/storytold_video/state/production_state.py`. VectorCraft cards are exported as PNG (`video_compose` `plan` places raster images and video, not SVG). Hook titles and end cards are usually native FilmCraft `graphics.newText` titles written at edit, not assets.

## Process

### 1. Build Shared Assets First

Prefer reusable assets over per-clip reinvention:

- one subtitle style system,
- one hook text treatment,
- one lower-third treatment,
- one watermark / brand frame,
- one CTA / end-tag treatment if needed.

### 1b. Hero Scene Sample (Mandatory)

Before batch asset generation:
1. Identify the hero scene (the visual peak of the batch)
2. Produce ONE sample for that clip: its caption file and hook treatment over a real frame, plus any brand frame
3. Present it: "This is the visual direction for the most important clip. Does this match what you're imagining? I'll generate the rest in this style."
4. Wait for approval before proceeding to batch generation

This prevents the most expensive mistake: generating 10+ assets in a direction the user doesn't like.

### 2. Generate Per-Clip Subtitles

Each approved clip needs its own subtitle asset, timed from clip start rather than source start. This timestamp rebasing is critical.

Store clip-relative timing details in `asset_manifest.metadata.subtitle_map`. Write SRT or VTT: FilmCraft imports the file with `captions.import` and burns it with its own styling (animated word-by-word captions are blocked natively).

### 2b. Track Faces For Reframed Clips

For every clip planned as 9:16 or 1:1, run `face_tracker` on the source and keep its JSON (normalized face boxes with source timestamps) per clip in `asset_manifest.metadata.reframe_tracks`. Check the detection count: a clip whose subject is not found reliably goes back to the scene plan for a safer aspect ratio.

### 3. Normalize Audio Consistently

Use one treatment across the clip set so the batch feels like one series:

- similar loudness,
- similar noise floor,
- similar vocal clarity.

When the source needs cleanup, SoundCraft owns each clip's audio: import the clip range, `audiosuite.process` for noise and clarity, `bounce_mix` with `normalize` to one target (it reports LUFS and true peak), and record that target in `audio_profile`. The bounce then replaces the source audio in the edit (`audio_mix_owner: soundcraft`). Clean sources can stay on their own audio with matched FilmCraft `clip.audioGain` levels.

### 4. Keep Hook Assets Lightweight

Most hook overlays should be text-first and template-based. Do not spend time or budget generating bespoke art unless the batch truly benefits.

### 5. Use Metadata For Batch Structure

Recommended metadata keys:

- `shared_assets`
- `subtitle_map`
- `audio_profile`
- `clip_asset_index`
- `style_tokens`

### 6. Quality Gate

- every clip has subtitles,
- every clip has a clean audio asset (bounce with its reported loudness) or a verified source audio path,
- every reframed clip has its face-track file,
- shared assets are referenced consistently,
- the asset count stays practical for the batch size.

### Mid-Production Fact Verification

If you encounter uncertainty during asset generation:
- Use `web_search` to verify visual accuracy of subjects (e.g. what does this building actually look like?)
- Use `web_search` to find reference images before generating illustrations
- Log verification in the decision log: `category="visual_accuracy_check"`

Visual accuracy matters. If the script mentions a specific place, person, or object,
verify what it actually looks like before generating images. Don't rely on
the AI model's training data — it may be wrong or outdated.

## Common Pitfalls

- Forgetting to rebase subtitle timing per clip.
- Overdesigning hook assets so the batch becomes inconsistent.
- Normalizing some clips and not others.
- Treating a 10-clip batch like 10 unrelated projects.


## When You Do Not Know How

If you encounter a generation technique, provider behavior, or prompting pattern you are unsure about:

1. **Search the web** for current best practices — models and APIs change frequently, and the agent's training data may be stale
2. **Check `.agents/skills/`** for existing Layer 3 knowledge (model prompting guides, technique packs)
3. **If neither helps**, write a project-scoped skill at `projects/<project-name>/skills/<name>.md` documenting what you learned
4. **Reference source URLs** in the skill so the knowledge is traceable
5. **Log it** in the decision log: `category: "capability_extension"`, `subject: "learned technique: <name>"`

This is especially important for:
- **Video and image prompting** — models respond to vocabularies that change with each version; when an admitted MCP server or a local ComfyUI route offers a specific model, read its Layer 3 pack (`flux-best-practices`, `comfyui`, …)
- **Audio quirks** — voice cloning, music generation and TTS each have model-specific best practices
- **Native app commands** — ids and parameters change between releases: read the live `command_list` and the app card in `skills/native/apps/` instead of guessing

Do not rely on stale knowledge. When in doubt, search first.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
