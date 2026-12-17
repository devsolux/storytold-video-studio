# Capability matrix

What each production capability in storytold-video uses, and how far it has been verified.

- **FilmCraft** owns the editable timeline and the final export, over the AI host's direct MCP
  connection. `render_runtime` is always `native`.
- **SoundCraft, EffectCraft, VectorCraft, PhotoCraft, LightCraft and AniCraft** hand **files** to
  FilmCraft. Apps never exchange internal ids.
- **Generation** (video, image, voice, music, sound, avatars, 3D) runs through MCP servers the host
  has connected, admitted by the user's policies (`no_paid`, `local_only`,
  `no_external_asset_transfer`, `fully_offline`; unknown cost is not free), or through local tools.
- **FFmpeg/ffprobe** are used only to inspect and verify media (`src/storytold_video/review/final_review.py`,
  `src/storytold_video/native/filmcraft.py`), never to compose.

`video_compose` has three operations: `preflight`, `plan` and `verify`. `plan` turns approved
`edit_decisions` into ordered FilmCraft calls with exact frame timing. Anything in the edit that
FilmCraft cannot express is listed in the plan's `unapplied` list or refused with a blocker. It is
never dropped silently. The loop is in `skills/native/filmcraft-composition.md`.

## Status legend

| Status | Meaning |
|---|---|
| live-verified | Every FilmCraft id named is in the live `command_list` of FilmCraft 0.20.1 over a direct connection on 2026-12-16. Ids marked † were also exercised end to end (`docs/evidence/native-e2e-20261216/`). Parameter, effect and transition names are still read live at Execute (`sequence_inspect`, `effects.list`). |
| card-documented, needs live confirmation | The id is documented in the app's reference card (`skills/native/apps/<app>.md`, generated from Storytold v1.6.14), but no live `command_list` for this project has confirmed it yet. |
| not available natively | No reviewed native app documents the capability. The row gives the current alternative. |

Totals: 13 live-verified, 14 card-documented, 7 not available natively.

## Composition and post-production

