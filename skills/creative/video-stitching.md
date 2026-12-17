# Video Stitching Strategy Skill

## When to Use

Apply this skill when assembling multiple video clips into a unified output:
sequential narrative assembly, multi-take compilation, AI-generated clip chaining
(most generators cap a clip at a few seconds), or spatial compositions like side-by-side
comparisons and picture-in-picture commentary.

Stitching is native clip assembly: FilmCraft owns the timeline and the export
(`render_runtime: "native"`). You express the stitch in `edit_decisions`; `video_compose`
`plan` turns it into ordered FilmCraft calls at exact integer frames, the host runs them, and
`video_compose` `verify` judges the export (`skills/native/filmcraft-composition.md`). FFmpeg
never concatenates, crossfades, overlays or re-encodes the deliverable; ffprobe only inspects.

## Tools

| Tool | Role |
|------|------|
| `video_compose` (`plan` / `preflight` / `verify`) | Turns the edit into FilmCraft calls with exact frame timing; verifies the export |
| FilmCraft `timeline.place` | Places each clip: `sourceIn` + duration in exact frames (V1 back to back, V2 for inserts) — live-verified |
| FilmCraft `sequence.applyVideoTransition` | Transitions at a joint (`cross_dissolve` live-verified; other names looked up live with `effects.list`) |
| FilmCraft `clip.speedDuration` | Speed changes — live-verified |
| FilmCraft `effects.setParam` | Motion position/scale/opacity for spatial layouts (parameter names read live with `sequence_inspect`) |
| FilmCraft `clip.audioGain`, `sequence.applyAudioTransition`, `essentialSound.generateDucking` | Levels, fades and ducking at stitch points; or a SoundCraft bounce (`audio_mix_owner: soundcraft`) |
| `frame_sampler`, `scene_detect` | Inspect frames at stitch boundaries; find natural boundaries in source footage |
| `audio_probe`, `visual_qa`, ffprobe | Inspection and verification only |

## How a Stitch Becomes a Timeline

- `cuts[]` with `layer: "primary"` play back to back on V1. `in_seconds`/`out_seconds` become
  `sourceIn` and a duration in whole frames at the sequence rate, so a long stitch accumulates
  no drift. The programme length is the sum of the cut lengths.
- `speed` becomes `clip.speedDuration`; the cut then occupies `(out - in) / speed` seconds.
- `transition_in` / `transition_out`: `cut` / `none` = hard cut; `fade`, `dissolve`,
  `crossfade`, `cross_dissolve` = cross dissolve; any other name (e.g. `dip_to_black`, `wipe`)
  is looked up live with `effects.list` and blocks the plan if FilmCraft has no match.
  The incoming cut's `transition_in` wins over the outgoing cut's `transition_out`, and the
  duration is read from the incoming cut's `transition_duration` (default 0.5 s) — so put both on
  cut N+1. The transition is centred on the joint and consumes source handles on both sides.
  Title cards (`graphics.newText`) get no transition.
- `overlays[]` go to V2 with `effects.setParam` for position/scale/opacity. The plan has two
  video tracks (V1 + V2).
- When the edit has narration, music, SFX or a SoundCraft mix, clip source audio is not placed.
  Sync dialogue you want to keep must become its own audio asset placed as narration segments
  aligned to the cuts, or go into a SoundCraft mix.

## When to Stitch — Decision Tree

```
Do you have multiple clips that need to become one video?
├── YES: Are they sequential (play one after another)?
│   ├── YES: Are they from the same shoot / same scene?
│   │   ├── YES → Multi-take assembly (pick best takes, stitch)
│   │   └── NO → Sequential narrative (match cuts, handle transitions)
│   └── NO: Do clips need to appear simultaneously on screen?
│       ├── YES → Spatial composition (side-by-side, PIP, stack)
│       └── MIXED → Hybrid (sequential with spatial inserts)
├── AI-generated clips (local video tools or host MCP video_generation)?
│   └── YES → AI clip chaining (handle clip-length boundaries, maintain continuity)
└── NO → No stitching needed: one cut with in/out points.
```

## Stitch Strategies

### 1. Sequential Stitching

Clips play one after another in timeline order. This is the most common strategy.

**When:** Narrative videos, multi-section explainers, compiled takes.

