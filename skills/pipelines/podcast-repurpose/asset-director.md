# Asset Director - Podcast Repurpose Pipeline

## When To Use

This stage builds the reusable kit for podcast-derived video assets: subtitles, speaker cards, quote cards, optional topic art, and optional music support.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/asset_manifest.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]`, `state.artifacts["idea"]["brief"]` | Deliverable plan and transcript truth |
| Tools | `subtitle_gen`, `image_selector`, `music_library`, `freesound_music`, `pixabay_music`, `comfyui_music` — selectors rank local tools only | Asset production |
| Native apps | SoundCraft (cleanup, loudness, mix), VectorCraft (speaker, quote, chapter and end cards), EffectCraft (motion plates), LightCraft / PhotoCraft (cover art, guest photos) | Files handed to FilmCraft |
| Host MCP | admitted servers for `image_generation`, `music_generation` when nothing local fits | Optional topic art and music |
| Playbook | Active style playbook | Brand consistency |

## Production Routes

Every asset is a file under `projects/<id>/assets/…`, registered with its SHA-256 in `src/storytold_video/state/production_state.py`. Apps exchange files, never native ids.

- **Audio:** SoundCraft imports each clip range, cleans it (`audiosuite.process`), adds the music bed if there is one, and bounces with `bounce_mix` + `normalize` to one target for the whole episode (it reports LUFS and true peak; bounce WAV/AIFF/FLAC). That bounce is the clip's audio (`audio_mix_owner: soundcraft`).
- **Cards:** VectorCraft (`draw_shape`, `add_text`, `set_paint`, `export`) exports PNG — `video_compose` `plan` places raster images and video, not SVG. Simple text cards can instead be native FilmCraft `graphics.newText` titles written at edit.
- **Motion plates:** EffectCraft compositions rendered to a movie (`renderQueue.*`). A waveform plate must really follow the audio — only with an audio-driven option in EffectCraft's live property list.
- **Generated or found extras:** `image_selector` and the music tools rank local routes; when one returns `{"route": "host_mcp", "capability": ...}` with `success: false`, pick an admitted server for that capability, announce server, model, reason and sample-vs-batch, and record the `paid_mcp` / `external_asset_transfer` approval first.

## Process

### 1. Start With Mandatory Assets

Highest priority:

- subtitles for every clip (`subtitle_gen` SRT/VTT, clip-relative timing),
- clean audio where needed (the SoundCraft bounce per clip),
- speaker attribution assets if multiple speakers appear,
- quote-card templates for quote-led outputs.

### 1b. Hero Scene Sample (Mandatory)

Before batch asset generation:
1. Identify the hero clip (the most important or impactful clip in the batch)
2. Generate ONE sample asset for that clip (subtitle style, speaker card, or quote card)
3. Present it: "This is the visual direction for the most important clip. Does this match what you're imagining? I'll generate the rest in this style."
4. Wait for approval before proceeding to batch generation

This prevents the most expensive mistake: generating 10+ assets in a direction the user doesn't like.

### 2. Treat Topic Graphics As Optional

Generated graphics should support the batch, not dominate it. Use them only when:

- the topic truly benefits from a clarifying image,
- the episode companion needs chapter separation,
- the budget can support consistent outputs.

### 3. Use Templates, Not Reinvention

Prefer reusable templates for:

- speaker cards,
- quote cards,
- end cards,
- brand containers.

### 4. Store Rich Asset Truth In Metadata

Recommended metadata keys:

- `speaker_assets`
- `subtitle_assets`
- `quote_card_assets`
- `topic_graphics`
- `music_assets`
- `audio_profile` (mix owner, loudness target, each bounce's reported LUFS and true peak)

### 5. Quality Gate

- all clips have subtitle assets,
- speaker identity is visually consistent,
- quote-card text remains mobile-readable,
- optional generated art stays within budget and style constraints.

### Mid-Production Fact Verification

If you encounter uncertainty during asset generation:
- Use `web_search` to verify visual accuracy of subjects (e.g. what does this building actually look like?)
- Use `web_search` to find reference images before generating illustrations
- Log verification in the decision log: `category="visual_accuracy_check"`

Visual accuracy matters. If the script mentions a specific place, person, or object,
verify what it actually looks like before generating images. Don't rely on
the AI model's training data — it may be wrong or outdated.

## Common Pitfalls

- Spending budget on optional art before subtitles and attribution assets are complete.
- Creating inconsistent speaker cards across the same episode.
- Overproducing topic graphics for long-form companion videos.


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
