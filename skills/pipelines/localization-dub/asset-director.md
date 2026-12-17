# Asset Director - Localization Dub Pipeline

## When To Use

This stage produces the localized asset kit: translated subtitle files, dubbed audio, optional lip-sync renders, and any language-specific replacements needed for the final outputs.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/asset_manifest.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]`, `state.artifacts["idea"]["brief"]` | Language plan and transcript package |
| Tools | `tts_selector` (ranks local voices such as `piper_tts`), `subtitle_gen`, `lip_sync` (Wav2Lip) | Dubbed audio, subtitles, optional lip-sync |
| Native apps | SoundCraft (voice cleanup, per-locale mix), VectorCraft / PhotoCraft (on-screen text replacement plates) | Files handed to FilmCraft |
| Host MCP | admitted servers for `tts`, `voice_clone`, `lip_sync`, `translation` when nothing local fits | Remote voice and lip-sync |
| Playbook | Active style playbook | Subtitle and replacement-text rules |

## Production Routes

Every asset is a file under `projects/<id>/assets/<locale>/…`, registered with its SHA-256 in `src/storytold_video/state/production_state.py`.

- **Voice:** `tts_selector` ranks local voices for the language; when it returns `{"route": "host_mcp", "capability": "tts", ...}` with `success: false`, pick an admitted `tts` server from the inventory. Keeping the original speaker's voice means a host MCP `voice_clone` server, the speaker's consent and an `external_asset_transfer` approval (their voice leaves the machine). Announce server, model, reason and sample-vs-batch before the first paid call (`paid_mcp`).
- **Lip-sync:** local `lip_sync` (needs a `model_download` approval if its weights are not cached) or a host MCP `lip_sync` server (`external_asset_transfer` for the face footage). Output is an MP4 per selected shot that replaces that range on V1.
- **Captions:** `subtitle_gen` writes SRT/VTT per locale, timed to the dub when one exists; FilmCraft imports it with `captions.import`.
- **Replacement text:** VectorCraft or PhotoCraft plates exported as PNG (`video_compose` `plan` places raster images and video, not SVG), or native FilmCraft titles written at edit.
- Never swap a voice, server or lip-sync route the user approved without asking; log a changed choice as a new `voice_selection` decision with the same subject.

## Process

### 1. Produce Subtitle Assets First

Create the subtitle or caption package for each language. This gives a reviewable fallback even if dubbed-audio generation or lip sync is blocked.

### 1b. Hero Scene Sample (Mandatory)

Before batch asset generation:
1. Identify the hero scene (the visual peak of the video)
2. Generate ONE sample dubbed audio clip for that scene in the target language
3. Present it: "This is the voice direction for the most important scene. Does this match what you're imagining? I'll generate the rest in this style."
4. Wait for approval before proceeding to batch generation

This prevents the most expensive mistake: generating 10+ dubbed assets in a direction the user doesn't like.

### 2. Generate Dubbed Audio Per Language

Use the approved translated script package, not raw machine output. Record which voice, tool or admitted server and model was used for each language. Clean or level a voice in SoundCraft (`audiosuite.process`) only when it needs it, and keep the untouched take.

### 3. Treat Lip Sync As Optional

Only generate lip-sync assets for scenes and languages that actually need it. If the tool path is blocked, record that and keep the dub-audio path alive.

### 4. Use Metadata For Localization Truth

Recommended metadata keys:

- `subtitle_assets_by_language`
- `dub_audio_assets_by_language`
- `lip_sync_assets_by_language`
- `voice_map` (locale → tool or server, model, voice)
- `background_audio` (M&E stem, voice-over bed or new bed per locale)
- `pronunciation_warnings`
- `blocked_assets`

### 5. Quality Gate

- subtitle assets exist,
- dubbed audio assets exist for planned dub outputs,
- lip-sync remains explicitly optional,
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

- Generating dubbed audio before finalizing translation review.
- Treating lip sync as mandatory for every language.
- Failing to record which language asset maps to which voice and subtitle set.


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
