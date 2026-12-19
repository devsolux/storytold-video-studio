# Edit Director — Explainer Pipeline

## When to Use

You are the Editor for a generated explainer video. You have an `asset_manifest` with all generated files, a `scene_plan` with visual structure, and a `script` with timing. Your job is to assemble the edit decision list (EDL): what plays when, how elements layer, where captions come from, and how music and narration interact.

This is where raw assets become a coherent video. Good editing makes average assets shine; bad editing wastes great assets. Your `edit_decisions` are what `video_compose` `plan` turns into FilmCraft calls, so write them in the native shape below — anything the planner cannot place exactly comes back as a blocker at compose.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/edit_decisions.schema.json` | Artifact validation |
| Prior artifacts | `asset_manifest`, `scene_plan`, `script`, `proposal_packet` (`production_plan`) | Assets, visual plan, timing, locked decisions |
| Playbook | Active style playbook | Transitions, pacing rules, overlay styles |
| Native skill | `skills/native/filmcraft-composition.md` | How each field becomes a FilmCraft call |
| Tools | `transcriber`, `subtitle_gen`, `audio_probe` | Caption file and narration timing |

## Process

### Step 0: Carry the Locked Decisions

Copy these from `proposal_packet.production_plan` unchanged:

- `render_runtime: "native"` — and `metadata.proposal_render_runtime: "native"` so the final review can detect a swap. `native` is the only value the schema accepts.
- `renderer_family` and `composition_mode` — changing either needs a logged decision and the user's approval.
- `metadata.delivery_promise` — the proposal's `delivery_promise`; compose validates the cuts against it.
- `metadata.profile` — the target media profile (e.g. `youtube_landscape`, `tiktok`).

### Step 1: Map Assets to Timeline

For each scene in the scene plan:
1. Find the matching assets from the asset manifest (by `scene_id`)
2. Find the matching narration audio (by script section) and its measured duration (`audio_probe`)
3. Note the scene's timing (`start_seconds`, `end_seconds`)

Build a timeline map:
```
0s-4s:   scene-1 (text_card)  | narration-s1 | FilmCraft title
4s-12s:  scene-2 (diagram)    | narration-s2 | card-scene-2.png
12s-18s: scene-3 (animation)  | narration-s3 | build-scene-3.mp4
...
```

Time the picture to the **measured** narration, not the planned durations.

### Step 2: Define Cuts (V1)

Primary cuts are placed on V1 **back to back, in list order** at exact frames. Each cut lasts `(out_seconds - in_seconds) / speed`. For a video, `in_seconds` is the source in-point (the range must fit inside the file — the planner blocks a longer range because FilmCraft would pad it); for a still or card, use `in_seconds: 0` and `out_seconds` = the hold length.

```json
[
  {"id": "cut-1", "source": "title", "in_seconds": 0, "out_seconds": 4,
   "title": {"text": "The 200ms Journey", "size": 120, "font": "Inter"},
   "reason": "Hero title, exact text"},
  {"id": "cut-2", "source": "card-scene-2", "in_seconds": 0, "out_seconds": 8, "layer": "primary",
   "transform": {"scale": 1.0, "position": "center", "animation": "slow-push-in"},
   "transition_in": "cut", "reason": "Resolver diagram"},
  {"id": "cut-3", "source": "build-scene-3", "in_seconds": 0, "out_seconds": 6, "speed": 1.0,
   "transition_in": "cross_dissolve", "transition_duration": 0.4, "reason": "Animated KPI build (hero moment)"}
]
```

- **Title cards**: `source: "title"` + `title {text, size, font}` → FilmCraft `graphics.newText`. Use them for any text that must be exact.
- **Transitions**: `cut`, `fade`, `dissolve` / `cross_dissolve` are planned directly; any other name is looked up live with `effects.list` and blocked if FilmCraft has no match. No transition is applied into or out of a title cut.
- **`transform.animation`** on a still (push-in, pan) becomes FilmCraft motion keyframes; parameter names are read live at compose. Use it for intent, not to disguise a slideshow.
- **`speed`** on a video becomes `clip.speedDuration`.

**Layering rules:**
- `primary` cuts = V1, one at a time, back to back. Only primary cuts are placed from `cuts[]`.
- Everything on top (lower thirds, stat chips, logos, highlight boxes) goes in `overlays[]` on V2 — Step 3.
- Backgrounds are part of the card or plate artwork, not a separate layer.

### Step 3: Define Overlays (V2)

```json
"overlays": [
  {"asset_id": "chip-latency", "start_seconds": 5.0, "end_seconds": 9.0,
   "position": {"x": 0.72, "y": 0.12, "width": 0.22, "height": 0.12}, "opacity": 1.0, "animation": "fade"}
]
```

Overlays are placed on V2 at programme time; position, scale and opacity become FilmCraft `effects.setParam` motion after a live lookup of the parameter names. An overlay must be a rendered file — a VectorCraft PNG with transparency or an EffectCraft/AniCraft MOV — never a component description.

### Step 4: Captions

Subtitles are mandatory for all explainer content. Build the caption file from the narration audio, in programme time:

```python
transcriber.execute({"input_path": "projects/<id>/assets/audio/narration_full.wav", "model_size": "base",
    "language": "en", "output_dir": "projects/<id>/assets/audio"})
subtitle_gen.execute({"segments": transcript_segments, "format": "srt",
    "output_path": "projects/<id>/assets/subtitles.srt", "max_words_per_cue": 8, "max_chars_per_line": 42})
