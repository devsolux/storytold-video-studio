# Video Editing Skill

## When to Use

Apply this skill when making editorial decisions for talking-head content:
where to cut, what to remove, how to pace, and how to structure the final edit.

## Tools

| Tool | Role |
|------|------|
| `transcriber` | Analyze speech for filler words, dead air, false starts (word timestamps) |
| SoundCraft `edit.strip_silence_preview` | Find silent spans without changing anything (card-documented, needs live confirmation) |
| `frame_sampler` | Sample frames to evaluate visual quality at potential cut points |
| `video_compose` (`plan` / `preflight` / `verify`) | Turn the approved cut list into FilmCraft calls and verify the export |
| FilmCraft `timeline.place`, `clip.speedDuration` | Execute the cuts in exact frames and speed changes (live-verified) |

The cut list lives in `edit_decisions` (`render_runtime: "native"`); FilmCraft assembles and
exports it. Never cut or concatenate with FFmpeg.

## Editing Principles for Talking Heads

### What to Cut

1. **Filler words:** "um", "uh", "like", "you know" — cut at word boundaries using word timestamps.
2. **False starts:** When the speaker restarts a sentence, keep only the final take.
3. **Dead air:** Silence longer than 1.5 seconds should be trimmed to ~0.5 seconds.
4. **Off-topic tangents:** If the speaker wanders, cut to the next relevant segment.
5. **Repeated points:** Keep the best delivery, remove redundant takes.

### What NOT to Cut

- **Breath pauses:** Natural 0.3-0.8 second pauses between sentences. These sound natural.
- **Emphasis pauses:** Intentional pauses for dramatic effect.
- **Reactions and transitions:** Verbal bridges like "So..." or "Now..." that provide flow.

### Cut Technique

- **J-cut:** Audio from the next segment starts ~0.5s before the visual cut. Makes transitions feel smooth.
- **L-cut:** Audio from the current segment continues ~0.5s after the visual cut. Maintains continuity.
- **Hard cut:** Instant transition. Use at major topic changes.

J/L cuts need the speech as its own audio asset (narration segments offset from the picture cuts);
see `skills/creative/video-stitching.md`.

### Pacing

- **Short-form (< 60s):** Aggressive cuts. Minimal dead air. High energy.
- **Medium-form (1-10 min):** Balanced. Keep natural pauses for breathing room.
- **Long-form (> 10 min):** Let scenes breathe. Only cut obvious problems.

## Edit Decision Structure

The `edit_decisions` artifact (`render_runtime: "native"`, plus the locked `renderer_family`,
`composition_mode` and `metadata.delivery_promise`) should include:

- **cuts:** Ordered segments to keep (`source`, `in_seconds` / `out_seconds`, `speed`, `transition_in` / `transition_out`, `reason`)
- **overlays:** Timed V2 placements (images, VectorCraft diagrams, lower-third plates) with position and opacity
- **subtitles:** `enabled`, `source` (SRT/VTT from `subtitle_gen`), `style` (`burn` or `sidecar`)
- **audio.music:** Background music settings (`asset_id`, `volume`, `ducking`, fades)
- **audio.narration / audio.sfx:** Separate speech segments and sound effects when used

## Quality Checklist

- [ ] No visible jump cuts (smooth transitions between segments)
- [ ] Audio doesn't pop or click at cut points
- [ ] Pacing matches the content energy and target platform
- [ ] Speaker's face is never covered by overlays
- [ ] All cuts are at word boundaries (not mid-word)
- [ ] `video_compose` `verify` passed (no offline media, duration matches the plan)
