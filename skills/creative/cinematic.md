# Cinematic Video Pipeline

> Sources: No Film School editorial guides, StudioBinder filmmaking resources, Film Riot
> production tutorials, CinematographyDB shot databases, Walter Murch "In the Blink of an Eye"

> For the universal cinematography vocabulary (camera, lens, motion, focus primitives, plus the 5-aspect Subject / Subject Motion / Scene / Spatial Framing / Camera spec), see `skills/creative/video-gen-prompting.md`. This file layers cinematic-specific conventions on top of those primitives — it does not redefine them.

## Quick Reference Card

```
ASPECT RATIO:     2.39:1 (widescreen cinematic) or 16:9 with letterbox
LETTERBOX:        Black bars at top/bottom — 1920x800 active area in 1920x1080 frame
FRAME RATE:       24fps (cinematic standard)
SHOT DURATION:    4-8 seconds average (longer than explainer, shorter than documentary)
COLOR GRADE:      warm cinematic or teal-and-orange look (FilmCraft colour effect)
AUDIO:            Layered: dialogue + ambient + Foley + score
MUSIC:            60-90 BPM, orchestral or ambient, dynamic (not loop-based)
TARGET LUFS:      -14 LUFS integrated, -24 LUFS for quiet moments
```

## Replace Mood Adjectives with Visual Causes

> **"Cinematic" and "epic" don't constrain pixels.** The cinematic look comes from concrete choices: aspect ratio, lens, lighting key, color grade, shot duration, and audio layer count. State those — the rest is decoration.
>
> The CMU/Harvard CHAI study showed subjective phrasing varies wildly across annotators and model interpretations, which means a beat tagged "moody" routes to a different visual every render. Replace the adjective with the lighting + grade + shot-duration combination that produces moodiness. See `skills/creative/storytelling.md` "Anti-Subjective Rule" for the script-side equivalent.
>
> | Mood adjective | Cinematic translation |
> |---|---|
> | "epic" | 2.39:1 letterbox, 24fps, 8s+ shot duration, orchestral score with crescendo |
> | "moody" | moody-dark grade (crushed blacks, low saturation) at ~60% strength, key light at 1/8 fill, 6s+ contemplative shots, ambient bed at -28dB |
> | "intimate" | 1.85:1, 40-50mm equivalent, shallow DoF, 2 audio layers (dialogue + room tone), no music under dialogue |
> | "cinematic" | (this word is banned — pick one of the above or describe the actual choices) |

## Aspect Ratios

| Ratio | Resolution (in 1080p frame) | Feel | When to Use |
|-------|---------------------------|------|-------------|
| **2.39:1** (anamorphic) | 1920x803 (138px bars each) | Epic, cinematic, grand | Cinematic explainers, brand films |
| **2.35:1** (scope) | 1920x817 (131px bars each) | Classic film | Similar to 2.39:1, slightly taller |
| **1.85:1** (flat) | 1920x1038 (21px bars each) | Moderate cinematic | Subtle letterbox, less dramatic |
| **16:9** (no letterbox) | 1920x1080 | Standard | Default, no cinematic treatment |

### Implementing the Letterbox Natively

- **Native wide delivery:** the `cinematic` media profile is 2560x1080 (21:9) at 24 fps — no bars at all.
- **Bars inside 16:9:** draw a 1920x1080 matte in VectorCraft (two black 1920x138 rectangles,
  transparent centre; `export` PNG) and place it as an overlay on V2 for the whole programme.
  Frame shots so nothing important sits under the bars, and check a frame with `render_frame`.
- Never bake bars into source clips with FFmpeg.

**Rule:** Only use letterbox when the content genuinely benefits from cinematic framing. Don't letterbox a screen recording or talking head — it just wastes pixels.

## Shot Duration and Pacing

### Average Shot Length by Style

| Style | Average Shot | Cuts/Minute |
|-------|-------------|-------------|
| Action/intense | 2-4s | 15-30 |
| Standard cinematic | 4-8s | 8-15 |
| Documentary | 6-12s | 5-10 |
| Contemplative | 10-20s | 3-6 |
| Rapid-cut sequence | 1-3s | 20-40 |

### Pacing Rhythm

Cinematic pacing follows a **breathing rhythm** — vary shot length deliberately:

```
Long (8s) → Medium (5s) → Short (3s) → Short (2s) → LONG (10s) → Medium (6s)
```

**Never use the same shot length 3 times in a row** — it creates monotony.

### The Murch Rule

Walter Murch's editing priorities (in order of importance):
1. **Emotion** — does the cut serve the emotional arc?
2. **Story** — does the cut advance the narrative?
3. **Rhythm** — does the cut feel right in the pacing?
4. **Eye trace** — where is the viewer looking?
5. **2D plane** — screen geography (180-degree rule)
6. **3D space** — spatial continuity

