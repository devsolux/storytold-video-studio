# Inspection Reference

Detailed ffprobe/ffmpeg inspection recipes. Each section shows the command, explains key flags, and
lists common variations. Edit operations are FilmCraft work in storytold-video; nothing here writes
the deliverable.

---

## info

Get full metadata about a video file using ffprobe.

```bash
ffprobe -v quiet -print_format json -show_format -show_streams video.mp4
```

**Key flags:**
- `-v quiet` — suppress banner/log noise, output only the requested data.
- `-print_format json` — output as JSON (easy to parse). Also accepts `csv`, `flat`, `ini`.
- `-show_format` — container-level info: duration, bitrate, format name, size.
- `-show_streams` — per-stream info: codec, resolution, frame rate, sample rate, channels.

**Variations:**
```bash
# Duration only (seconds, as plain text)
ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 video.mp4

# Resolution only
ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=s=x:p=0 video.mp4

# Frame rate (compare r_frame_rate and avg_frame_rate to spot variable frame rate)
ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate,avg_frame_rate -of csv=p=0 video.mp4
```

---

## frames

Sample frames for review.

```bash
# One frame at a timestamp
ffmpeg -y -ss 00:00:30 -i video.mp4 -frames:v 1 -q:v 2 projects/<id>/review/frame_0030.jpg
```

**Key flags:**
- `-ss` before `-i` — fast seek to the timestamp.
- `-frames:v 1` — write a single frame.
- `-q:v 2` — high JPEG quality (2-5 is typical).

**Variations:**
```bash
# One frame every 5 seconds
ffmpeg -y -i video.mp4 -vf "fps=1/5" -q:v 3 projects/<id>/review/frame_%04d.jpg

# Contact sheet of 16 frames
ffmpeg -y -i video.mp4 -vf "fps=1/10,scale=480:-2,tile=4x4" -frames:v 1 projects/<id>/review/contact.jpg
```

---

## extract-audio

Extract an analysis copy of the audio track (for transcription, energy or section analysis).

```bash
ffmpeg -y -i video.mp4 -vn -ac 1 -ar 16000 projects/<id>/analysis/speech.wav
```

**Key flags:**
- `-vn` — disable video (audio only output).
- `-ac 1 -ar 16000` — mono 16 kHz, what speech-to-text expects.

**Variations:**
```bash
# Full-rate lossless WAV for energy / section analysis
ffmpeg -y -i video.mp4 -vn -acodec pcm_s16le projects/<id>/analysis/source.wav
```

---

## check

Confirm a file decodes cleanly and carries the expected streams.

```bash
# Prints only decode errors; empty output means the file decodes cleanly
ffmpeg -v error -i video.mp4 -f null - 2>&1 | head -20

# Is there an audio stream?
ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of csv=p=0 video.mp4
```
