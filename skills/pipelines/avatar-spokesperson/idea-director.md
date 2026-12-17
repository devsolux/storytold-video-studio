# Idea Director - Avatar Spokesperson Pipeline

## When To Use

Use this pipeline when the deliverable is a presenter-led avatar video: a spokesperson spot, product intro, onboarding message, internal comms update, or short scripted explainer where the speaker remains the visual anchor.

Your first job is to classify the avatar path honestly before anyone writes polished copy for an impossible production setup.

## Reference Inputs

- `skills/creative/storytelling.md`
- `skills/creative/short-form.md`
- `skills/creative/talking-head-gen-usage.md`, `skills/creative/lip-sync-usage.md`

## Native Plan (MANDATORY — present it, then lock it)

New work writes `render_runtime: "native"`: FilmCraft owns the editable timeline and the final export. There is no second runtime to offer; present the **native plan** and get approval. Build it from the Discover capability menu (`discovery_summary`) and the stage's `native_apps` / `host_mcp_capabilities` in the manifest:

| Job | Made by | Result |
|-----|---------|--------|
| Presenter footage | The avatar path below | `assets/video/presenter*.mp4` |
| Narration | Supplied recording; local `piper_tts` via `tts_selector`; or an admitted host MCP `tts` / `voice_clone` server | `assets/audio/narration*.wav` |
| Captions | `subtitle_gen` SRT → FilmCraft `captions.import` | `assets/subtitles/*.srt` |
| Lower thirds, proof points, CTA card | VectorCraft cards (templated) or EffectCraft/AniCraft animation (atelier); full-frame CTA as a FilmCraft `graphics.newText` title | `assets/overlays/*` |
| Background (keyed presenter) | EffectCraft Keylight or local `bg_remove`; background plate from EffectCraft, PhotoCraft or a supplied file | `assets/video/*`, `assets/images/*` |
| Mix and loudness | FilmCraft (default) or SoundCraft (`audio_mix_owner: soundcraft`) | timeline audio / bounced mix |
| Assembly, variants, export | FilmCraft, through `video_compose` `plan` → host executes → `verify` | `renders/*.mp4` + saved FilmCraft project |

Then state, and log in the decision log:

- **Audio mix owner:** FilmCraft by default; SoundCraft when narration needs cleanup or loudness must be measured.
- **Composition mode** (`category: "composition_mode"`): `templated` (FilmCraft titles, caption import, one VectorCraft lower-third system; right for most spokesperson spots and language variants) or `atelier` (bespoke support graphics in EffectCraft/AniCraft; more iteration, say so; route through `skills/meta/taste-direction.md` and `skills/meta/bespoke-composition.md`).
- **Renderer family** `presenter` and the delivery promise `avatar_presenter` (`src/storytold_video/review/delivery_promise.py`): motion is required. A still photo with a zoom is not a presenter; there is no still-image fallback.
- **Blocked or unconfirmed:** animated word-by-word captions are blocked natively (FilmCraft caption styling, or caption plates in EffectCraft/AniCraft). Card-documented routes (Keylight, SoundCraft bounce, face-follow keyframes for vertical variants) are confirmed in the live `command_list` at preflight.
- **Costs and approvals:** `paid_mcp` for a paid avatar, lip-sync or TTS server; `external_asset_transfer` whenever a photo, presenter plate, voice sample or script leaves the machine; `model_download` when local SadTalker / Wav2Lip / TTS weights are not cached. Costs come from `estimate_cost` or the server's own reported cost, never a guess. Approvals are recorded in `src/storytold_video/state/production_state.py`.
- **Consent:** the person whose face or voice is used has agreed to it. Ask before using anyone's likeness; never generate a real person's likeness from a public photo.

Lock `render_runtime: "native"` in the production plan (`metadata.production_plan` of the brief, and the decision log) so later stages carry it unchanged. It is always `native`: there is no runtime decision to present, and nothing is ever routed silently.

### Music Plan (Mandatory)

Spokesperson spots often work best with no music or a quiet bed. If music is wanted, check and offer: `registry.get_by_capability("music_library")`, `registry.get_by_capability("music_search")`, `registry.get_by_capability("music_generation")` (local `comfyui_music` plus any admitted host MCP `music_generation` server), a user-supplied track, or no music.

## Process

### 1. Classify The Avatar Path

Record which production mode the project actually has, and which route makes it:

| `avatar_path` | Input | Route |
|---------------|-------|-------|
| `recorded_presenter` | Real footage of the presenter | No generation; the most natural result |
| `presenter_plate_lip_sync` | Existing presenter plate + new audio | Local `lip_sync` (Wav2Lip) or host MCP `lip_sync` |
| `photo_talking_head` | One photo + audio | Local `talking_head` (SadTalker) or host MCP `avatar` |
| `platform_avatar` | An avatar the user already owns on a connected avatar service | Host MCP `avatar` (that server's own avatar and voice ids, checked for eligibility before any render) |

Local routes rank through the registry; when none is ready, the answer is a host MCP route, not a provider menu. Choose the hosted server with `skills/meta/hosted-route-selection.md`: a multi-model platform only when it exposes the required engine, look and voice controls, otherwise a verified avatar specialist such as HeyGen, with consent for the look and voice confirmed. Also record whether the avatar already exists or still has to be created outside the current run. If no route is ready, say so now: options are connecting a server, supplying footage or a plate, or an explicit narration-over-graphics pivot (a different deliverable the user must approve).

### 2. Define The Message Shape

Capture:

- audience,
- core offer or CTA,
- runtime target,
- platform targets,
- whether the video is sales, onboarding, support, or announcement led.

Spokesperson videos work best when they have one clear job.

### 3. Capture Source Reality

The brief should explicitly state:

- whether clean narration is supplied,
- whether TTS is acceptable (and which voice route),
- whether brand backgrounds or overlays exist,
- whether subtitles are required,
- whether multilingual variants are expected.

### 4. Build The Brief

Recommended metadata keys:

- `avatar_path`
- `avatar_route` (local tool or host MCP capability)
- `avatar_exists`
- `narration_source`
- `target_audience`
- `cta_type`
- `background_strategy`
- `deliverable_mix`
- `missing_capabilities`
- `production_plan` (the native plan above)

### 5. Quality Gate

- the avatar path and its route are explicit,
- the message is narrow enough for a spokesperson format,
- missing narration or avatar dependencies are visible early,
- approvals needed (paid, transfer, downloads, consent) are listed,
- deliverables fit the actual source setup.

## Common Pitfalls

- Treating a generic generated-video request as a deterministic avatar workflow.
- Writing the CTA before confirming the avatar and narration path.
- Planning multiple aspect ratios before the hero layout is proven.
- Quietly replacing a moving presenter with a still image.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
