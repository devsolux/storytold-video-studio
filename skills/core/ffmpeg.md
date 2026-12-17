# FFmpeg / ffprobe Skill (Inspection and Verification Only)

## When to Use

Use FFmpeg and ffprobe to **look at media**, never to make the deliverable. In storytold-video
FilmCraft owns the editable timeline and the final export (`skills/native/filmcraft-composition.md`);
SoundCraft owns a bounced mix when it is the mix owner. FFmpeg is the independent reader that checks
their work and the sources that go into it:

- probing sources before planning: streams, duration, frame rate, resolution, audio layout;
- probing the export after `file.exportMedia` (the `probe` gate of `video_compose` `verify` runs ffprobe);
- measuring loudness of narration, music and the finished export;
- grabbing frames for review, detecting scene boundaries and energy sections.

Never use FFmpeg for cutting, trimming, concatenation, speed changes, overlays, caption burn-in,
mixing, ducking, colour grading, re-encoding or any other step that produces a file the viewer will
see or hear. Those jobs are native app work; the mapping is in
`docs/CAPABILITY_MATRIX.md` (cuts and transitions: FilmCraft `timeline.place` +
`sequence.applyVideoTransition`; overlays: V2 + `effects.setParam`; captions: `captions.import`;
mix: FilmCraft audio tracks or a SoundCraft `bounce_mix`; grade: FilmCraft colour effects; encode:
`file.exportMedia` through `export_overrides`). A shell `ffmpeg` command that writes media for the
deliverable is a contract violation even when it would be faster.

## Tools That Use FFmpeg / ffprobe

| Tool | What it inspects |
|------|------------------|
| `audio_probe` | Duration, format and codec of audio/video files before planning |
| `visual_qa` | `probe` (resolution, duration, audio_present, pixel_format, file_size), `review` (frames for a look), `audio_levels` (mean/max volume) |
| `frame_sampler` | Review frames at timestamps, intervals or scene boundaries |
| `scene_detect` | Shot boundaries in sources and references |
| `audio_energy` | Per-second momentary loudness (EBU R128): quiet intros, energy sections, music offsets |
| `video_compose` `verify` | ffprobe of the export: size, frame rate, frame count (±1), audio streams, sample rate |

Prefer these tools to raw commands: they write results under `projects/<id>/` and the board sees
them. A raw ffprobe call is fine for a one-off question; it must not write into the project's
deliverable paths.

## Key Patterns

### Probe sources before they enter the plan

```bash
ffprobe -v error -show_entries format=duration:stream=index,codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,sample_rate,channels -of json input.mp4
```

- **Duration**: `video_compose` `plan` blocks a source range longer than the file (FilmCraft pads
  instead of failing), so know real durations before writing `in_seconds` / `out_seconds`.
- **Frame rate**: compare `avg_frame_rate` with `r_frame_rate`. A mismatch usually means variable
  frame rate (phones, screen recordings). Note it in the source review; FilmCraft snaps clips to the
  sequence frame grid, so check motion smoothness with `render_frame` / spot frames.
- **Resolution trap**: free stock often ships at 640x360 or 960x540 even when a larger tier was
  requested. A low-resolution clip placed full-frame looks soft; one padded to fit looks like a small
  picture in a black box. Probe every source, report low-resolution clips at the asset stage, and
  plan to scale to **cover** (FilmCraft motion scale, cropping the overflow), not fit-and-pad, or
  replace the clip.
- **Audio layout**: mono vs stereo, sample rate. The plan's sequence sample rate is checked again
  on the export.

### Verify the export independently

`video_compose` `verify` already probes the export; read its gates rather than re-deriving them.
For an extra look:

```bash
ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=width,height,avg_frame_rate,nb_read_frames -of json renders/final.mp4
```

A missing audio stream, a frame count off by more than one frame, or the wrong size is a failed
export, whatever the job status said. Offline media (MEDIA NOT FOUND slates) does not show up in a
probe: it is caught by FilmCraft's `offlineMedia` list and `media.findMissing`, which is why the
probe is never the only gate.

### Loudness measurement

Measure, do not "fix", with FFmpeg:

```bash
ffmpeg -hide_banner -nostats -i renders/final.mp4 -af ebur128=peak=true -f null -
```

The summary gives integrated loudness, loudness range and true peak. If the numbers are off,
correct them where the mix lives (FilmCraft `clip.audioGain`, or SoundCraft `bounce_mix` with
normalize, which also reports LUFS and true peak) and export again.

| Platform | Target LUFS | Loudness Range |
|----------|-------------|----------------|
| Social media (TikTok, Reels) | -14 LUFS | 5-7 LU |
| YouTube | -14 to -16 LUFS | 7-11 LU |
| Podcast | -16 LUFS | 7-11 LU |
| Broadcast | -24 LUFS | 7 LU |

Keep true peak at or below -1 dBTP for web delivery.

### Frames for review

Use `frame_sampler` (or the plan's `spot_frames` rendered by FilmCraft `render_frame`) and look at
the images: text legibility, faces not covered by captions, no black or placeholder frames, grade
consistent across shots. A sampled frame from the export is evidence; a frame from the source is
not evidence about the export.

## Quality Checklist

- [ ] FFmpeg/ffprobe were used only to read media; no deliverable file was written by FFmpeg
- [ ] Every source was probed (duration, frame rate, resolution, audio) before its range entered `edit_decisions`
- [ ] Low-resolution or variable-frame-rate sources were reported at the asset stage, not discovered at export
- [ ] The export passed `video_compose` `verify` (status `verified`), including the ffprobe gate
- [ ] Audio stream present when the plan has audio; sample rate matches the sequence
- [ ] Integrated loudness and true peak measured on the export and within the platform target
- [ ] Review frames sampled from the export and actually looked at
- [ ] Captions sit in the lower safe area and never cover a face (checked on frames, not assumed)
