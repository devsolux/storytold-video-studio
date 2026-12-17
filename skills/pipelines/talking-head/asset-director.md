# Asset Director — Talking Head Pipeline

## When to Use

You have a scene plan and script. Your job is to produce the supporting files for a talking-head video: subtitles, cleaned speech where needed, background music, overlay graphics (cards, charts, lower thirds), B-roll, and the keyed speaker and background for green-screen footage. Every asset is a file under `projects/<id>/assets/…`, registered with its SHA-256 in `src/storytold_video/state/production_state.py`; FilmCraft assembles them at compose.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/asset_manifest.schema.json` | Artifact validation |
| Prior artifacts | Scene plan, Script | What assets to create |
| Tools | `subtitle_gen` | Subtitles |
| Tools | `music_library`, `pixabay_music`, `freesound_music`, `audio_energy` | Background music and its offset |
| Tools | `pexels_video`, `pixabay_video`, `image_selector` (optional) | B-roll and support images |
| Tools | `bg_remove`, `face_restore` (optional) | Mattes, face restoration |
| Native apps | VectorCraft (cards, charts, lower thirds), EffectCraft / AniCraft (animated plates, keying), SoundCraft (speech cleanup) — the stage's `native_apps` in the manifest | Overlay and audio files |

## Process

### Step 0: Hero Scene Sample (Mandatory)

Before batch asset generation:
1. Identify the hero scene (the visual peak of the video).
2. Make ONE sample asset for that scene (overlay card, caption look, or background).
3. Present it: "This is the visual direction for the most important scene. Does this match what you're imagining? I'll make the rest in this style."
4. Wait for approval before batch production.

This prevents the most expensive mistake: making 10+ assets in a direction the user doesn't like.

### Step 1: Generate Subtitles

Use the transcription data from the script stage to create an SRT with word-level timing. If the scene plan includes a `corrections` dict, pass it:
```
subtitle_gen.execute({
    "segments": <transcript_segments>,
    "corrections": {"cloud": "Claude"},
    "max_words_per_cue": 5,
    "output_path": "<project>/assets/subtitles/subtitles.srt"
})
```
This source-time file is for review and sync checks; the edit stage regenerates a programme-time file once the cut list is final. Caption styling is FilmCraft's at import; animated word-by-word captions are blocked natively unless the plan approved caption plates (EffectCraft/AniCraft, atelier).

### Step 2: Speech Audio

- Inspect the speech: `audio_probe` for format and channels; listen for hum, room tone and level jumps.
- Clean it only if needed: SoundCraft session with the footage audio, `audiosuite.process` (noise reduction, EQ, gentle compression), `bounce_mix` with `normalize` to a WAV (`assets/audio/speech_clean.wav`). These ids are card-documented; confirm them in the live `command_list`. If SoundCraft is not ready, say so; the footage audio stays as recorded.

### Step 3: Source Background Music

Only if the scene plan includes music, and only from the approved music plan:

1. **Local library** — `music_library` for tracks already on disk that match the mood.
2. **Search** — `pixabay_music` or `freesound_music` by mood and genre keywords from the scene plan.
3. **Generation** — only if the plan approved it: local `comfyui_music` or an admitted host MCP `music_generation` server (announce server, model, cost and sample vs batch first; `paid_mcp` approval if it costs money).
4. **Run `audio_energy`** on the chosen track to find the best start offset (skip quiet intros) and whether it needs looping.

Record the music path, offset, licence and looping need in the asset manifest. The edit carries the offset as `audio.music.source_in_seconds`; a bed that needs looping is extended in SoundCraft (`clip.loop`, `bounce_mix`) before planning, because the planner refuses `loop`.

### Step 4: Overlay Assets

For each overlay in the scene plan, make one file that FilmCraft can place on V2. Exchange files, never native ids.

| Scene plan overlay | Native app | Output |
|--------------------|-----------|--------|
| Key term, callout, quote, lower third | VectorCraft (`add_text`, `draw_shape`, `set_paint`, `export`) | PNG with transparency |
| Stat card, comparison | VectorCraft | PNG |
| Bar, line or pie chart, KPI grid | VectorCraft (`draw_shape`, `draw_path`, `add_text`, `export`) — `skills/creative/data-visualization.md` | PNG/SVG |
| Animated stat count, building diagram, animated lower third | EffectCraft (`set_property`, `add_keyframe`, `renderQueue.*`) or AniCraft (`file.export_video`) | MOV with alpha (read formats live) |
| Section title | FilmCraft `graphics.newText` at compose (no file) or a VectorCraft card | — / PNG |
| B-roll insert | `pexels_video`, `pixabay_video`, supplied footage, or an admitted host MCP `video_generation` server | MP4 |

The VectorCraft and EffectCraft ids are card-documented (`skills/native/apps/vectorcraft.md`, `effectcraft.md`); confirm them live. VectorCraft has no automatic syntax highlighting or chart engine: draw the bars and labels from the real numbers.

**Design rules:**
- Size cards for the target frame: a comparison needs about 900 px of width, charts about 500 px, stat cards about 300 px. In a 1080-wide vertical frame, show a comparison as two stat cards in sequence.
- Keep values short and exact ("$4.8B", "73%"); the data must match what the speaker actually says.
- Derive backgrounds, accents and text colours from the playbook or custom identity. Dark cards only when the footage or topic calls for it; a bright editorial talk can use light cards if contrast stays strong.
- One design system: same corner radius, type family and accent across every card. A lower-third template is made once and reused.

**Green-screen footage:** make the keyed speaker (EffectCraft Keylight, rendered with alpha; local `bg_remove` with `u2net_human_seg` when the screen is uneven) and its background (an EffectCraft animated loop or a supplied plate; not a flat solid colour). Look at frames with fast motion for fringing before accepting.

### Step 5: Build Asset Manifest

Document every file with path, type, producer and hash:

```json
{
  "subtitles": {"path": "assets/subtitles/subtitles.srt", "format": "srt", "word_count": 208},
  "music": {"path": "assets/audio/bg_music.mp3", "offset_seconds": 3.5, "needs_loop": true},
  "overlays": [
    {"overlay_id": "overlay_1", "type": "key_term", "path": "assets/overlays/overlay_1.png",
     "produced_by": "vectorcraft", "timestamp": 22.0, "duration": 4.0, "position": "lower_third"}
  ],
  "transcript_segments": "assets/audio/transcript.json"
}
```

### Step 6: Self-Evaluate

| Criterion | Question |
|-----------|----------|
| **Subtitles** | Do subtitles exist and match speech timing? |
| **Audio** | Is the speech clean enough, or was cleanup recorded as skipped? |
| **Music** | Does the track come from the approved music plan? Was `audio_energy` run for the offset? |
| **Overlays** | Does every overlay in the scene plan have a file on disk? |
| **Overlay content** | Is the data in overlays accurate to what the speaker actually says? |
| **Files** | Do all paths exist, and is each registered with its SHA-256? |

### Step 7: Submit

Validate the asset_manifest against the schema and persist via checkpoint.

### Mid-Production Fact Verification

If you encounter uncertainty during asset production:
- Use `web_search` to verify the visual accuracy of subjects (e.g. what does this building actually look like?)
- Use `web_search` to find reference images before generating illustrations
- Log verification in the decision log: `category="visual_accuracy_check"`

Visual accuracy matters. If the script mentions a specific place, person, or object, verify what it actually looks like before generating images. Don't rely on the AI model's training data — it may be wrong or outdated.

## When You Do Not Know How

If you encounter a generation technique, app behaviour, or prompting pattern you are unsure about:

1. **Read the app card** (`skills/native/apps/<app>.md`) and the live `command_list` before guessing a command or parameter.
2. **Search the web** for current best practices — models change frequently and training data may be stale.
3. **Check `.agents/skills/`** for existing Layer 3 knowledge (model prompting technique, usable when an admitted MCP server or a local route offers that model).
4. **If none helps**, write a project-scoped skill at `projects/<project-name>/skills/<name>.md` documenting what you learned, with source URLs.
5. **Log it** in the decision log: `category: "capability_extension"`, `subject: "learned technique: <name>"`.

Do not rely on stale knowledge. When in doubt, check first.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
