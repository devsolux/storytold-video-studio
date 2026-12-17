# FFmpeg/ffprobe Inspection Reference

In storytold-video FFmpeg and ffprobe inspect and verify media. FilmCraft owns the timeline and the
export; nothing here produces the deliverable.

## ffprobe Basics

| Option | Purpose | Example |
|--------|---------|---------|
| `-v error` | Print errors only | `ffprobe -v error ...` |
| `-select_streams` | Pick a stream | `-select_streams v:0`, `-select_streams a:0` |
| `-show_entries` | Choose fields | `-show_entries stream=width,height` |
| `-show_format` / `-show_streams` | Full container / stream dump | with `-print_format json` |
| `-count_frames` | Decode to count frames | slow but exact |
| `-of` | Output format | `-of csv=p=0`, `-of json` |

## Analysis Filters

Run these with `-f null -` so nothing is written; read the results from stderr.

| Filter | Purpose | Example |
|--------|---------|---------|
| `ebur128` | Loudness (LUFS, LRA, true peak) | `-af ebur128=peak=true` |
| `volumedetect` | Mean and max volume | `-af volumedetect` |
| `silencedetect` | Silence gaps | `-af silencedetect=noise=-45dB:d=0.75` |
| `blackdetect` | Black stretches | `-vf blackdetect=d=0.2:pix_th=0.10` |
| `freezedetect` | Frozen picture | `-vf freezedetect=n=0.003:d=1` |
| `scdet` | Scene-change scores | `-vf scdet=threshold=10` |
| `ssim` / `psnr` | Compare two renders | `-lavfi ssim` |
| `signalstats` | Luma/chroma ranges | `-vf signalstats,metadata=print` |

## Frame Sampling Filters

| Filter | Purpose | Example |
|--------|---------|---------|
| `fps` | Sample rate | `fps=1/2` (one frame every 2 s) |
| `scale` | Shrink for review | `scale=480:-2` |
| `tile` | Contact sheet | `tile=4x4` |
| `hstack` | Side-by-side comparison still | `[0:v][1:v]hstack=inputs=2` |

## Useful Patterns

### Get Duration in Seconds

```bash
ffprobe -v error -show_entries format=duration -of csv=p=0 input.mp4
```

### Get Resolution

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 input.mp4
```

### Get Frame Rate

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate,avg_frame_rate -of csv=p=0 input.mp4
```

A difference between `r_frame_rate` and `avg_frame_rate` usually means a variable frame rate
source; note it before planning exact cut points.

### Get Frame Count

```bash
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of csv=p=0 input.mp4
```

### Review Still

```bash
# At a specific time, best quality
ffmpeg -ss 00:00:05 -i input.mp4 -frames:v 1 -q:v 2 projects/<id>/review/still.jpg
```

## Container Facts

| Format | Extension | Notes |
|--------|-----------|-------|
| MP4 | .mp4 | Universal web and mobile delivery |
| MOV | .mov | Apple ecosystem, ProRes |
| WebM | .webm | Web (VP9/AV1) |
| MKV | .mkv | Archive, multiple streams |
| GIF | .gif | No audio |

When a probe shows the wrong codec, size, frame rate or pixel format on an export, change the
FilmCraft sequence or export settings and export again.
