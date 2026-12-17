# Asset Director - Avatar Spokesperson Pipeline

## When To Use

This stage prepares the actual spokesperson ingredients: narration, avatar or lip-sync footage, subtitle assets, branded backgrounds, and the minimal support graphics needed to complete the cut. Every asset is a file under `projects/<id>/assets/…`, registered with its SHA-256 in `src/storytold_video/state/production_state.py`.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/asset_manifest.schema.json` | Artifact validation |
| Prior artifacts | `state.artifacts["scene_plan"]["scene_plan"]`, `state.artifacts["script"]["script"]`, `state.artifacts["idea"]["brief"]` | Presenter plan and narration needs |
| Tools | `talking_head` (SadTalker), `lip_sync` (Wav2Lip), `tts_selector`, `subtitle_gen`, `image_selector`, `bg_remove`, `audio_probe` — selectors rank local tools and answer `{"route": "host_mcp", ...}` when nothing local fits | Avatar, narration, and support asset options |
| Host MCP | `avatar`, `lip_sync`, `tts`, `voice_clone` capabilities of admitted servers — the stage's `host_mcp_capabilities` in the manifest, recheck eligibility before each render (`skills/meta/hosted-route-selection.md`) | Remote presenter and voice routes |
| Native apps | SoundCraft (narration cleanup), VectorCraft (cards), EffectCraft (keying, animated plates) | Support files |
| Playbook | Active style playbook | Background, type, and subtitle rules |

## Process

### 1. Lock The Avatar Generation Path

Use one primary path, the one approved at idea, and record it clearly:

- `recorded_presenter` — real footage, no generation;
- `presenter_plate_lip_sync` — existing presenter plate plus new audio: local `lip_sync` (Wav2Lip) or host MCP `lip_sync`;
- `photo_talking_head` — still image plus audio: local `talking_head` (SadTalker) or host MCP `avatar`;
- `platform_avatar` — an avatar the user owns on a connected avatar server: host MCP `avatar`.

Before a remote render: confirm on the server that the chosen avatar, look and voice are eligible for the requested mode (read the server's own tool descriptions); an ineligible look is a blocker to report, never permission to switch to another avatar or engine. Keep the server's job id; if polling times out, resume or query that job instead of submitting again (a second submission can be billed twice). Local routes whose weights are not cached need a `model_download` approval at Execute; installing SadTalker or Wav2Lip is a setup proposal the user approves, never automatic.

Do not hide a blocked avatar path. Record it.

### 1b. Sample Preview (Prevents Wasted Spend)

Before batch-generating assets, produce one sample of each expensive type and show the user:

1. **Narration sample** (if generating it): one section. Confirm voice, pace, pronunciation and persona before batching the rest.
2. **Avatar sample**: a short test clip from the chosen route. Confirm mouth timing, face quality and stability before committing to full generation.

Before any paid or remote call, announce the server, the model or avatar, the reason, the cost (from `estimate_cost` or the server's reported cost) and whether it is a sample or the batch; it needs a `paid_mcp` approval when it costs money and an `external_asset_transfer` approval when a photo, plate, voice sample or script is uploaded. If rejected, adjust and retry (max 3 iterations). Do not batch until approved.

### 2. Resolve Narration Before Support Graphics

Spokesperson videos depend on speech. Determine whether narration is:

- supplied,
- TTS-generated (`tts_selector` ranks local `piper_tts`; when it returns the `host_mcp` route, use an admitted `tts` server),
- already embedded in a presenter plate.

Clean supplied narration only if needed: SoundCraft `audiosuite.process`, then `bounce_mix` with `normalize` (card-documented; confirm live). Generate the avatar from the final narration file, and `audio_probe` both: the render's duration must match the narration within a frame.

If narration is missing and no TTS route is available, mark the project blocked instead of pretending the stage succeeded.

### 3. Build The Minimal Support Kit

Prepare only what the scene plan actually needs:

- subtitle files (`subtitle_gen` SRT, `max_words_per_cue` 4–6),
- one lower-third system (VectorCraft template, PNG with transparency),
- CTA card (VectorCraft card, or a FilmCraft `graphics.newText` title at compose),
- background or plate assets (a moving EffectCraft loop or footage behind a keyed presenter; a matte from EffectCraft Keylight or local `bg_remove`),
- optional still or product support images (`image_selector`, supplied product shots).

### 4. Use Metadata For Capability Truth

Recommended metadata keys:

- `avatar_generation_path`
- `avatar_route` (local tool or host MCP server, model, job id)
- `narration_assets`
- `subtitle_assets`
- `background_assets`
- `scene_asset_index`
- `blocked_assets`
- `approvals` (ids of the `paid_mcp` / `external_asset_transfer` / `model_download` approvals used)

### 5. Quality Gate

- the avatar path is explicit,
- the presenter footage is real motion (no still-image stand-in),
- narration and avatar assets align in duration,
- support graphics stay minimal,
- every referenced file exists and is registered.

## No-Avatar Path

Only when the EP has triggered an approved narration-over-graphics pivot (no avatar route: no local `talking_head` or `lip_sync` ready, no admitted host MCP `avatar` or `lip_sync` server, no recorded presenter). This is a different deliverable, not a fallback: it gets its own delivery promise and slideshow-risk check, and it still needs motion.

### What to produce:
1. **Narration audio** — via `tts_selector` or an admitted `tts` server (mandatory; block the project if no TTS route exists either).
2. **Scene visuals** — one primary moving visual per scene that reinforces the spoken point: stock footage (`pexels_video`, `pixabay_video`), generated clips (`video_selector`, or its `host_mcp` route), EffectCraft/AniCraft motion graphics, or VectorCraft diagrams animated in AniCraft.
3. **Subtitle files** — same as standard path.
4. **Text cards** — key-point overlays, stat cards, CTA end card.
5. **Backgrounds** — consistent family matching the playbook.

### What to skip:
- No `talking_head`, `lip_sync` or avatar-server calls.
- No presenter framing metadata.

### Metadata for this path:
- `avatar_generation_path`: `"narration_over_graphics"`
- `pivot_reason`: why the no-avatar path was chosen, and the approval
- All other metadata keys remain the same.

### Mid-Production Fact Verification

If you encounter uncertainty during asset generation:
- Use `web_search` to verify visual accuracy of subjects (e.g. what does this building actually look like?)
- Use `web_search` to find reference images before generating illustrations
- Log verification in the decision log: `category="visual_accuracy_check"`

Visual accuracy matters. If the script mentions a specific place, person, or object,
verify what it actually looks like before generating images. Don't rely on
the AI model's training data — it may be wrong or outdated.

## Common Pitfalls

- Building decorative assets before the narration path is solved.
- Mixing multiple avatar-generation strategies in one simple spokesperson video.
- Marking the stage complete when the core presenter asset is still hypothetical.
- Resubmitting a remote avatar job after a timeout instead of resuming it.
- (No-avatar path) Generating filler visuals with no connection to the narration — every visual must reinforce the spoken point.

## When You Do Not Know How

If you encounter a generation technique, server behaviour, or prompting pattern you are unsure about:

1. **Read the server's own tool descriptions** and, for native apps, the app card (`skills/native/apps/<app>.md`) and live `command_list`.
2. **Search the web** for current best practices — models change frequently, and training data may be stale.
3. **Check `.agents/skills/`** for existing Layer 3 knowledge (model prompting technique, usable when an admitted MCP server or a local route offers that model).
4. **If none helps**, write a project-scoped skill at `projects/<project-name>/skills/<name>.md` documenting what you learned, with source URLs.
5. **Log it** in the decision log: `category: "capability_extension"`, `subject: "learned technique: <name>"`.

This matters most for avatar and lip-sync quality, voice and pronunciation behaviour, and video-generation prompting. Do not rely on stale knowledge. When in doubt, check first.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