**Process:**
1. Order clips by narrative sequence (not filename)
2. Set precise `in_seconds` / `out_seconds` per cut (use `scene_detect` boundaries and `transcriber` word timestamps; cut in pauses, not mid-word)
3. Select a transition for each junction (see Transition Selection) and leave handles: source media must run at least half the transition past each out point and before each in point
4. `video_compose` `plan` → `preflight` → host executes → `verify`
5. Check every joint: the plan's spot frames with `render_frame`, plus `frame_sampler` either side of each cut

**Audio continuity rules:**
- Match narration levels before the edit (target -16 LUFS; a SoundCraft clean-up bounce reports LUFS)
- Background music spanning several clips is ONE music asset placed for the programme length (`audio.music`), never cut per clip
- Never let music cut abruptly at a stitch point — fade it (`fade_in_seconds` / `fade_out_seconds`) or duck it (`ducking`)

### 2. Spatial Stitching

Multiple clips visible simultaneously on screen: V1 carries one clip, V2 the other, positioned
and scaled with the motion effect (`effects.setParam`; on FilmCraft 0.20.1 the `motion` effect has
`position`, `scale`, `rotation`, `anchor`). Status: live-verified ids, layouts not yet exercised end
to end — render a frame and look.

| Layout | Native realisation | Use Case |
|--------|--------------------|----------|
| Side-by-side (duet) | V1 scaled and positioned left, V2 right | Reaction videos, before/after |
| Vertical stack | V1 top, V2 bottom (natural in 9:16) | Comparison (top vs bottom) |
| Picture-in-picture (PIP) | V1 full frame, V2 overlay at 20-35% | Commentary, webcam + screen |
| Grid (2x2, 3x3) | More than two simultaneous clips: build the grid as one EffectCraft composition (`renderQueue.*` movie), then place it on V1 | Multi-angle, compilation |

**Spatial layout decision tree:**
```
What relationship do the clips have?
├── Reaction / response → Side-by-side (duet), main clip 70% width
├── Before / after → Side-by-side, equal 50/50 split
├── Comparison (A vs B) → Vertical stack or side-by-side depending on aspect ratio
├── Commentary over content → PIP, speaker in corner (20-25% frame size)
├── Multi-angle same event → Grid plate, synced to same timecode
└── Screen recording + face → PIP, face cam in bottom-right corner
```

**PIP placement rules:**
- Default position: bottom-right with 20px padding
- Size: 20-25% of frame width for commentary, 30-35% for equal importance
- Always ensure PIP does not cover critical content (subtitles, key visuals)
- Separate PIP from background with a 2px border or subtle shadow: bake it into the plate, or apply a FilmCraft effect found live with `effects.list`

### 3. AI Clip Chaining

Generated clips are short (the limit depends on the model). `clip_count` in
`src/storytold_video/native/timeline.py` gives the minimum number of clips for a duration, a model limit and
the overlap you reserve for transitions. Stitching them requires care to keep continuity.

**Process:**
1. Generate with overlapping prompts — the last-frame description of clip N matches the first-frame description of clip N+1. Where the route supports it, condition clip N+1 on clip N's last frame (`frame_sampler` extracts it; local tools take `reference_image_path` / `last_image_path`; host MCP `image_to_video` / `video_extension`)
2. Generate slightly longer than the cut needs, so transitions have handles
3. Use `frame_sampler` to extract the last frame of clip N and first frame of clip N+1; inspect the pair for colour shift, subject position or background change
4. Minor discontinuity → 0.3-1.0 s cross dissolve
5. Major discontinuity → dip to black (live `effects.list` lookup) to signal a scene change
6. Unify tone with one grade across all clips: the FilmCraft colour effect found with `effects.list`, then `effects.apply` / `effects.setParam` (card-documented, needs live confirmation)

**AI clip chaining pitfalls:**
- Generate at the sequence frame rate. FilmCraft snaps clips to the sequence frame grid, but a 24 → 30 fps conform judders on motion
- Colour temperature often shifts between generations — grade once for the whole chain
- Motion direction may not match — review last/first frames for jarring reversals
- Generated audio is not continuous — the plan drops clip audio once narration or music is planned; score with one music track

### 4. Hybrid Stitching

Sequential flow with spatial inserts at specific moments.

**When:** Explainer that switches to side-by-side for comparisons, tutorial that
shows PIP during demonstrations, documentary with occasional split-screen.