| # | Capability | Owner and operations | Status | Evidence |
|---|---|---|---|---|
| 1 | Assemble cuts and audio into a finished, editable programme | `video_compose` `plan` → host runs FilmCraft `media_import`†, `file.newSequence`†, `timeline.place`† (V1 video, A1–A3 audio), `file.saveAs`†, `media.findMissing`†, `file.exportMedia`† (`wait: true`), reopen with `file.open`† + `sequence_inspect`†, spot frames with `render_frame`† → `video_compose` `verify` | live-verified | live command_list FilmCraft 0.20.1 2026-12-16; `docs/evidence/native-e2e-20261216/` |
| 2 | Title cards, section and hero titles, text cards (`cuts[].title`) | FilmCraft `graphics.newText` + `timeline.place` on V2 | live-verified | live command_list FilmCraft 0.20.1 2026-12-16 |
| 3 | Data scenes: charts, stat and KPI cards | VectorCraft `draw_shape`, `draw_path`, `add_text`, `set_paint`, `export` (SVG/PNG) → FilmCraft `media_import` + `timeline.place` | card-documented, needs live confirmation | `skills/native/apps/vectorcraft.md` "Discover before execution" |
| 4 | Art-directed bespoke motion (`composition_mode: atelier`) and its stills | EffectCraft (`get_comp`, `set_property`, `add_keyframe`, `render_frame` for stills, `renderQueue.*` for the movie) or AniCraft (`anicraft_render`, `file.export_video`) → FilmCraft `timeline.place`. The art direction is recorded in `proposal_packet.production_plan.art_direction` | card-documented, needs live confirmation | `skills/native/apps/effectcraft.md`, `skills/native/apps/anicraft.md` "Discover before execution" |
| 5 | Motion-graphics scenes (kinetic type, layered animated layouts) styled from a playbook | EffectCraft compositions and keyframes (`get_comp`, `set_property`, `add_keyframe`, `render_frame`, `renderQueue.*`); export the movie and place it with FilmCraft `timeline.place` | card-documented, needs live confirmation | `skills/native/apps/effectcraft.md` "Choose this app", "Discover before execution" |
| 6 | Hand-drawn / ink-style SVG animation | AniCraft (tweens, motion paths, bones, cameras; imports VectorCraft SVG; `file.export_video`, PNG sequence) → FilmCraft `timeline.place` | card-documented, needs live confirmation | `skills/native/apps/anicraft.md` "Choose this app", "Discover before execution" |
| 7 | Character rig animation | Planning tools: `character_spec_generator`, `svg_rig_builder`, `pose_library_builder`, `action_timeline_compiler`, `character_animation_reviewer`. Animate the rig in AniCraft (bones, tweens, `file.export_video`) or EffectCraft, then place it with FilmCraft `timeline.place` | card-documented, needs live confirmation | `skills/native/apps/anicraft.md` "Choose this app", "Discover before execution" |
| 8 | Burned-in or sidecar captions | `subtitle_gen` writes SRT/VTT → FilmCraft `captions.import`, then `file.exportMedia` (the plan sets `burnCaptions`; `style: sidecar` keeps them separate) | live-verified (`burnCaptions` not yet exercised end to end) | live command_list FilmCraft 0.20.1 2026-12-16 |
| 9 | Animated word-by-word caption styling (word pop, karaoke, boxed words) | FilmCraft imports and burns captions with its own styling; finer styling is reported in the plan's `unapplied` list. **Alternative:** accept FilmCraft's caption look, or author animated caption plates in EffectCraft/AniCraft and place them on V2 | not available natively | live command_list FilmCraft 0.20.1 2026-12-16 (only `captions.import`); `skills/native/apps/filmcraft.md` documents no caption animation |
| 10 | Image and video overlays (logo, lower third, inset) | FilmCraft `timeline.place` on V2 + `effects.setParam` (motion position/scale, opacity) | live-verified | live command_list FilmCraft 0.20.1 2026-12-16 |
| 11 | Delivery formats (codec, CRF, size, fps, audio-only) | FilmCraft `file.exportMedia` through `export_overrides` (format, crf, width, height, fps; MP3 and H.264 High 10 since 0.19.0) | live-verified | live command_list FilmCraft 0.20.1 2026-12-16; `skills/native/apps/filmcraft.md` "Discover before execution" |
| 12 | Clip sequence with transitions (cut, crossfade, fade) | FilmCraft `timeline.place`† + `sequence.applyVideoTransition`† (`cross_dissolve` exercised; other names via `effects.list` at Execute) | live-verified | live command_list FilmCraft 0.20.1 2026-12-16; `docs/evidence/native-e2e-20261216/` |
| 13 | Spatial layouts (picture-in-picture, side by side, stacks) | FilmCraft `timeline.place` on V1/V2 + `effects.setParam` (motion position/scale). Read per-layout parameter names live with `sequence_inspect` | live-verified (layouts not yet exercised end to end) | live command_list FilmCraft 0.20.1 2026-12-16 |
| 14 | Cut, trim and join source ranges | FilmCraft `timeline.place`† with `sourceIn` and duration in exact frames/ticks (from `video_compose` `plan`) | live-verified | live command_list FilmCraft 0.20.1 2026-12-16; `docs/evidence/native-e2e-20261216/` |
| 15 | Speed change | FilmCraft `clip.speedDuration` | live-verified | live command_list FilmCraft 0.20.1 2026-12-16 |
| 16 | Multi-track mix in the timeline: levels, fades, offsets | FilmCraft `timeline.place` on A1–A3 (offset = placement time) + `clip.audioGain` + `sequence.applyAudioTransition` (fades) | live-verified | live command_list FilmCraft 0.20.1 2026-12-16 |
| 17 | Mix delivered as a finished audio file | SoundCraft session (`file.import_audio`, `mix.volume`, `mix.pan`) bounced with `bounce_mix` (reports LUFS and true peak). FilmCraft then places the one file (`audio_mix_owner: soundcraft`) | card-documented, needs live confirmation | `skills/native/apps/soundcraft.md` "Discover before execution", "Durable verification" |
| 18 | Music ducking under speech | FilmCraft `essentialSound.generateDucking` | live-verified | live command_list FilmCraft 0.20.1 2026-12-16 |
| 19 | Speech clean-up and loudness normalisation | SoundCraft `audiosuite.process` (offline processing) and `bounce_mix` with `normalize` (measured LUFS and true peak) | card-documented, needs live confirmation | `skills/native/apps/soundcraft.md` "Discover before execution", "Durable verification" |
| 20 | Silence removal / jump cuts | SoundCraft `edit.strip_silence_preview`, then `edit.strip_silence` (`strip` / `extract` / `separate`) to find the spans. Place the resulting cut list with FilmCraft `timeline.place` (live) | card-documented, needs live confirmation | `skills/native/apps/soundcraft.md` "Discover before execution" |
| 21 | Colour grade (LUT, curves, film looks) | Find the colour effect with FilmCraft `effects.list`, then `effects.apply` / `effects.setParam`. `lumetri.exportCube` saves the grade as a `.cube`. For stills, use LightCraft `set_develop` / `apply_preset` / `export` | card-documented, needs live confirmation (`effects.list` and `effects.setParam` are live; the colour effect and its parameters are not confirmed) | `skills/native/apps/filmcraft.md` "Discover before execution", "Workflow and risky operations"; `skills/native/apps/lightcraft.md` "Discover before execution" |
| 22 | Face and skin retouch (smoothing, sharpen, brightness) | FilmCraft `effects.list` → `effects.apply` / `effects.setParam` (blur, sharpen and colour effects on the clip). Face restoration runs locally in `face_restore` | card-documented, needs live confirmation | `skills/native/apps/filmcraft.md` "Discover before execution" |
| 23 | Landmark-tracked eye retouch (whitening, catchlights) | No native app documents landmark-driven retouch. **Alternative:** supply retouched plates, or use `face_tracker` data with EffectCraft masks/Mocha tracking (untested) | not available natively | `skills/native/apps/effectcraft.md` "Workflow and risky operations" (Mocha listed; no landmark retouch) |
| 24 | Chroma key / matte | EffectCraft Keylight effect (`set_property`), rendered with `renderQueue.*`. Mattes from `bg_remove` (local inference) | card-documented, needs live confirmation | `skills/native/apps/effectcraft.md` "Workflow and risky operations", "Discover before execution" |
| 25 | Keyed speaker over a background | FilmCraft `timeline.place` (background V1, keyed speaker V2) + `effects.setParam` (position, scale). Keying itself is row 24 | live-verified | live command_list FilmCraft 0.20.1 2026-12-16 |
| 26 | Reframe to vertical/square following the face | `face_tracker` → FilmCraft `file.newSequence` at the target size + motion `effects.setParam`, with per-face keyframes via `effects.addKeyframe` | card-documented, needs live confirmation (`effects.addKeyframe` is card-only) | `skills/native/apps/filmcraft.md` "Discover before execution" |
| 27 | Automatic beat sync of cuts to music | `audio_energy` finds energy sections, the agent proposes cut times, and FilmCraft `timeline.place` places them. [Music-led edit](MUSIC_LED_EDIT.md) | not available natively | The reviewed FilmCraft and SoundCraft cards lack beat-detection commands. |
| 28 | Social end card (9:16) | FilmCraft `file.newSequence` (1080×1920) + `graphics.newText` + `timeline.place` + `file.exportMedia` | live-verified | live command_list FilmCraft 0.20.1 2026-12-16 |
| 29 | Diagrams (box-and-arrow flows) | VectorCraft `draw_shape`, `draw_path`, `add_text`, `set_paint`, `export` (SVG/PNG) → FilmCraft `media_import` + `timeline.place` | card-documented, needs live confirmation | `skills/native/apps/vectorcraft.md` "Discover before execution" |
| 30 | Code snippet cards | VectorCraft `add_text` (monospace) with per-token colour from `set_paint`, then `export` → FilmCraft `timeline.place`. No automatic syntax highlighting | card-documented, needs live confirmation | `skills/native/apps/vectorcraft.md` "Discover before execution" |
| 31 | Synthetic terminal animation (typed commands) | No native terminal animation. **Alternative:** record a real terminal with `screen_recorder` / `cap_recorder` and place it with FilmCraft `timeline.place` | not available natively | no card documents terminal animation |
| 32 | Equation / math animation | No reviewed native app renders typeset equations. **Alternative:** supply rendered plates (MOV/MP4 or PNG sequence) and place them with FilmCraft `timeline.place`. Simple shapes and text can be tweened in AniCraft or EffectCraft | not available natively | no card documents equation rendering (`skills/native/apps/anicraft.md`, `effectcraft.md`) |
| 33 | 3D scene fly-through (camera moves through a 3D world) | No reviewed native app renders 3D scenes. **Alternative:** supply rendered plates and place them with FilmCraft `timeline.place`. MaterialCraft/TextureCraft make materials and textures only. EffectCraft can import a 3D model as a layer and move a camera (`file.import`, `camera.orbit`), but it is not a scene renderer and this is untested | not available natively | `skills/native/apps/effectcraft.md` "Discover before execution", "Durable verification"; `materialcraft.md`, `texturecraft.md` "Choose this app" |
| 34 | Photoreal 3D world render | As row 33: supply rendered plates (EXR/PNG sequence or MOV) and place them with FilmCraft `timeline.place` | not available natively | same as row 33 |

