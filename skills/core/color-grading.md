# Color Grading for Video Production

> Sources: BBC Academy color standards, Filmmaker IQ color science series, DaVinci Resolve
> color theory (Blackmagic documentation), WCAG 2.1 contrast guidelines, Adobe color
> accessibility research, Wong (2011) colorblind-safe palette

## Where the Grade Happens

storytold-video grades in native apps; there is no filter-chain grading tool.

| Material | Native route | Status |
|----------|--------------|--------|
| Clips on the FilmCraft timeline | Find the colour effect with `effects.list`, add it with `effects.apply`, set values with `effects.setParam` (add `effects.addKeyframe` only for an intentional change over time) | card-documented, needs live confirmation: `effects.list` and `effects.setParam` are in the live `command_list`; the colour effect and its parameter names are not confirmed yet |
| Saving a grade as a LUT | `lumetri.exportCube {clip?, path, size?}` writes the clip's grade as a `.cube` (it replaces a file at `path`) | card-documented, needs live confirmation |
| Stills (photos, generated images, plates) | LightCraft `list_controls` -> `set_develop` / `apply_preset` -> `render_preview` -> `export` | card-documented, needs live confirmation |
| Motion-graphics plates | Grade inside EffectCraft before its render (its Lumetri effect is listed in the card), or grade the placed movie in FilmCraft. Pick one place per asset | card-documented, needs live confirmation |

Rules that follow from this:

- **Read parameter names live.** Effect, parameter and control names come from `effects.list`,
  `sequence_inspect` (FilmCraft) and `list_controls` (LightCraft). The values below are *directions*
  to translate onto whatever controls the app exposes, never ids to paste.
- **`effects.setParam` refuses out-of-range values** and returns `{keyframes, param, value}`;
  `keyframes: 0` is a static edit. Record each result verbatim in the attempt receipts.
- **Look at it.** After every grading pass, `render_frame` (FilmCraft) or `render_preview`
  (LightCraft) at a frame with skin, a frame with the brightest highlight and a frame with the
  deepest shadow. A parameter list is not evidence of a good grade.
- **If no colour effect is listed, stop** and report a blocker; do not substitute an external tool.

## Quick Reference Card

```
LOOKS:          cinematic warm | cinematic cool | moody dark | bright clean | vintage film | high contrast | neutral
LUT FORMAT:     .cube (3D LUT); FilmCraft lumetri.exportCube writes one, one LUT per project
STRENGTH:       0.6-0.85 of the full look for subtle grades, 1.0 rarely
SKIN TONE:      vectorscope trace on the skin tone line (~123 degrees, between red and yellow)
COLOR SPACE:    BT.709 for web delivery, BT.2020 for HDR only
BIT DEPTH:      grade high-bit sources where possible, deliver 8-bit for web
```

## Order of Operations

Correct first, then create the look:

```
1. Exposure / levels     (bring flat or log footage into range)
2. White balance         (neutral greys, temperature and tint)
3. Shadow/mid/highlight  (colour balance per tonal range)
4. Curves / contrast     (tone shaping)
5. Saturation / vibrance (final intensity)
6. Creative LUT or look  (applied LAST, on corrected footage)
```

Retouch (blur, sharpen) comes before the creative look, and the look is judged with captions and
overlays visible because they share the frame.

## Looks by Content Type

| Content Type | Look | Strength | Why |
|-------------|------|----------|-----|
| Corporate / SaaS explainer | bright clean | 0.8 | Clean, professional, approachable |
| Science / educational | neutral | 1.0 | Accurate color representation matters |
| Storytelling / narrative | cinematic warm | 0.85 | Warmth builds emotional connection |
| Tech / dark theme | cinematic cool | 0.7 | Complements dark UI screenshots |
| Drama / serious topic | moody dark | 0.6-0.7 | Atmosphere without crushing detail |
| Lifestyle / social media | high contrast | 0.8 | Punchy, attention-grabbing on mobile |
| Retro / nostalgic | vintage film | 0.7 | Subtle faded look, not overdone |

## Look Recipes (directions, not parameter ids)

Translate each onto the controls the live effect or LightCraft lists; move in small steps.

### Warm / Inviting
- Shadows and highlights nudged toward red/yellow, slightly away from blue
- Contrast up about 5%, saturation up about 8%, a touch of brightness

### Cool / Technical
- Shadows and highlights nudged toward blue, slightly away from red
- Contrast up about 6%, saturation down about 5%

### High Energy
- S-curve: deeper shadows, brighter upper mids, highlights kept below clipping
- Contrast up about 15%, saturation up about 20% (not on footage with faces)

### Subdued / Serious
- Lifted blacks, slightly lowered whites (a gentle fade)
- Contrast up about 3%, saturation down about 25%, a slight brightness drop

## LUT Workflow

