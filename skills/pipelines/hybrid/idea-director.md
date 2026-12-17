# Idea Director - Hybrid Pipeline

## When To Use

Use this pipeline when the project combines real source media with support visuals: interviews plus diagrams, footage plus overlays, screen recording plus branded graphics, or source-led edits with generated inserts.

Hybrid is not a catch-all. Your first job is to define what stays primary.

## Native Plan (MANDATORY — present it before locking the brief)

New work is `render_runtime: "native"`: FilmCraft owns the editable timeline and the final export, and every other native app, admitted host MCP server or local tool hands it a **file**. There is no second runtime to choose (docs/AGENT_GUIDE.md → "Composition Runtime Is Native (HARD RULE)").

1. **Discover first.** Record the capability inventory, run the discovery summary and pipeline coverage (docs/AGENT_GUIDE.md → "Discover — Mandatory Preflight"), and read each stage's `native_apps` / `host_mcp_capabilities` in `src/storytold_video/resources/pipelines/hybrid.yaml`. FilmCraft must be eligible (`native_app_status`). A fix is a proposal the user approves — never install, register or launch on your own.
2. **Present the plan as a table** — who produces each file, and that FilmCraft assembles and exports. Keep only the rows the project needs:

   | Layer | Produced by | Handed to FilmCraft as |
   |-------|-------------|------------------------|
   | Anchor footage | user-supplied, or `video_downloader` for sources the user has rights to | MP4/MOV on V1 |
   | Diagrams, stat cards, code cards | VectorCraft (`draw_shape`, `draw_path`, `add_text`, `set_paint`, `export`) | PNG on V2 |
   | Motion callouts, animated plates | EffectCraft renders (atelier) or FilmCraft `graphics.newText` (templated) | MOV/MP4 on V2, or a native title |
   | Generated inserts | `video_selector` / `image_selector` (local), else host MCP `video_generation`, `image_to_video`, `image_generation` | MP4 / PNG |
   | Stock inserts | `pexels_video`, `pixabay_video`, `pexels_image`, `pixabay_image` | MP4 / JPG |
   | Still colour / retouch | LightCraft (`set_develop`, `export`), PhotoCraft | PNG / JPG |
   | Narration | `tts_selector` (local `piper_tts`) or host MCP `tts` | WAV on A1–A3 |
   | Captions | `transcriber` → `subtitle_gen` | SRT/VTT → FilmCraft `captions.import` |
   | Mix | FilmCraft (`clip.audioGain`, fades, `essentialSound.generateDucking`) or SoundCraft (`bounce_mix`, `audio_mix_owner: soundcraft`) | one mix file when SoundCraft owns it |

3. **Lock and log the choices** (one `decision_log` entry each):
   - `render_runtime: "native"` in `brief.metadata.render_runtime`; the edit carries it unchanged.
   - `renderer_family` (`renderer_family_selection`) follows the anchor: `presenter` for talking heads, `screen-demo` for screen recordings, `documentary` for b-roll, `explainer-data` for narration-led graphics. `video_compose` `plan` refuses an edit without one.
   - `composition_mode` (`composition_mode`): `templated` (FilmCraft titles, standard transitions, caption import — right for variants and fast turnarounds) or `atelier` (bespoke support art from EffectCraft, VectorCraft, PhotoCraft/LightCraft or admitted MCP generation, routed through `skills/meta/taste-direction.md` and `skills/meta/bespoke-composition.md`; it costs more iteration — say so).
   - the audio mix owner (FilmCraft or SoundCraft), and a `delivery_promise` with `promise_type: "hybrid"` in `brief.metadata`.
4. **Music plan.** Check `registry.get_by_capability("music_library")` (tracks in `music_library/`), `registry.get_by_capability("music_search")` (royalty-free search) and `registry.get_by_capability("music_generation")` (local `comfyui_music`) plus host MCP `music_generation`. Offer those, a user-supplied track, or no music; log `music_source`.
5. **Costs and approvals.** Before any paid call name the admitted server, model, reason and sample-vs-batch; costs come from the registry, `estimate_cost` or the server's own report, and unknown cost is never free. List the approvals the plan needs — `paid_mcp`, `external_asset_transfer` (user footage sent to a remote server), `model_download` (uncached local weights) — recorded in `src/storytold_video/state/production_state.py`.
6. **Blocked items, stated plainly.** Animated word-by-word captions, equation animation and 3D scene renders have no native equivalent: offer FilmCraft caption styling or supplied rendered plates instead. Never fake a motion insert with a still.

## Reference Inputs

- `skills/creative/storytelling.md`
- `skills/creative/video-editing.md`

## Process

### 1. Choose The Anchor Medium

Pick the storytelling anchor:

- `talking_head`
- `broll_footage`
- `screen_recording`
- `still_sequence`
- `narration_led_graphics`

### 2. Define Support Layers

Possible support layers:

- subtitles,
- diagrams,
- code visuals (VectorCraft code cards; tokens are coloured by hand — there is no automatic syntax highlighting),
- stat cards,
- generated inserts,
- narration,
- music.

Each support layer should solve a specific problem, not just decorate the timeline.

### 3. Decide The Deliverable Mix

Common outputs:

- hero cut,
- vertical cutdown,
- square cutdown,
- chaptered version,
- ad variant.

Each output becomes its own FilmCraft sequence and export at compose; plan the media profile per output (`youtube_landscape`, `youtube_shorts`, `instagram_reels`, `tiktok`, `instagram_feed`).

### 4. Build The Brief

Recommended metadata keys:

- `anchor_medium`
- `source_inventory`
- `support_layers`
- `deliverable_mix`
- `render_runtime`, `renderer_family`, `composition_mode`, `audio_mix_owner`
- `native_plan` (the table above)
- `music_plan`
- `approvals_needed`
- `missing_capabilities`
- `fallback_policy`

### 5. Quality Gate

- the anchor medium is explicit,
- support layers are justified,
- every support layer names the app, admitted MCP capability or local tool that produces its file,
- the deliverable mix fits the source inventory,
- missing and blocked capabilities are surfaced early.

## Common Pitfalls

- Calling everything hybrid without defining a primary medium.
- Planning support layers before understanding the source.
- Treating optional generated inserts as guaranteed.
- Promising a support layer that no connected app, admitted server or local tool can produce.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