For explainers using cinematic style: prioritize rhythm and story over spatial concerns (since we're often cutting between generated images, not continuous footage).

## Audio Layering

Cinematic audio has **4 layers** (not just voiceover + music):

| Layer | Level | Content |
|-------|-------|---------|
| **Dialogue/narration** | -12 dB peak | Primary voice |
| **Music/score** | -24 to -18 dB | Orchestral, ambient, dynamic |
| **Ambient/room tone** | -30 to -24 dB | Environmental sound bed |
| **Foley/SFX** | -18 to -12 dB | Specific action sounds |

### Music for Cinematic

| Characteristic | Value |
|---------------|-------|
| BPM | 60-90 (slower than standard explainer) |
| Genre | Orchestral, ambient, piano, cinematic electronic |
| Dynamics | Dynamic (crescendos, swells, quiet moments) — NOT loop-based |
| Key changes | At narrative turning points |
| Silence | Deliberately remove music for 3-5s at key reveals |

### Ambient Sound

Add a subtle ambient layer to fill silence and create depth:
- Room tone / air conditioning hum (very low, -35 dB)
- Environmental sounds matching the topic (city, nature, lab)
- Generates "presence" even during narration pauses

## Color Grading for Cinematic

| Look | Strength | Characteristics |
|------|----------|----------------|
| **Warm cinematic** | ~85% | Orange highlights, lifted shadows |
| **Teal & orange** | ~70% | Classic Hollywood blockbuster look |
| **Moody dark** | ~60% | Crushed blacks, low saturation |
| **Vintage film** | ~70% | Faded, warm tint, reduced contrast |

Realise the look with FilmCraft's colour effect: find it with `effects.list`, then
`effects.apply` / `effects.setParam` (card-documented, needs live confirmation); save the grade
with `lumetri.exportCube` so every clip and any later version get the same `.cube`. Stills are
graded in LightCraft (`set_develop` / `apply_preset` / `export`). If no colour effect is listed,
stop and report — do not substitute.

**Cinematic grading rules:**
- Shadows should be slightly lifted (never pure black)
- Highlights should be slightly rolled off (never pure white)
- Skin tones must stay on the vectorscope skin tone line
- Consistency across all clips — one LUT/profile for the entire video
- **If a beat is described as "moody," rewrite as the lighting + grade + shot-duration combination that produces moodiness.** Don't pass mood adjectives to the asset/edit stages.

## 3D Worlds and Fly-Throughs

Rendering a 3D world is **BLOCKED natively**: no reviewed native app renders 3D scenes. Say so at
proposal and offer the alternatives honestly:

- **Supplied rendered plates** (the user's or a studio's renders): EXR/PNG sequence or MOV, placed
  with FilmCraft `timeline.place`. Confirm at preflight that FilmCraft imports the delivered format;
  otherwise ask the supplier for a movie.
- **host MCP `3d_generation`** makes assets (meshes, textures), not scene renders.
  `3d_scene_rendering` counts only if a connected, admitted server offers it (cost and transfer
  approvals as for any remote generation).
- **Generated video** (`video_selector` locally or host MCP `video_generation`) can give a
  fly-through feel, but with no explicit scene graph it is a different promise — present it as such.
- EffectCraft can import a 3D model as a layer and move a camera (`file.import`, `camera.orbit`),
  but it is not a scene renderer and this route is untested.

Never substitute a pan across a still for a promised fly-through (motion-required rule).

### Fly-through shot language

- Plan camera beats at three scales in one continuous coordinate system: **global** (establish
  the large-scale silhouette), **regional** (one area, its landmarks), **walk-level** (eye-height
  detail). Carry camera times through the edit without renaming regions.
- Establish the silhouette first; landmarks guide the eye from region to region.
- Keep depth in every frame: textured foreground, midground and background. Dominant primitives
  or untextured flat ground read as a blockout, not a world.
- The camera never tunnels through terrain or clips the far plane; environmental objects sit on
  the ground with plausible contact and slope.
- Slow camera speed sells scale; use the translation/rotation vocabulary in
  `skills/creative/video-gen-prompting.md` to brief the camera precisely.

### Plate requirements (brief these to whoever renders)

| Item | Requirement |
|------|-------------|
| Frame rate | The sequence rate (24 fps for the `cinematic` profile) |
| Resolution | At least the delivery size |
| Format | Numbered EXR/PNG sequence with no gaps, or a high-quality MOV |
| Handles | 12-24 frames before and after each planned cut |
| Colour | State the colour space; linear EXR needs a view transform before grading |
| Provenance | Source, license and SHA-256 per plate in `asset_manifest` |

## Applying to storytold-video

When building cinematic-style content:

1. **Set aspect ratio** — the `cinematic` profile (2560x1080, 21:9) for true widescreen, a VectorCraft letterbox matte inside 16:9, or plain 16:9 with a warm grade for subtle
2. **24fps** for generated/animated content (`cinematic` profile, or `sequence` `fps` in `video_compose` `plan`)
3. **Shot duration 4-8 seconds average** — vary deliberately, never same length 3x
4. **Layer audio** — narration + music + ambient minimum; add Foley SFX at key moments
5. **Music at 60-90 BPM**, dynamic (not looping) — from the music plan (`skills/creative/music-gen-usage.md`), e.g. a "cinematic orchestral" search or prompt
6. **Remove music for 3-5 seconds** at key reveals — silence is powerful
7. **Color grade** warm cinematic or teal-and-orange at ~70-85% strength, one look for the whole video
8. **Image prompts** should include "cinematic lighting, shallow depth of field, film grain" for matching aesthetic
9. **Slower narration** — 140-150 WPM (slower than standard 155 WPM explainer pace)
10. **3D worlds are plates** — blocked natively; never fake a fly-through
