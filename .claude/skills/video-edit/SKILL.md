---
name: video-edit
description: |
  Inspect source videos locally with ffprobe/ffmpeg before and after a FilmCraft edit: stream info, durations, frame rates, review frames and analysis audio.
  Use when: (1) Checking a source clip before planning cuts, (2) Confirming duration, resolution or frame rate for exact cut points,
  (3) Pulling analysis audio for transcription or energy analysis, (4) Sampling frames for review, (5) Checking an exported file.
  In storytold-video every edit operation (trim, concat, resize, speed, overlay, audio replacement, export) is FilmCraft work.
---

# Video Edit (source inspection)

> **storytold-video note:** FFmpeg/ffprobe are for inspection and verification only, never
> composition. FilmCraft owns trims, concatenation, reframing, speed changes, overlays, audio and the
> export (see `skills/native/filmcraft-composition.md` and the FilmCraft app card
> `skills/native/apps/filmcraft.md`; the live `command_list` names the exact commands).

## Prerequisites

Install ffmpeg (includes ffprobe):

```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt update && sudo apt install -y ffmpeg

# Verify
ffmpeg -version && ffprobe -version
```

## Quick Reference

### Get video info

```bash
ffprobe -v quiet -print_format json -show_format -show_streams video.mp4
```

### Duration, resolution and frame rate

```bash
ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 video.mp4
ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate -of csv=p=0 video.mp4
```

Use these to keep `edit_decisions` source ranges inside the real file: a range longer than the
file is a planning blocker, not something FilmCraft can fill.

### Review frames

```bash
# One frame at a cut point
ffmpeg -y -ss 00:01:45 -i video.mp4 -frames:v 1 -q:v 2 projects/<id>/review/cut_0145.jpg
```

### Analysis audio

```bash
# 16 kHz mono WAV for transcription
ffmpeg -y -i video.mp4 -vn -ac 1 -ar 16000 projects/<id>/analysis/speech.wav
```

Analysis audio feeds `transcriber`, `audio_energy` and similar tools. It never replaces the
programme audio; the mix is SoundCraft or FilmCraft work.

## Where Each Edit Operation Lives

| Operation | Where it happens in storytold-video |
|-----------|-------------------------------------|
| Trim, cut, concatenate | FilmCraft timeline, from `edit_decisions.cuts[]` |
| Reframe / resize for a platform | FilmCraft sequence size and `cuts[].transform` (scale, position, crop) |
| Speed change | `cuts[].speed`, applied as a FilmCraft clip speed |
| Image or logo overlay | `overlays[]`, placed on FilmCraft's V2 track |
| Replace or duck audio | `edit_decisions.audio` (`source_audio`, `music`), mixed in FilmCraft or SoundCraft |
| Compress / platform encode | FilmCraft export settings |

## Tips

- Probe every source before planning cut points; variable frame rate sources need a note in the edit.
- Write review frames and analysis audio under `projects/<id>/`, never next to the deliverable.
- For detailed probe recipes and flag explanations, see `references/operations.md`.