### When to Use LUTs
- Matching footage across different cameras/sources
- Applying a specific film stock emulation
- Maintaining brand consistency across multiple videos
- Converting from LOG/flat camera profiles to display color

### LUT Discipline
1. **Always correct before grading.** Normalize exposure and white balance first, then the creative LUT.
2. **Blend below full strength.** A LUT at full strength usually looks overdone; 0.6-0.8 is typical.
   If the live effect has no strength or mix control, back the look off in its own parameters.
3. **Test on skin tones first.** If people appear in the video, skin must look natural.
4. **One LUT per project.** Switching LUTs between scenes creates visual inconsistency.
5. **Keep LUTs with the project.** Store `.cube` files under `projects/<id>/assets/luts/`, register
   them in `src/storytold_video/state/production_state.py` with their SHA-256, and export a reviewed grade with
   `lumetri.exportCube` so later sessions and other clips can reuse the same file.

## Matching Shots

- Pick a hero shot, grade it, then match every other shot in the scene to it, not to each other.
- Match in order: exposure, white balance, contrast, then saturation. Compare frames side by side
  (`render_frame` of each shot at a similar moment).
- Generated clips and stills from different models or servers drift in colour: correct each to the
  hero before applying the shared look.
- Stills that will be placed in FilmCraft are easiest to match in LightCraft before export, so the
  timeline grade stays one look for all clips.

## Skin Tone Protection

Skin tones are the most critical element in color grading: viewers instantly notice unnatural skin.

**The Skin Tone Line:**
- On a vectorscope, healthy skin (all ethnicities) falls on a narrow line at approximately 123 degrees (between red and yellow)
- If the grade pushes skin away from this line, reduce saturation or adjust hue
- For stills, the LightCraft card lists waveform and vectorscope commands (0.23.0); confirm their ids in `command_list` before relying on them

**Rules:**
- Never push saturation above about 1.2x on footage with people
- After grading, check a frame with visible skin: if it looks orange, green, or magenta, pull back
- Warm looks at about 0.85 strength usually keep skin natural; check anyway
- For moody looks, keep strength at 0.6-0.7 to avoid making skin look grey

## Accessibility

### Colorblind-Safe Design (Wong Palette)

When making graphics, overlays, or diagrams that accompany graded video (VectorCraft cards,
FilmCraft titles, EffectCraft plates), use this palette verified safe for all common types of
color vision deficiency:

| Color | Hex | Use For |
|-------|-----|---------|
| Black | `#000000` | Text, outlines |
| Orange | `#E69F00` | Primary accent |
| Sky Blue | `#56B4E9` | Secondary accent |
| Bluish Green | `#009E73` | Positive/success |
| Yellow | `#F0E442` | Highlight/warning |
| Blue | `#0072B2` | Links, info |
| Vermillion | `#D55E00` | Error/danger |
| Reddish Purple | `#CC79A7` | Tertiary accent |

### WCAG Contrast Requirements

| Element | Minimum Ratio | Standard |
|---------|--------------|----------|
| Body text on background | 4.5:1 | WCAG AA |
| Large text (>18pt) on background | 3:1 | WCAG AA |
| Body text (enhanced) | 7:1 | WCAG AAA |
| UI components / graphical objects | 3:1 | WCAG 2.1 |

**Practical rule:** after grading, any text overlays or burned-in captions must still meet 4.5:1
contrast against the graded background. Check on a representative exported frame.

## Applying in storytold-video

1. **Choose the look by content type** using the table above; don't default to cinematic warm for everything.
2. **Start at about 0.8 strength**, not 1.0: subtlety reads better on mobile screens.
3. **Test on one clip first** (`render_frame`) before applying the look to every clip.
4. **Grade after retouching**: the order in `skills/creative/enhancement-strategy.md` still holds (retouch, then colour, then audio).
5. **Use the same look across all clips in a video**: export it once with `lumetri.exportCube` and reuse the file.
6. **Generated visuals** (from `image_selector`, local video tools or an admitted MCP server) are already stylized: use a lighter grade (0.5-0.6).
7. **Use the Wong palette** for generated graphics (diagrams, code cards, overlays) to ensure colorblind accessibility.
8. **For custom looks**, follow the order of operations and change one control by a small step at a time, then look.
9. **Record it**: effect, parameters and values from the receipts, the `.cube` path and hash, and the look's name in the decision log when it is a creative choice the user approved.

## Quality Checklist

- [ ] Colour effect and parameter names were read live (`effects.list`, `sequence_inspect`, `list_controls`), not assumed
- [ ] Footage corrected (exposure, white balance) before the creative look
- [ ] Skin tones on the skin tone line on every shot with people
- [ ] Shots in a scene match the hero shot
- [ ] One look (one LUT) across the piece unless the art direction says otherwise
- [ ] Text and captions keep 4.5:1 contrast on the graded frames
- [ ] Grade judged on rendered frames from the export, not only on parameter values
