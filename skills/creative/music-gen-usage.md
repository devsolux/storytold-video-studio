# Music Sourcing and Generation

> Sources: Artlist BPM guide, Epidemic Sound mixing guide, Creative Commons license texts,
> Pixabay Content License, ACE-Step prompt conventions (local `comfyui_music`)

## When to Use

Use when a video needs a music bed: at proposal (the mandatory music plan) and at the asset stage
(finding, licensing or generating the track). Mixing rules live in `skills/creative/sound-design.md`.

## Quick Reference Card

```
SOURCE ORDER:   user library -> royalty-free search -> generation (local, then admitted MCP)
                -> user-supplied track -> no music
INSTRUMENTAL:   always for music under narration
DURATION:       match the programme length; avoid looping when possible
LICENSE:        record license, source URL and attribution text per track
COST:           library/stock/local are free to run; MCP generation cost comes from the
                server or estimate_cost and needs a paid_mcp approval — unknown is never free
KEY RULE:       music 18-20 dB below narration (see sound-design.md)
```

## The Music Plan (Proposal Time)

Check every source and present the real options before production:

1. **User library** — `registry.get_by_capability("music_library")` (`music_library` lists the
   tracks in `music_library/` with durations).
2. **Royalty-free search** — `registry.get_by_capability("music_search")` (`pixabay_music`,
   `freesound_music`). If the registry reports a search tool unavailable, say so and offer the others.
3. **Generation** — `registry.get_by_capability("music_generation")` (local `comfyui_music`) plus
   any admitted MCP server with host MCP capability `music_generation`.
4. **Bring your own** — the user drops a track into `music_library/`.
5. **No music.**

Record the choice (`category: "music_source"` in the decision log) so the asset director knows
what to do. A missing source must surface here, not as a surprise at the asset stage.

## Sources

| Source | Tool | Licensing | Best for |
|--------|------|-----------|----------|
| User library | `music_library` | The user asserts the rights | Intentional, brand-approved tracks |
| Pixabay Music | `pixabay_music` | Pixabay Content License: commercial use, no attribution; do not resell the track on its own | Produced, full-length background tracks |
| Freesound | `freesound_music` | Creative Commons per sound: CC0, CC-BY (attribution required), CC-BY-NC (no commercial use) — check each | Ambient beds, drones, loops, textures (downloads the HQ MP3 preview) |
| Local generation | `comfyui_music` (ACE-Step on a local ComfyUI server, GPU) | Output terms of the model weights used — record them | Exact length and mood, offline |
| Remote generation | host MCP `music_generation` (admitted server) | The server's terms — record them | When nothing local fits and the user approves the cost |

Remote generation follows the user's policies (`no_paid`, `local_only`, `fully_offline`); announce
the server, model, reason and cost before the first call. Local weights that are not cached need a
`model_download` approval at Execute.

## Licensing Rules

- Record per track in `asset_manifest`: `source_tool`, license, source URL, author, attribution
  text and the file's SHA-256.
- CC-BY needs attribution in the published description (carry it to the publish stage).
- CC-BY-NC is out for monetized or commercial work. When the license is unclear, do not use the track.
- Generated and stock tracks can still trigger platform content-ID claims; mention it at publish.

## Search Craft

- 2-4 keywords: mood + genre + instrument ("calm lo-fi piano", "dark ambient drone").
- Set `min_duration` to the programme length (or the longest section) so you are not forced to loop.
- Audition candidates: intro length, energy curve, whether it ends or just stops, busy 2-4 kHz content.

## BPM Selection by Video Type

| Video Type | BPM Range | Search / prompt fragment |
|-----------|-----------|--------------------------|
| Educational explainer | 80-100 | "gentle ambient electronic, 90 BPM" |
| Corporate / tech | 100-120 | "upbeat corporate pop, 110 BPM, positive" |
| Epic / dramatic reveal | 60-80 | "cinematic orchestral, 70 BPM, building tension" |
| Fast-paced cut sequence | 120-140 | "energetic electronic, 130 BPM, driving beat" |
| Meditation / calm | 50-70 | "ambient drone, 60 BPM, peaceful" |
| Comedy / lighthearted | 100-130 | "playful ukulele pop, 120 BPM, whimsical" |
| Sad / reflective | 60-80 | "melancholic piano, 65 BPM, minor key" |
| Action / hype | 140-170 | "high-intensity drum and bass, 160 BPM" |

## Key and Mood Mapping

