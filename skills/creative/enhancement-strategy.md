# Enhancement Strategy Skill

## When to Use

Apply this skill when deciding how to enhance talking-head footage: which face/colour/audio
treatment to use, what overlays to add, and how to balance enhancement visibility with naturalness.
Composition is native (`render_runtime: "native"`): FilmCraft owns the timeline and export; the
other apps and local tools hand it files.

## Enhancement Tools

| Need | Native app / tool | Notes |
|------|-------------------|-------|
| Face polish (smoothing, sharpen, tone) | FilmCraft clip effects: `effects.list` → `effects.apply` / `effects.setParam` | Card-documented, needs live confirmation; read effect and parameter names live |
| Degraded face reconstruction | `face_restore` (local, GFPGAN) | Asset prep, before the timeline |
| Colour grade (video) | FilmCraft colour effect found with `effects.list`, then `effects.apply` / `effects.setParam`; `lumetri.exportCube` saves the grade as `.cube` | Card-documented, needs live confirmation |
| Colour of stills | LightCraft `set_develop` / `apply_preset` / `export` | Hand the exported file to FilmCraft |
| Speech clean-up and loudness | SoundCraft `audiosuite.process` + `bounce_mix` with normalize (reports LUFS and true peak) | Card-documented, needs live confirmation |
| Low-res footage / cutouts | `upscale`, `bg_remove` (local) | Asset prep |
| Code cards, diagrams | VectorCraft `add_text` (monospace), `set_paint`, `draw_shape`, `draw_path`, `export` SVG/PNG | No automatic syntax highlighting: colour tokens by hand |
| Illustrations | `image_selector` (local) or host MCP `image_generation` from an admitted server | Paid use needs `paid_mcp` approval |
| Eye retouch (whitening, catchlights) | BLOCKED — no native equivalent | Supply retouched plates; `face_tracker` data with EffectCraft masks is untested |

## Enhancement Chain

Each step is optional; a step that fails or is blocked is reported, not silently skipped:

```
raw footage
  → asset prep: face_restore / upscale / bg_remove (local); SoundCraft speech clean-up → bounced WAV
  → FilmCraft timeline (via video_compose plan → preflight → host executes):
      placement on V1, polish + grade effects on the clip, overlays on V2,
      cleaned speech on A1, subtitle_gen SRT/VTT → captions.import (burnCaptions on export)
  → video_compose verify (offline media = failed)
```

### Face Polish Targets

These are looks to aim for with FilmCraft effects, not tool presets:

| Look | When to Use |
|------|-------------|
| Standard polish (light smoothing + sharpen + slight warmth) | Default for any talking head |
| Soft skin | Webcam footage with visible pores — gentle smoothing only |
| Sharpen | Soft/blurry camera — edge definition |
| Brighten | Dark/underlit footage — lift shadows and midtones |
| Denoise | Grainy footage (low light, high ISO); if no FilmCraft denoise effect is listed, report it |

### Colour Looks

| Look | Character | Intensity target |
|------|-----------|-----------------|
| Warm cinematic | Warm highlights, lifted shadows, slight saturation | Strong but natural (~0.85) |
| Teal and orange | Teal shadows, orange highlights | Moderate (~0.7) |
| Bright clean | Vivid, lifted, YouTube-style | ~0.8 |
| Moody dark | Crushed blacks, desaturated — dramatic | Restrained (~0.6) |
| Neutral | Minimal correction — just normalizes levels | Full correction, no look |

### Speech Targets

| Situation | Treatment (SoundCraft) | Target |
|-----------|------------------------|--------|
| Default talking head | Full clean-up chain | -16 LUFS |
| Muddy speaker | Presence lift around 3-5 kHz | -16 LUFS |
| Interview/podcast | Heavier compression | -16 LUFS |
| Noisy environment | Noise reduction | -16 LUFS |
| Clean source | Loudness normalize only | -16 LUFS |

## Overlay Enhancement Types

| Type | When to Use | Native route | Placement |
|------|-------------|--------------|-----------|
| **Text overlay** | Key terms, statistics, quotes | FilmCraft `graphics.newText` | Upper or lower third |
| **Code snippet** | Technical content, API examples | VectorCraft card → FilmCraft V2 | Side of frame or full-screen |
| **Diagram** | Explaining a concept visually | VectorCraft diagram → FilmCraft V2 | Side of frame or full-screen |
| **Lower third** | Speaker name, topic label | FilmCraft `graphics.newText` or a VectorCraft card on V2 | Bottom 20% of frame |

V2 overlays are placed with `timeline.place` and positioned/faded with `effects.setParam`
(position, scale, opacity).

## Overlay Density Guidelines

### Short-form (< 60 seconds)
- High density: overlay every 3-5 seconds
- Quick visual changes, bold text
- Subtitles **mandatory** (most viewers watch muted)

### Medium-form (1-10 minutes)
- Moderate density: overlay every 10-20 seconds
- Let the speaker carry sections without visual competition

### Long-form (> 10 minutes)
- Low density: overlay every 30-60 seconds
- Only enhance when the content benefits (key points, complex topics)

## Placement Rules

1. **Never cover the speaker's face** — eyes, nose, mouth must remain visible
2. **Subtitles go in the bottom 20%** — keep them below the face; check FilmCraft's caption position in a `render_frame` preview
3. **Consistent positioning** — once you place overlays on the left, keep them there
4. **Text overlays: 2-5 seconds on screen** — long enough to read, short enough to not feel stuck

## Deciding What to Enhance

For each section of the script, ask:

1. Is the speaker explaining something visual? → Add a VectorCraft diagram
2. Is there a key statistic or quote? → Add a FilmCraft text overlay
3. Is there code or technical content? → Add a VectorCraft code card (or a real screen recording)
4. Has the speaker been on camera > 30 seconds straight? → Consider B-roll or overlay
5. Is this the intro or conclusion? → Bold text overlay with the key message

## Quality Checklist

- [ ] Face polish looks natural — not over-smoothed or orange
- [ ] Colour grade is visible but subtle — skin tones look healthy
- [ ] Speech is normalized to target LUFS — consistent volume throughout (SoundCraft bounce report or `audio_probe`)
- [ ] Subtitles are readable on mobile, positioned below the face
- [ ] Overlays add value (not just decoration)
- [ ] Enhancement density matches content length and platform
- [ ] Every effect and command id used was confirmed in the live `command_list` / `effects.list`; blocked items (eye retouch) were reported, not faked
