# Subtitle Sync Skill

## When to Use

Use the `subtitle_gen` tool to convert transcript data (from `transcriber`) into properly timed
subtitle files. This skill covers timing strategy, cue formatting and readability for vertical and
horizontal video, and how the file reaches the deliverable: FilmCraft imports it with
`captions.import` and burns it in at export (`style: "burn"`) or keeps it as a sidecar
(`style: "sidecar"`).

## Tool

| Tool | Capability |
|------|-----------|
| `subtitle_gen` | Generate SRT, VTT, or caption JSON from word-level timestamps |

## Output Formats

| Format | Extension | Use Case |
|--------|-----------|----------|
| SRT | `.srt` | Universal: FilmCraft `captions.import`, players, YouTube upload |
| VTT | `.vtt` | Web-native: HTML5 video, browser playback, `captions.import` |
| Caption JSON | `.json` | Word-level data for QA, or for authoring caption plates by hand |

## From File to Deliverable

1. `transcriber` -> word timestamps; `subtitle_gen` -> `projects/<id>/assets/subtitles.srt` (or `.vtt`).
2. The edit writes `subtitles: {enabled: true, source: "<that file>", style: "burn" | "sidecar"}`.
3. `video_compose` `plan` turns it into a FilmCraft `captions.import` step; with `burn` the export
   sets `burnCaptions` (live-verified command; burn-in not yet exercised end to end, so look at the
   spot frames).
4. FilmCraft draws the captions with its own caption styling. Its styling controls are not
   documented in the app card: read what the live app offers (`command_list`, `sequence_inspect`)
   and judge the result on rendered frames, never from parameters alone.

**Animated word-by-word captions (word pop, karaoke highlight boxes) have no native route.** Say so at proposal and offer the alternatives: accept FilmCraft's caption look, or
author animated caption plates in EffectCraft or AniCraft and place them on V2 (atelier work, more
iteration). `subtitle_gen` `highlight_style: "word_by_word"` only emits one plain cue per word, and
`"karaoke"` uses SRT bold tags whose rendering in FilmCraft is unconfirmed: check a frame before
relying on either. Captions use FilmCraft's caption style: `subtitles` styling fields (`font`,
`font_size`, `color`, `outline_color`, `background`, `position`, `max_words_per_line`) are reported in
the plan's `unapplied` list, not applied.

## Cue Length by Format

### Vertical Short-form (TikTok, Reels, Shorts)

- **Max 3-4 words per cue**: screen is narrow, text must be large enough to read
- **Max 20 characters per line**: prevents wrapping on narrow screens
- Subtitles are **mandatory** (most viewers watch muted)

### Horizontal Standard (YouTube, web)

- **Max 6-8 words per cue**: wider screen accommodates more text
- **Max 42 characters per line**: standard broadcast limit

### General Rules

- Average viewer reads ~15 characters/second
- Minimum display time: 0.5 seconds per cue
- Maximum display time: 5 seconds per cue

Set these with `subtitle_gen` `max_words_per_cue` and `max_chars_per_line`.

## Readability Targets (judge on rendered frames)

Whatever styling controls FilmCraft exposes, aim for:

| Target | Vertical (1080x1920) | Horizontal (1920x1080) |
|--------|----------------------|------------------------|
| Text height | about 6% of frame height per line; near 10% it starts to fill the frame | about 6-7% of frame height per line |
| Lines per cue | 1-2 | 1-2 |
| Position | bottom center, clear of platform UI (keep the lowest ~12% free) | bottom center, inside the lower title-safe area |
| Contrast | white text with a dark outline or shadow, or a translucent box | same |

### Common Mistakes

- **Text too large on vertical:** fills the centre of a 9:16 frame and covers faces.
- **Too many words per cue on vertical:** 5+ words become multi-line blocks over the subject.
- **Captions under platform UI:** the bottom strip of a Short or Reel is covered by buttons and the caption bar.
- **Doubled text:** a caption repeating an on-screen title that the narration is reading at the same moment. Decide once per piece whether captions add meaning or are accessibility subtitles.

## Timing Best Practices

### Alignment with Speech

- Cue start must match word onset (not before the speaker starts)
- Cue end should extend ~200ms past the last word for comfortable reading
- Never let a cue linger into the next speaker's turn
- Captions are timed against the narration file; if the edit moves narration segments, regenerate
  or offset the file so cue times match the timeline

### Word Boundary Grouping

The `subtitle_gen` tool groups words respecting `max_words_per_cue` and
`max_chars_per_line`. When word timestamps are unavailable, it falls back
to segment-level timing with even distribution.

## Quality Checklist

- [ ] Every spoken word appears in a subtitle cue
- [ ] No cue exceeds the character limit for the target format
- [ ] Subtitles are in the bottom safe area and never cover a face
- [ ] Text is readable on mobile at native resolution (checked on exported frames)
- [ ] Timing matches speech: no early or late cues, including after edit changes
- [ ] Cues don't overlap each other
- [ ] Outline, shadow or box gives sufficient contrast against every background in the piece
- [ ] Burned captions are visible in the export's spot frames; sidecar files ship next to the export
- [ ] Word-by-word animated styling was not promised unless caption plates are planned in EffectCraft/AniCraft
