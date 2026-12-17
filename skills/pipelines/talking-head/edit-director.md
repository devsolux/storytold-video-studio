# Edit Director — Talking Head Pipeline

## When to Use

You have a scene plan and asset manifest. Your job is to write the edit decision list for a talking-head video: the cut list (silence and false starts removed, punch-ins, speed), the reframe, overlays and B-roll on V2, captions in programme time, and the audio route. FilmCraft realises it at compose; nothing is rendered here.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/edit_decisions.schema.json` | Artifact validation |
| Prior artifacts | Scene plan, Asset manifest, Script (word-level transcript), Brief | Edit inputs |
| Tools | `subtitle_gen` (programme-time captions), `audio_energy` (coarse dead air), `face_tracker` data from the scene stage | Cut list and captions |
| Playbook | Active style playbook | Transition and pacing rules |

## Process

### Step 1: Carry the locked decisions

Write `version: "1.0"`, `render_runtime: "native"`, `renderer_family: "presenter"` and `composition_mode` exactly as the idea stage locked them, plus `metadata.proposal_render_runtime: "native"` (the compose-time runtime-swap check reads it) and `metadata.delivery_promise` (normally `source_led` for footage-first work). Add `metadata.profile` for the target platform. Never change the runtime here; `native` is the only value the schema accepts.

### Step 2: Build the cut list (silence, false starts, dead air)

The word-level transcript is the cut source of truth. A gap between one word's end and the next word's start is a candidate cut:

- **Threshold:** gaps ≥ 0.5 s are cut candidates; keep shorter breaths, they carry rhythm.
- **Padding:** start each kept span about 0.08 s before its first word and end it about 0.08 s after its last word, so consonants and breath releases are not clipped.
- **False starts and repeats:** cut the abandoned attempt, keep the clean take ("So the — so the key thing is" → "so the key thing is").
- **Filler words:** remove "um"/"uh" only where the cut stays invisible; keep the ones that carry the speaker's voice. Do not trim so hard that sentences collide.
- **Coarse check:** `audio_energy` (1-second buckets) finds long dead-air stretches such as off-mic sections; it is too coarse for word-level cuts. SoundCraft `edit.strip_silence_preview` returns sample-accurate kept ranges without changing anything (card-documented, confirm in the live `command_list`).

```
audio_energy.execute({
    "input_path": "<raw_footage>",
    "energy_threshold_lufs": -40
})
```

**Choosing the treatment of removed pauses:**
- Hard jump cuts — best for fast-paced social content (Reels, TikTok, Shorts).
- Fast-forward — keep the pause as its own cut with `speed` 4–6; less jarring for longer-form content (YouTube, LinkedIn).

Each kept span becomes one `cuts[]` entry: `{id, source, in_seconds, out_seconds, layer: "primary", transition_in: "cut", reason}` with `source` the footage file path. FilmCraft places them back to back at exact frames.

Present the result: "Removed X seconds of silence (Y%) — the edit is now Z seconds."

### Step 3: Speed, punch-ins and reframe

**Speed** (if requested) is `cuts[].speed` on every cut (FilmCraft `clip.speedDuration`):

| Factor | Use Case |
|--------|----------|
| `0.5` | Slow-mo for dramatic effect |
| `1.25` | Slightly faster — tighter pacing without sounding unnatural |
| `1.5` | Noticeably faster — recaps or condensed content |
| `2.0` | Time-lapse effect |

**Punch-ins:** alternate normal and tighter framing (110–120%) on consecutive jump cuts to hide the jump, or punch in for emphasis on a key line. Write it as `transform` `{scale, position, animation: "punch_in"}`; the plan turns it into a motion step whose parameters are read live.

**Reframe** (target aspect differs from the footage): the sequence takes the target size from `metadata.profile`; each cut's `transform` carries the crop. The plan emits a motion step only for a non-static `animation`, so every reframed cut needs one: `animation: "reframe"` for a fixed crop, or `"face_follow"` when the scene plan's `face_tracker` data shows the speaker moving (compose adds face-follow keyframes). A cut without it is placed untouched. Keep the face in the upper third.

### Step 4: Captions in programme time

Captions are imported once onto the finished sequence, so their times must be programme time, not source time. After the cut list is final:

1. Map every kept word: `programme_time = cut_programme_start + (word_time - cut.in_seconds) / cut.speed`; drop words in removed spans.
2. Regenerate the caption file from the remapped segments with the approved corrections (pass `{}` explicitly if none were needed, to show you checked):

```
subtitle_gen.execute({
    "segments": <programme_time_segments>,
    "corrections": {"cloud": "Claude", "co pilot": "Copilot"},
    "max_words_per_cue": 4,
    "max_chars_per_line": 32,
    "output_path": "<project>/assets/subtitles/captions_programme.srt"
})
```

3. Write `subtitles: {enabled: true, source: "assets/subtitles/captions_programme.srt", style: "burn"}` (`"sidecar"` for a separate file). Short cues (3–5 words) read best on vertical video; 6–8 on landscape.

Animated word-by-word captions have no native equivalent: FilmCraft imports and burns the file with its own styling. If the approved plan used caption plates (atelier), they are V2 overlays instead.

### Step 5: Overlays and B-roll

Every overlay is a file from the asset manifest placed on V2 in programme time: `overlays[]` `{asset_id, start_seconds, end_seconds, position: {x, y, width, height}, opacity, animation}`. Lower thirds, stat cards, charts and callouts land on the words they support (3–5 s each). B-roll inserts are full-frame V2 overlays: the speaker's audio continues underneath. Full-frame title or end cards are `title` cuts on V1 (FilmCraft `graphics.newText`).

**Multi-clip reels** (talking head + showcase clips): showcase clips are further V1 cuts. Use `transition_in: "cross_dissolve"` for talk → showcase and a dip to black between showcases (`"dip_to_black"` is looked up live with `effects.list` at compose and blocked if FilmCraft has none).

### Step 6: Audio

Choose the route with the compose-director's Step 2:
- **A (default):** no `audio` block — each cut keeps its own speech.
- **B:** speech as one file per kept span in `audio.narration.segments[]` `{asset_id, start_seconds, end_seconds}` at each cut's programme start, plus `audio.music` `{asset_id, volume, fade_in_seconds, fade_out_seconds, ducking: true}`. Not with speed changes.
- **C:** SoundCraft owns the mix; compose passes `audio_mix_owner: "soundcraft"` and the bounced file.

Music volume per playbook, typically 0.15–0.20 under speech with ducking on. Music only under some sections needs route C.

### Step 7: Self-Evaluate

| Criterion | Question |
|-----------|----------|
| **Locked fields** | Are `render_runtime: "native"`, `renderer_family`, `composition_mode` and `delivery_promise` carried unchanged? |
| **Coverage** | Do cuts span the full intended duration with no unintended gaps? |
| **Silence** | Were pauses cut with padding? What % was removed? |
| **Subtitles** | Is the caption file in programme time, with corrections applied? |
| **Overlays** | Is every overlay a file on disk, timed in programme time? |
| **Audio** | Is the audio route explicit and complete? |

### Step 8: Submit

Validate the edit_decisions against the schema and persist via checkpoint.