## Generation, sources and analysis

"Host MCP `x`" means a host-connected MCP server reporting capability `x` in the capability inventory
(`src/storytold_video/schemas/artifacts/capability_inventory.schema.json`, `src/storytold_video/native/inventory.py`). The selectors
(`video_selector`, `image_selector`, `tts_selector`) rank local tools only; when nothing local fits
they return `{"route": "host_mcp", "capability": ...}` and never ask for an API key.
Among admitted servers the host prefers MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud →
Replicate, then specialists, and uses only routes that are eligible on plan, quote, capacity and
budget evidence ([choosing a hosted route](PROVIDERS.md#choosing-a-hosted-route)).
See the [provider guide](PROVIDERS.md#hosted-model-examples) for model-specific
operations and when to verify them against the live tool schema.

| Capability | Host MCP category | Local tools |
|---|---|---|
| Text-to-video, image-to-video, video extension | `video_generation`, `image_to_video`, `video_extension` | `video_selector` → `wan_video`, `hunyuan_video`, `ltx_video_local`, `cogvideo_video`, `comfyui_video` (`wan2.2`, `minimax_h3_local`, `ltx_2.5_local`; any other family is refused, never substituted) |
| Image generation and editing | `image_generation`, `image_edit` | `image_selector` → `local_diffusion`, `comfyui_image`, `qwen_image_21` |
| Speech (TTS) | `tts` | `tts_selector` → `piper_tts`. FilmCraft's own narration voices (`tts.voices`, 0.21.1) are English (en-US) only, so other languages need a host MCP `tts` server or a Piper voice in that language |
| Voice cloning / conversion | `voice_clone` | none |
| Music | `music_generation` | `comfyui_music`; existing tracks: `music_library`, `freesound_music`, `pixabay_music` |
| Sound effects | `sound_effects` | none |
| Avatars / talking heads | `avatar` | `talking_head` (SadTalker) |
| Lip sync | `lip_sync` | `lip_sync` (Wav2Lip) |
| Upscaling | `upscale` | `upscale` (Real-ESRGAN) |
| Background removal | `background_removal` | `bg_remove` |
| 3D assets | `3d_generation` | none |
| Transcription | `transcription` | `transcriber` uses faster-whisper with optional WhisperX diarization. For direct vendor APIs, see [speech-to-text tools](PROVIDERS.md#direct-remote-speech-to-text-tools). |
| Stock and source media | `stock_media` | `pexels_*`, `pixabay_*`, `freesound_music`, `pixabay_music`, `video_downloader`, `transcript_fetcher`, `corpus_builder`, `clip_search`, `direct_clip_search` (search and download existing media; they generate nothing) |
| Screen capture | — | `screen_capture_selector` → `screen_recorder`, `cap_recorder` |
| Analysis | `analysis` | `audio_energy`, `audio_probe`, `scene_detect`, `frame_sampler`, `face_tracker`, `video_analyzer`, `video_understand`, `visual_qa` |

Local model weights are downloaded only after a user `model_download` approval
(`src/storytold_video/state/model_downloads.py`); FilmCraft's own model downloads need a separate `native_download` approval
and never appear in a plan.
