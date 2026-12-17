# Talking Head Generation Usage

> Sources: SadTalker paper (Zhang et al. 2023), MuseTalk documentation, existing Layer 2 skills
> at `skills/creative/face-restore-usage.md` and `skills/creative/enhancement-strategy.md`

## Quick Reference Card

```
LOCAL TOOL:       talking_head (SadTalker; model sadtalker | musetalk)
REMOTE:           host MCP capability `avatar` (admitted server only)
INPUT:            One face photo + one audio file → animated talking video
EXPRESSION:       expression_scale=1.0 (0.5 = subtle, 1.5 = expressive)
STILL MODE:       false (true = mouth-only animation, head stays fixed)
PREPROCESS:       crop (default — crops face, animates, pastes back)
KEY RULE:         Generate audio FIRST, then pass to talking_head
```

## When to Use the talking_head Tool

| Scenario | Use talking_head? |
|----------|-------------------|
| Avatar spokesperson video from a single photo | Yes |
| Personalized message — animate a headshot with custom narration | Yes |
| No video footage exists but a photo is available | Yes |
| Multi-language avatar — same face, different audio tracks | Yes |
| Existing video footage needs processing | No — use the talking-head pipeline |
| Lip-syncing existing video to new audio | No — use the `lip_sync` tool |

## Local vs Remote

`talking_head` runs locally (GPU). If its weights are not cached, downloading them needs a
`model_download` approval at Execute. When the brief needs more than SadTalker/MuseTalk can give
(full-body avatars, studio presenters), use host MCP capability `avatar` only if an admitted
server offers it under the user's policies (`no_paid`, `local_only`, `no_external_asset_transfer`,
`fully_offline`; unknown cost is never free). Paid use needs a `paid_mcp` approval; uploading the
user's photo or voice needs an `external_asset_transfer` approval. Announce server, model, reason
and sample vs batch before the call.

## Input Requirements

### Photo

- Clear, front-facing face with good lighting
- Minimum resolution: 256x256px
- Best results: 512x512 or larger
- Neutral expression, direct eye contact
- Avoid: extreme angles, accessories covering the face (large sunglasses, masks), multiple faces in the image

### Audio

- Clean speech audio — WAV or MP3
- Sample rate: 16kHz or higher
- Audio duration determines output video duration
- Clean the speech before feeding it in (SoundCraft clean-up bounce) — clean audio produces cleaner lip sync

## Model Selection

| Model | Strengths | Weaknesses |
|-------|----------|------------|
| sadtalker | Natural head motion, good expression range, well-tested | Can struggle with extreme expressions |
| musetalk | Higher quality lip sync, sharper mouth region | More constrained head motion |

**Default to `sadtalker`** unless lip sync precision is the top priority.

## Settings Reference

### Preprocess Modes

| Mode | What It Does | When to Use |
|------|-------------|-------------|
| `crop` | Crops face region, animates, pastes back into original frame | Default — best for headshots and portraits |
| `resize` | Resizes full input to model dimensions | When you want full-frame output at model resolution |
| `full` | No preprocessing — input passed directly | Advanced — input must already be correctly sized for the model |

### expression_scale Tuning

| Value | Effect | Use Case |
|-------|--------|----------|
| 0.5 | Subtle, minimal head movement | Corporate, formal, conservative |
| 0.7 | Calm, professional | Business presentations, news-style |
| 1.0 | Natural conversational (default) | General-purpose, explainers |
| 1.5 | Expressive, energetic | Social media, engaging content |
| >1.5 | Risk of artifacts | Avoid unless intentionally stylized |

### still_mode

| Value | Effect | Use Case |
|-------|--------|----------|
| `false` (default) | Head moves naturally while speaking | More realistic, conversational feel |
| `true` | Only mouth animates, head stays fixed | Formal/corporate look, or when head motion causes artifacts |

## Common Workflows

Narration comes from `tts_selector` (ranks local tools such as `piper_tts`; when nothing local
fits it returns `{"route": "host_mcp", "capability": "tts"}` — then pick an admitted server), from
host MCP `tts`, or from a recorded voice-over.

### 1. Avatar Spokesperson

```
photo + narration → talking_head (or host MCP `avatar`) → optional face_restore → FilmCraft assembly
```

Generate speech from the script, animate the photo, restore the face only if it is degraded, then
place it on the FilmCraft timeline through `video_compose` plan/preflight/verify.

### 2. Multi-Language Avatar

```
photo + narration per language → talking_head per language → one FilmCraft sequence per variant
```

Same face photo, different audio tracks per language. Each produces a separate talking-head video for localized content.

### 3. Quick Social Content

```
headshot + script → piper_tts → talking_head → subtitle_gen (SRT) → FilmCraft captions.import
```

Fast, fully local turnaround: speech, animation and captions, assembled in FilmCraft.

### 4. Photo-to-Explainer

```
talking_head output (V1) + VectorCraft diagrams / screen recordings (V2) → FilmCraft
```

Use the talking-head video as the presenter layer; place diagrams, charts or screen recordings on
V2 with `timeline.place` + `effects.setParam` (position/scale/opacity).

## Quality Checklist

Before accepting talking_head output, verify:

- [ ] Lip movements match the audio naturally
- [ ] Head motion looks organic, not robotic
- [ ] No visual artifacts around face edges or jaw
- [ ] Eyes blink naturally (not frozen or blinking too fast)
- [ ] Output resolution is acceptable for the target platform
- [ ] Expression intensity matches the tone of the narration

## Applying to storytold-video

When using the `talking_head` tool:

1. **Generate audio FIRST** (via `tts_selector`, `piper_tts`, host MCP `tts`, or a recording), then pass it to talking_head
2. **Use `expression_scale=1.0` as baseline** — only increase for high-energy content
3. **Polish lightly afterwards** — `face_restore` only for degraded faces; skin/sharpen/colour polish is a FilmCraft effect on the clip (`effects.list` → `effects.apply` / `effects.setParam`; card-documented, needs live confirmation)
4. **For corporate/professional content**, use `still_mode=true` and `expression_scale=0.7`
5. **Source photo quality directly impacts output quality** — use the best available photo
6. **Crop mode is the safest default** — only use `resize` or `full` if crop produces bad framing
7. **Preview a 5-second clip before generating the full video** — catch artifacts early
8. **Fallback strategy:** if SadTalker is unavailable but Wav2Lip is, make a short static clip of the photo (a still placed for the narration length in FilmCraft and exported) and lip-sync it with the `lip_sync` tool; say so at proposal, it is a visible downgrade