**Process:**
1. Plan the timeline: mark which segments are sequential and which are spatial
2. Keep the sequential flow as `cuts[]` on V1 and put each insert in `overlays[]` (V2) with its start/end and position — no pre-render pass is needed
3. Only layouts with more than two simultaneous clips need an EffectCraft plate, placed as a normal cut

## Transition Selection

### Decision Tree

```
What is the relationship between clip N and clip N+1?
│
├── Same scene, continuous action?
│   └── HARD CUT (0ms)
│
├── Same topic, different angle or take?
│   └── HARD CUT (0ms) — use J-cut or L-cut for audio smoothing
│
├── Topic change or new section?
│   └── CROSS DISSOLVE (0.5-1.0s)
│
├── Time passage or mood shift?
│   └── CROSS DISSOLVE (1.0-1.5s)
│
├── Major section break (intro→body, body→outro)?
│   └── DIP TO BLACK (0.5-1.0s)
│
├── Dialogue transition between speakers?
│   └── L-CUT or J-CUT (audio leads or trails by 0.3-0.5s)
│
└── AI clip boundary?
    ├── Continuity is good → HARD CUT or short CROSS DISSOLVE (0.3-0.5s)
    └── Continuity is broken → DIP TO BLACK (0.5s)
```

### Transition Reference

| Transition | Duration | Native implementation | Best For |
|-----------|----------|-----------------------|----------|
| Hard cut | 0ms | `transition_in: "cut"` (back-to-back `timeline.place`) | Same scene, fast pace, continuation |
| Cross dissolve | 0.5-1.5s | `"dissolve"` → `sequence.applyVideoTransition` `cross_dissolve` (live-verified) | Topic change, time passage, mood shift |
| Dip to black | 0.5-1.0s | `"dip_to_black"` resolved live with `effects.list`; if absent, a short black slug cut with dissolves either side | Major section break, intro/outro |
| L-cut | 0.3-0.5s | Audio segment of clip N ends 0.3-0.5 s after the picture cut | Smooth dialogue exit, lingering emotion |
| J-cut | 0.3-0.5s | Audio segment of clip N+1 starts 0.3-0.5 s before the picture cut | Dialogue anticipation, building tension |

Note: `fade` is read as a cross dissolve between clips, not a fade through black — name the
dip explicitly. L/J cuts need the dialogue as separate audio segments (see How a Stitch Becomes a
Timeline).

### Transition Duration by Content Pace

| Pacing | Cross dissolve | Dip to black |
|--------|----------------|--------------|
| Fast (short-form, < 60s) | 0.3-0.5s | 0.3-0.5s |
| Medium (1-10 min) | 0.5-1.0s | 0.5-0.8s |
| Slow (documentary, > 10 min) | 1.0-1.5s | 0.8-1.0s |

## Audio Coordination

### Audio at Stitch Points

```
What audio exists at the stitch boundary?
│
├── Both clips have narration/dialogue?
│   ├── Hard cut → Cut in a pause (word timestamps); if a pop remains, a 1-2 frame
│   │              sequence.applyAudioTransition at that edge
│   ├── Crossfade → Outgoing and incoming as separate segments; constant-power transition at the joint
│   └── L-cut/J-cut → Offset the audio segment against the picture cut by 0.3-0.5s
│
├── Music spans the stitch?
│   ├── Same track continues → One music asset for the programme; nothing to do at the joint
│   ├── Track changes → Build the change in a SoundCraft mix (1.0-2.0s crossfade centred on the cut)
│   │                   and place the bounce (audio_mix_owner: soundcraft)
│   └── Music + narration → Duck music under narration (ducking → essentialSound.generateDucking)
│
├── One clip has audio, the other is silent?
│   └── Add a 0.3s fade-in/fade-out to avoid abrupt silence transitions
│
└── No audio on either clip?
    └── No coordination needed. Add music/narration as single tracks.
```

### Audio Level Targets

| Content Type | Target LUFS | Headroom |
|-------------|-------------|----------|
| Narration / dialogue | -16 LUFS | -1 dB true peak |
| Background music (under narration) | -28 to -24 LUFS | -1 dB true peak |
| Music only (no narration) | -14 LUFS | -1 dB true peak |
| Sound effects | -20 LUFS | -1 dB true peak |

Measure, don't assume: SoundCraft `bounce_mix` reports LUFS and true peak; `audio_probe` reads the export.

## Quality Checklist

Before declaring a stitch complete, verify every item:

