# WhisperX / Transcription Skill

## When to Use

Use the `transcriber` tool (local faster-whisper, optional WhisperX diarization) whenever you
need to convert speech to text from audio or video files. This is the entry point for all
transcript-dependent workflows: subtitle generation (`subtitle_gen` -> SRT/VTT -> FilmCraft
`captions.import`), edit decisions based on spoken content, scene analysis from dialogue, and the
post-export check that narration in the rendered file matches the script.

## Tool

| Tool | Capability |
|------|-----------|
| `transcriber` | Speech-to-text with word timestamps, language detection, optional diarization |

Other routes, when the local tool does not fit: the kept speech-to-text tools (`azure_stt`,
`mistral_stt`, `dashscope_asr`, remote services the registry reports with their own status), or a
host MCP capability `transcription` the user connected and the policies admit. Sending the user's
audio to a remote service needs an `external_asset_transfer` approval. FilmCraft's in-app
transcription model is a `native_download` approval and is never part of a composition plan.

## How It Works

1. **Model loading:** faster-whisper loads the specified model size (tiny through large-v3). Defaults to `base` for speed. Use `large-v3` for production quality. Weights that are not cached yet are a download: announce the size and get a `model_download` approval at Execute (`src/storytold_video/state/model_downloads.py` lists what each call would fetch).
2. **Transcription:** VAD filter removes silence. Word-level timestamps are always enabled.
3. **Diarization (optional):** WhisperX alignment + pyannote speaker diarization assigns speaker labels. It needs the optional `whisperx` package and the pyannote and alignment weights (more downloads, same approval rule).

## Model Size Guide

| Model | RAM | Speed (CPU) | Quality | When to Use |
|-------|-----|-------------|---------|-------------|
| `tiny` | ~1 GB | ~10x real-time | Low | Quick drafts, iteration |
| `base` | ~1 GB | ~5x real-time | Good | Default for development |
| `small` | ~2 GB | ~3x real-time | Better | Short content |
| `medium` | ~5 GB | ~1.5x real-time | High | Important content |
| `large-v3` | ~10 GB | ~0.5x real-time | Best | Final production |

## Key Patterns

### Choosing When to Diarize

- **Single speaker (talking head):** Skip diarization — it adds latency with no benefit.
- **Multiple speakers (interview, podcast):** Enable diarization to label who said what.
- **Diarization requires** `whisperx` and its weights. If they are unavailable, the tool proceeds without speaker labels: say so, and treat installing them as a proposal for the user, never an automatic step.

### Word Timestamps for Subtitles

The transcriber produces word-level timestamps with confidence scores. The `subtitle_gen` tool consumes these directly:

```
word_timestamps: [
  {"word": "Hello", "start": 0.5, "end": 0.8, "probability": 0.95},
  {"word": "world", "start": 0.9, "end": 1.2, "probability": 0.92},
  ...
]
```

### Language Detection

- Pass `language: null` to auto-detect (adds ~1s overhead).
- Pass an explicit ISO 639-1 code (`en`, `es`, `ja`, etc.) when you know the language.

## Quality Checklist

- [ ] Transcript text is accurate (spot-check 3-5 segments)
- [ ] Word timestamps align with actual speech when played back
- [ ] No missing segments or large gaps in the transcript
- [ ] Language was correctly detected (if auto)
- [ ] Speaker labels are correct (if diarization was used)
- [ ] Any model download was announced and approved before it ran
- [ ] Post-export: a transcript of the exported file covers the scripted narration (word count and last scripted line present)
