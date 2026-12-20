# Asset Director - Hybrid Pipeline

## When To Use

This stage prepares the support kit around the anchor edit: subtitles, diagrams, generated inserts, narration, music, and reusable overlay systems.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/asset_manifest.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]`, `state.artifacts["idea"]["brief"]` | Support needs and variant plan |
| Tools | `subtitle_gen`, `tts_selector`, `image_selector`, `video_selector`, `pexels_video`, `pixabay_video`, `pexels_image`, `pixabay_image`, `music_library` — selectors rank local tools only | Optional support asset production |
| Native apps | VectorCraft, EffectCraft, PhotoCraft, LightCraft, SoundCraft (the stage's `native_apps` in the manifest) | Support files handed to FilmCraft |
| Host MCP | admitted servers for the stage's `host_mcp_capabilities` (`image_generation`, `video_generation`, `image_to_video`, `tts`, `music_generation`) | Generation nothing local covers |
| Playbook | Active style playbook | Consistency rules |

## Production Routes

Every support asset is a file under `projects/<id>/assets/…`, registered with its SHA-256 in `src/storytold_video/state/production_state.py` before the edit uses it. Apps exchange files, never native ids.

- **Native apps:** VectorCraft for diagrams, stat cards, code cards, label and lower-third systems (`draw_shape`, `draw_path`, `add_text`, `set_paint`, `export` — export PNG, since `video_compose` `plan` places raster images and video, not SVG); EffectCraft for animated callouts and motion plates (`get_comp`, `set_property`, `add_keyframe`, `renderQueue.*` to a movie); PhotoCraft / LightCraft for stills and their colour; SoundCraft for cleanup (`audiosuite.process`) and loudness (`bounce_mix` with `normalize`). Ids beyond the app cards are read live with `command_list`.
- **Local tools first:** a selector that finds nothing local returns `{"route": "host_mcp", "capability": ...}` with `success: false`. Then pick an admitted server for that capability from the inventory (`skills/meta/hosted-route-selection.md`; a hosted video insert uses the model the user picked from the three verified choices), announce server, model, reason and sample-vs-batch, and record the `paid_mcp` / `external_asset_transfer` approval before the call (`model_download` for uncached local weights). Never swap an approved route without asking.
- **Motion stays motion:** a generated or stock insert promised as moving footage is never replaced by a still or a Ken Burns move. If its route is blocked, stop and ask.

## Process

### 1. Build Shared Support Assets First

Start with reusable systems:

- subtitle treatment,
- lower-third or label system,
- stat-card system,
- CTA container,
- diagram style.

### 1b. Sample Preview (Prevents Wasted Spend)

Before batch-generating support assets, produce one sample of each expensive generated type and show the user:

1. **TTS sample** (if narration is needed): Generate one section. Confirm voice and tone before batching.
2. **Image/video sample** (if generating inserts): Generate one representative visual. Confirm style fits the source footage before batching.
3. **Card sample** (if diagrams or stat cards are needed): export one VectorCraft card and look at it over a real source frame.

If rejected, adjust parameters and retry (max 3 iterations). Do not batch until approved.

### 2. Generate Only The Support Assets You Need

Support assets should fill identified needs from the script and scene plan, not speculative possibilities.

### 3. Preserve Anchor Truth

Keep the metadata clear about which assets are:

- source-derived,
- provided,
- recorded,
- generated.

### 4. Use Metadata For The Support Map

Recommended metadata keys:

- `shared_support_assets`
- `scene_asset_index`
- `source_vs_generated_map`
- `variant_assets`

### 5. Quality Gate

- support assets map to real narrative needs,
- reusable kits are present,
- source and generated assets are clearly separated,
- every referenced file exists.

### Mid-Production Fact Verification

If you encounter uncertainty during asset generation:
- Use `web_search` to verify visual accuracy of subjects (e.g. what does this building actually look like?)
- Use `web_search` to find reference images before generating illustrations
- Log verification in the decision log: `category="visual_accuracy_check"`

Visual accuracy matters. If the script mentions a specific place, person, or object,
verify what it actually looks like before generating images. Don't rely on
the AI model's training data — it may be wrong or outdated.

## Common Pitfalls

- Overbuilding support assets before the anchor cut is proven.
- Losing track of which assets are generated versus supplied.
- Creating inconsistent overlay systems across one project.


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