- [ ] **Sequence settings:** `sequence_inspect` shows the planned size and frame rate before anything is placed
- [ ] **Aspect ratio consistency:** No mixed 16:9 / 9:16 / 4:3 unless an intentional spatial layout; non-conforming clips fit or fill, never stretch
- [ ] **Color consistency:** No visible colour temperature or exposure jump at any joint
- [ ] **Audio level consistency:** Narration matched to target LUFS before the edit
- [ ] **No audio pops or clicks:** Cuts sit in pauses or carry a micro-fade
- [ ] **Transition appropriateness:** Transition type matches the content relationship (see decision tree)
- [ ] **Handles:** Every transition has source media on both sides of the joint
- [ ] **Total duration:** Reopened `durationFrames` equals the plan (sum of cut lengths)
- [ ] **Joint review:** Spot frames at every stitch point rendered and looked at
- [ ] **Verified:** `media.findMissing` empty, no `offlineMedia` in the export result, `video_compose` `verify` passed

## Common Pitfalls

### Variable Frame Rate (VFR) Sources

**Problem:** Screen recordings and phone footage are often VFR, which shows as stutter or
slipping sync next to CFR content.

**Detect:** `ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate,avg_frame_rate -of csv=p=0 input.mp4`
— differing values mean VFR.

**Handle:** FilmCraft snaps placements to the sequence frame grid. Check fast motion and lip sync
around each VFR clip with `frame_sampler` / `visual_qa` and the spot frames. If it still judders,
re-capture at a constant rate (`screen_recorder` `fps`) or ask for a CFR export from the source
app — do not re-encode with FFmpeg.

### Audio Drift in Long Stitches

**Risk:** many short clips accumulating timing error.

**How the plan prevents it:** every clip is positioned in integer frames and ticks, so the timeline
itself does not drift. Verify: reopened `durationFrames` equals the plan, `verify` compares the export
duration, and the last narration line lands on its picture (render that frame and listen). Drift
that remains points to a source problem — VFR, or wrong frame-rate metadata — not the stitch.

### Aspect Ratio Mixing

**Problem:** A 16:9 clip in a 9:16 sequence (or the reverse) letterboxes or gets distorted.

**Solution:** Decide the sequence size up front (`profile` or `sequence`). Fit (pillar/letterbox)
or fill (crop by scale and position on the motion effect) — never stretch. `render_frame` the result.

### Media FilmCraft Cannot Use

**Problem:** An unusual codec or container fails `media_import`, or a cut's range runs past the
end of the file (FilmCraft would pad instead of failing).

**Solution:** Probe sources with ffprobe before planning; `plan` blocks ranges longer than the
media. Ask for a usable export of the source rather than transcoding the deliverable.

## Stitch Planning Template

Express the stitch directly in `edit_decisions` (shape: `src/storytold_video/schemas/artifacts/edit_decisions.schema.json`):

```json
{
  "version": "1.0",
  "render_runtime": "native",
  "renderer_family": "<locked at proposal>",
  "composition_mode": "templated",
  "metadata": {"delivery_promise": "<from proposal>", "profile": "youtube_landscape"},
  "cuts": [
    {"id": "clip_01", "source": "intro", "in_seconds": 0.0, "out_seconds": 5.0},
    {"id": "clip_02", "source": "section_1", "in_seconds": 0.0, "out_seconds": 8.0,
     "transition_in": "dissolve", "transition_duration": 0.8, "reason": "topic change"},
    {"id": "clip_03", "source": "section_2", "in_seconds": 0.0, "out_seconds": 8.0,
     "transition_in": "dip_to_black", "transition_duration": 0.5, "reason": "section break"}
  ],
  "overlays": [
    {"asset_id": "webcam", "start_seconds": 8.0, "end_seconds": 13.0,
     "position": {"x": 1420, "y": 790, "width": 480, "height": 270}}
  ],
  "audio": {
    "narration": {"segments": [{"asset_id": "narration_full", "start_seconds": 0.0}]},
    "music": {"asset_id": "bg_music", "volume": 0.2, "fade_in_seconds": 1.0,
              "fade_out_seconds": 2.0, "ducking": true}
  }
}
```

Overlay position is in sequence pixels (here a 25% PIP, bottom-right, 20 px padding at
1920x1080); the host converts it to the live motion parameters. Then run the compose loop
(`plan` with `profile`, `preflight`, host execution, `verify`).
