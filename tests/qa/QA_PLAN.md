# Quality Validation Plan

## Purpose

Run the QA scripts, inspect real outputs (see images, listen to audio, watch video), find gaps, fix
them. This is the gate before a release is called "verified".

## Test Scripts

| Script | What it tests | Keys / apps needed | Cost |
|--------|---------------|--------------------|------|
| `test_07_playbook_intelligence.py` | `playbook_loader.py` design intelligence: contrast, harmony, colour-blind safety, type scale, accessibility audit across the playbooks | None (pure Python) | $0 |
| `test_08_end_to_end.py` | animated-explainer pipeline from research to a native FilmCraft composition plan (`video_compose` `plan`), with checkpoints, schemas and cost tracking at each stage | None (ffmpeg-generated fixtures; FFmpeg only creates and probes the fixtures) | $0 |

Generated assets (narration, stills, music, clips) come from local tools or admitted host MCP
servers, so they are checked per project with the inspection protocol below. Mixing, compositing
and export are FilmCraft operations, validated against a live FilmCraft connection with
`video_compose` `preflight` and `verify`.

## Inspection Protocol

For each output:
1. **Audio files**: Use `ffprobe` for format/duration/channels, then LISTEN (play in media player or use Whisper to verify content matches prompt)
2. **Image files**: Use `ffprobe` for dimensions, then VIEW (open image, check composition, text readability, style match)
3. **Video files**: Use `ffprobe` for resolution/fps/duration/codec, then WATCH (check A/V sync, transitions, subtitle timing)
4. **Design intelligence**: Run against every playbook, verify contrast ratios match manual calculation, check CVD warnings are accurate

## Known Risk Areas

| Area | Risk | How to Validate |
|------|------|-----------------|
| TTS voice selection | Default voice may not match playbook mood | Test with multiple voices, compare against playbook `voice_style` |
| Image gen consistency | Outputs vary widely per prompt | Test with playbook `image_prompt_prefix` prepended |
| Music duration alignment | Music may not match narration duration | Compare the music file's duration with the narration's; `audio.music.loop` is refused, so supply a long enough bed |
| Audio ducking timing | Ducking may cut music too aggressively | Inspect waveform: music should duck ~6dB under speech, recover smoothly |
| FilmCraft transitions | A transition named in the edit may have no FilmCraft match | Plan blocks it; check `effects.list` live before approving |
| Subtitle burn-in | Font size/position may clip on mobile formats | Test with 9:16 (TikTok) and 16:9 (YouTube) profiles |
| Native export | A finished job or non-empty file is not proof | `video_compose verify`: reopen the project, check offline media, spot frames |
| Playbook contrast | Edge cases in dark-on-dark or light-on-light themes | Test with every playbook + a deliberately low-contrast custom one |

## Run Order

From the repository root:

```bash
# Intelligence validation (no API calls)
python tests/qa/test_07_playbook_intelligence.py

# Full pipeline to the native composition plan
python tests/qa/test_08_end_to_end.py
```

## Success Criteria

- [ ] Narration samples: clear speech, correct content, no artifacts, ≥44.1kHz
- [ ] Images: match prompt intent, correct dimensions, no watermarks, good composition
- [ ] Music tracks: match mood prompt, correct duration (±2s), no abrupt cuts
- [ ] FilmCraft export (live): speech clearly above music, ducking smooth, A/V sync within 50ms, `verify` passes
- [ ] Playbook intelligence: every playbook passes a11y, contrast ratios within 0.1 of manual calc
- [ ] End-to-end: 60-second explainer plans natively without blockers, all stages through edit checkpoint correctly