| Mood | Key | Musical Characteristics |
|------|-----|----------------------|
| Happy / upbeat | C major, G major | Bright, resolved, energetic |
| Serious / professional | D minor, A minor | Grounded, authoritative |
| Mysterious / curious | E minor, B minor | Tension, anticipation |
| Triumphant / inspiring | D major, Bb major | Expansive, climactic |
| Melancholic / thoughtful | F minor, C minor | Reflective, emotional |
| Neutral / ambient | C major, Am (no strong key) | Unobtrusive, background |

## Prompt Craft for Generated Music

### Structure

```
[GENRE/STYLE], [BPM], [KEY/MOOD], [INSTRUMENTS], [ENERGY LEVEL], [PURPOSE]
```

For `comfyui_music` (ACE-Step) write the prompt as comma-separated tags and leave `lyrics` empty
for an instrumental. On an MCP server, use its instrumental option if it has one and still say
"instrumental, no vocals" in the prompt.

### Examples

**Educational explainer:**
```
gentle lo-fi ambient electronic, 90 BPM, C major, soft synth pads, light
percussion, calm steady energy, instrumental background music for narration
```

**Corporate product demo:**
```
modern upbeat corporate pop, 110 BPM, G major, acoustic guitar, light drums,
positive energy building gradually, instrumental underscore
```

**Technical deep-dive:**
```
minimal ambient electronic, 80 BPM, A minor, soft Rhodes piano, subtle bass,
contemplative focused, instrumental background for technical explanation
```

### Key Prompting Rules

1. **Always include "background" or "underscore"** — keeps the track dynamically even
2. **Always instrumental under narration** — lyrics compete with speech
3. **Specify BPM explicitly** — don't rely on genre to set tempo
4. **Avoid "bright hi-hats" or "prominent vocals"** — busy high-frequency elements compete with speech in the 2-4 kHz intelligibility band
5. **Include energy direction** — "steady energy" for explainers, "building gradually" for reveals

## Examples (kept tools)

```python
music_library.execute({"library_dir": "music_library"})   # lists the tracks with durations

pixabay_music.execute({
    "query": "calm lo-fi piano",
    "min_duration": 150,          # at least the programme length
    "max_duration": 300,
    "output_path": "projects/<id>/assets/music/background.mp3"
})

comfyui_music.execute({
    "prompt": "gentle ambient electronic, 90 BPM, soft synth pads, instrumental, background underscore",
    "lyrics": "",                 # empty = instrumental
    "duration_seconds": 150,      # match the video length
    "seed": 42,
    "output_path": "projects/<id>/assets/music/background.wav"
})
```

## Duration Matching

- Generate or pick a track at the programme length. A server's maximum duration varies — read its schema.
- **Section-mapped (advanced):** for distinct acts, generate sections separately and join them in
  SoundCraft (import, crossfade 2-3 s, `bounce_mix`); use the bounce as the music asset, or let
  SoundCraft own the whole mix (`audio_mix_owner: soundcraft`).

| Video Section | Duration | Music Style |
|--------------|----------|-------------|
| Intro / hook | 8-10s | Soft, building |
| Main explanation | 90-120s | Steady, neutral |
| Key reveal | 20-30s | Intensified, fuller |
| Outro | 10-15s | Fading, gentle |

- **Looping:** prefer a longer track. If you must loop, do it in SoundCraft with a crossfade at each
  loop point and bounce it (edit command ids read live with `command_list`). Never loop with FFmpeg.
- **Stems:** for finer ducking, generate isolated stems ("soft ambient pad in C major, 80 BPM") and
  balance them in SoundCraft.

## Placement

`edit_decisions.audio.music` {`asset_id`, `volume`, `fade_in_seconds`, `fade_out_seconds`, `ducking`}
becomes FilmCraft `clip.audioGain`, `sequence.applyAudioTransition` (fades) and
`essentialSound.generateDucking` in the compose plan. EQ (the 2-4 kHz cut on the bed) is
SoundCraft work.

## Applying to storytold-video

1. **Present the music plan at proposal** — every source checked, choice recorded
2. **Match BPM to content type** using the table above — don't default to a generic query or prompt
3. **Instrumental only under narration**; include "background" or "underscore" in prompts
4. **Match duration to the video** — avoid looping when possible
5. **Record license and attribution** for every track; CC-BY credit goes to publish
6. **Approvals first** — `paid_mcp` for remote generation, `model_download` for uncached local weights
7. **Duck music 18-20 dB below narration** — see `skills/creative/sound-design.md`
8. **Cut 2-4 kHz on the music bed** in SoundCraft to clear the speech intelligibility band
9. **Test on phone speakers** — if narration disappears behind music, duck more aggressively
10. **One track per video** — avoid switching music styles mid-video unless there's a clear narrative shift
