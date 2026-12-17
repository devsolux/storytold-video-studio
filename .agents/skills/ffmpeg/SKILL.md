---
name: ffmpeg
description: Video and audio inspection and verification with FFmpeg/ffprobe (storytold-video never composes, mixes or encodes the deliverable with FFmpeg). Covers probing streams, duration and frame counts, sampling frames for review, extracting analysis audio, measuring loudness, detecting black frames, freezes and silence, decode checks, and comparing an export against platform requirements.
---

# FFmpeg/ffprobe for Inspection and Verification

> **storytold-video note:** FFmpeg and ffprobe are inspection and verification tools here, never
> composition tools. FilmCraft owns the editable timeline and the export (see
> `skills/native/filmcraft-composition.md`); SoundCraft owns the mix. Use the commands below to
> probe source media, sample frames, measure audio and check a delivered file. Write their outputs
> (frames, reports, analysis audio) under `projects/<id>/`, never next to the deliverable, and never
> hand an FFmpeg-encoded file back as the export.

## Quick Reference

### Get Video Info

```bash
# Duration in seconds
ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 input.mp4

# Full stream and container info (JSON)
ffprobe -v quiet -print_format json -show_format -show_streams input.mp4

# Resolution, frame rate, pixel format and codec of the first video stream
ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height,r_frame_rate,pix_fmt,codec_name -of json input.mp4

# Audio stream facts (sample rate, channels, codec)
ffprobe -v error -select_streams a:0 \
  -show_entries stream=codec_name,sample_rate,channels -of json input.mp4
```

### Sample Frames for Review

```bash
# One frame at a timestamp (high quality JPEG)
ffmpeg -ss 00:00:05 -i input.mp4 -frames:v 1 -q:v 2 projects/<id>/review/frame_005.jpg

# One frame every 2 seconds
ffmpeg -i input.mp4 -vf "fps=1/2" -q:v 3 projects/<id>/review/frame_%04d.jpg

# Contact sheet: 4x4 grid of evenly spaced frames
ffmpeg -i input.mp4 -vf "fps=1/5,scale=480:-2,tile=4x4" -frames:v 1 projects/<id>/review/contact.jpg
```

Prefer the `frame_sampler` tool when the pipeline asks for sampled frames; it records what it
sampled.

### Extract Analysis Audio

Audio pulled out for transcription, energy analysis or beat/section detection is an analysis input,
not a deliverable.

```bash
# 16 kHz mono WAV for speech-to-text
ffmpeg -i input.mp4 -vn -ac 1 -ar 16000 projects/<id>/analysis/speech.wav

# Full-rate WAV for audio_energy / section analysis
ffmpeg -i input.mp4 -vn -c:a pcm_s16le projects/<id>/analysis/source.wav
```

### Measure Loudness

```bash
# Integrated loudness (LUFS), loudness range and true peak of an export
ffmpeg -hide_banner -i final.mp4 -af ebur128=peak=true -f null - 2>&1 | tail -n 12
```

Compare the result with the delivery target (for example around -14 LUFS integrated for most
streaming platforms, true peak at or below -1 dBTP). If it is off, fix the mix in SoundCraft or
FilmCraft and export again; do not normalise the deliverable with FFmpeg.

### Detect Black Frames, Freezes and Silence

```bash
# Black frames (e.g. a missing clip rendered as black)
ffmpeg -hide_banner -i final.mp4 -vf "blackdetect=d=0.2:pix_th=0.10" -an -f null - 2>&1 | grep blackdetect

# Frozen video (a still where motion was promised)
ffmpeg -hide_banner -i final.mp4 -vf "freezedetect=n=0.003:d=1" -an -f null - 2>&1 | grep freeze

# Silence gaps in the mix
ffmpeg -hide_banner -i final.mp4 -af "silencedetect=noise=-45dB:d=0.75" -vn -f null - 2>&1 | grep silence
```

### Decode Check

```bash
# Decode the whole file and print only errors; empty output means it decodes cleanly
ffmpeg -v error -i final.mp4 -f null - 2>&1 | head -20

# Confirm the expected streams exist
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of csv=p=0 final.mp4
ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of csv=p=0 final.mp4
```

### Frame Count and Exact Timing

```bash
# Decoded frame count (slow but exact)
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 input.mp4

# Keyframe timestamps (useful when a source range looks off)
ffprobe -v error -select_streams v:0 -skip_frame nokey -show_entries frame=pts_time -of csv=p=0 input.mp4
```

### Compare Two Renders

```bash
# Side-by-side still for a visual diff at the same timestamp
ffmpeg -ss 10 -i a.mp4 -ss 10 -i b.mp4 \
  -filter_complex "[0:v][1:v]hstack=inputs=2" -frames:v 1 projects/<id>/review/compare_010.jpg

# Objective similarity (SSIM) between two renders of the same length and size
ffmpeg -i a.mp4 -i b.mp4 -lavfi ssim -f null - 2>&1 | tail -n 1
```

## Verifying an Export Against Platform Requirements

Use ffprobe to check that the file FilmCraft exported meets the target platform. If it does not,
change the FilmCraft sequence or export settings and export again.

| Platform | Max Resolution | Max Size | Max Duration | Audio |
|----------|---------------|----------|--------------|-------|
| YouTube | 8K | 256GB | 12 hours | AAC 48kHz |
| Twitter/X | 1920x1200 | 512MB | 140s | AAC 44.1kHz |
| LinkedIn | 4096x2304 | 5GB | 10 min | AAC 48kHz |
| Instagram Feed | 1080x1350 | 4GB | 60s | AAC 48kHz |
| Instagram Reels | 1080x1920 | 4GB | 90s | AAC 48kHz |
| TikTok | 1080x1920 | 287MB | 10 min | AAC |

```bash
# Duration and size in one line
ffprobe -v error -show_entries format=duration,size -of csv=p=0 final.mp4

# Web playback readiness: H.264, yuv420p, moov atom at the front
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,pix_fmt -of csv=p=0 final.mp4
ffprobe -v trace final.mp4 2>&1 | grep -m2 -E "type:'(moov|mdat)'"   # moov before mdat = faststart
```

## Common Findings

| Finding | Likely cause | Where to fix |
|---------|--------------|--------------|
| Odd width or height | Sequence size not even | FilmCraft sequence settings |
| Won't play in a browser | Wrong codec or pixel format | FilmCraft export preset |
| Audio drifts from picture | Variable frame rate source | Re-check the source; conform in FilmCraft |
| Black or frozen stretch | Missing or offline media | FilmCraft relink, then export again |
| Loudness off target | Mix levels | SoundCraft or FilmCraft audio, then export again |
| "Invalid data" on a source | Corrupted input | Re-download or re-record the source |

## Error Handling

```bash
# Check whether a probe succeeded
ffprobe -v error input.mp4 && echo "Readable" || echo "Unreadable: check the path or the file"
```

| Error | Cause | Fix |
|-------|-------|-----|
| "No such file" | Input path wrong | Check the path, quote paths with spaces |
| "Invalid data" | Corrupted input | Re-download or re-record the source |
| "decoder not found" | Missing codec | Install FFmpeg with full codecs |
| Empty probe output | Wrong stream selector | Drop `-select_streams` and inspect all streams |