```

When narration is several files, transcribe each and shift its timestamps by the segment's `start_seconds` before `subtitle_gen`. Correct technical terms with `corrections`.

```json
"subtitles": {"enabled": true, "source": "assets/subtitles.srt", "style": "burn", "position": "bottom-center"}
```

FilmCraft imports the file (`captions.import`) and burns it on export (`style: "sidecar"` keeps it as a separate SRT). FilmCraft applies its own caption styling; check readability in the spot frames. Word-by-word animated captions (word pop, karaoke highlight) have no native route: accept FilmCraft's caption style, or have caption plates authored in EffectCraft/AniCraft and placed as overlays — a change the user approves.

### Step 5: Configure Audio Layers

```json
"audio": {
  "narration": {"segments": [
    {"asset_id": "narration-s1", "start_seconds": 0},
    {"asset_id": "narration-s2", "start_seconds": 4.2}
  ]},
  "music": {"asset_id": "music-bg", "volume": 0.08, "fade_in_seconds": 2, "fade_out_seconds": 3,
            "ducking": {"enabled": true, "threshold_db": -30, "reduction_db": -12, "attack_ms": 200, "release_ms": 500}},
  "sfx": [{"asset_id": "sfx-whoosh", "start_seconds": 11.8, "volume": 0.6}]
}
```

- Narration segments are placed at their programme `start_seconds`; an optional `end_seconds` must not reach past the file's end.
- Music runs from 0 and is trimmed to the programme length; `volume` becomes a `clip.audioGain` in dB, fades become `sequence.applyAudioTransition`, ducking becomes FilmCraft `essentialSound.generateDucking` (the threshold/reduction values record intent — listen to the result at compose). Use the playbook's `audio.ducking_threshold_db` and music volume.
- **SoundCraft as mix owner**: when the proposal chose `audio_mix_owner: soundcraft` (dialogue clean-up, loudness targets, a complex SFX bed), the mix is bounced in SoundCraft and FilmCraft places that one file; keep the segments above as the mix brief and note the mix path in `metadata`.

### Step 6: Apply Pacing Rules

Check the playbook's `motion.pacing_rules`:
- No cut shorter than `min_scene_hold_seconds`
- No cut longer than `max_scene_hold_seconds`
- Text cards hold for `text_card_hold_seconds`
- Transitions use `transition_duration_seconds`

Adjust cut timing if any violates these rules. Vary rhythm: high-information scenes alternate with breathing room, and hero moments get the longest holds and the strongest motion.

### Step 7: Verify Edit Completeness

**Locked fields:**
- [ ] `render_runtime: "native"`, `renderer_family`, `composition_mode` equal the proposal's
- [ ] `metadata.delivery_promise` present

**Timeline coverage:**
- [ ] Cut durations sum to the target video length; cut order follows the scene plan
- [ ] Every scene in scene_plan has at least one corresponding cut
- [ ] Every video cut's source range fits inside its file

**Asset references:**
- [ ] Every cut `source` (except `"title"`) and overlay `asset_id` references a valid asset_id or file
- [ ] Every narration segment references a valid audio asset
- [ ] Music asset exists

**Audio sync:**
- [ ] Narration segments are ordered and non-overlapping, and each starts on its scene's cut
- [ ] Music ducking is configured

**Captions:**
- [ ] `subtitles.enabled` with an existing SRT/VTT `source` in programme time
- [ ] Spot-check a few cues against the narration

### Step 8: Self-Evaluate

Score (1-5):

| Criterion | Question |
|-----------|----------|
| **Continuity** | Does every second of the video have a visual, in the right order? |
| **Pacing** | Do cuts follow the playbook's timing rules, with hero moments given room? |
| **Audio-visual sync** | Does what you see match what you hear at every moment? |
| **Caption quality** | Is the caption file accurate, in programme time, and readable in FilmCraft's styling? |
| **Transition coherence** | Do transitions follow the playbook's allowed set and exist natively? |
| **Contract fidelity** | Are the locked fields carried unchanged and is everything in the native shape? |

If any dimension scores below 3, revise.

### Step 9: Submit

Validate the edit_decisions artifact against the schema and persist via checkpoint.

## Remake Mode (only with a `remake_plan`)

Applies only when the project has a `remake_plan` (`docs/REFERENCE_REMAKE.md`).

- Bind every required active moment to the edit with `bindings`: `picture` or `audio`
  with a `cut_id` (and `media_interval`, the span of the cut's source media that shows the
  moment), `title` with a title card's `cut_id`, `overlay` with its 1-based index in
  `overlays`, or `audio` with its 1-based `sfx` index. One moment may span several cuts.
- Source time, media trim points and output positions are three different clocks: a
  `media_interval` is in the source file's seconds, never in output time.
- The checkpoint writer resolves the bindings on a preview of the timeline and rejects a
  required moment that is unbound, trimmed away or out of order; `video_compose plan`
  refuses the same timeline before anything is exported.

## Common Pitfalls

- **Treating `in_seconds`/`out_seconds` as programme time**: V1 cuts are placed back to back; the fields are a source range (or a hold length for stills). Narration and overlays, by contrast, use programme time — keep the two consistent.
- **Overlays as cuts**: a cut with `layer: "overlay"` is not placed. Put V2 content in `overlays[]`.
- **Audio drift**: narration audio may be slightly longer or shorter than planned. Adjust cut lengths to the measured durations.
- **No ducking**: music at full volume under narration makes the video unwatchable. Always configure ducking.
- **Same transition everywhere**: varying transitions creates rhythm. Use the playbook's allowed set, but don't use the same one for every cut.
- **Exotic transitions**: a transition FilmCraft does not have blocks the plan. Prefer `cut`, `fade`, `cross_dissolve` unless the user approved another installed one.
- **Exact text in images**: CTA, names and numbers belong in title cuts or VectorCraft cards, never in generated images.
