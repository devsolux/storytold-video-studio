# Face Restoration Usage

> Sources: GFPGAN documentation, CodeFormer paper (Zhou et al. 2022), Real-ESRGAN upsampling docs,
> existing Layer 2 skill at `skills/creative/enhancement-strategy.md`

## Quick Reference Card

```
TOOL:             face_restore (local, GPU)
DEFAULT MODEL:    GFPGAN — the only model that runs today
CODEFORMER:       listed in the schema but NOT available yet (the gfpgan package has no
                  CodeFormer architecture); `fidelity` only applies to CodeFormer
UPSCALE:          upscale=2 (face upscale factor)
BG UPSAMPLER:     Enable to also upscale the background (Real-ESRGAN)
PROCESSING ORDER: face_restore first (asset prep), light polish later in FilmCraft
```

Uncached weights need a `model_download` approval at Execute.

## CRITICAL DISTINCTION — reconstruction vs polish

| Step | What It Does | When to Use |
|------|-------------|-------------|
| FilmCraft clip effects (blur/sharpen/colour via `effects.list` → `effects.apply` / `effects.setParam`; card-documented, needs live confirmation) | Light skin smoothing, sharpening, tone correction on the timeline | Good-quality footage that needs polish |
| `face_restore` | AI model reconstruction — rebuilds degraded face detail | Bad-quality footage with blur, compression, low-res faces |

**Decision rule:** If the face is recognizable and just needs polish, use a FilmCraft effect. If the
face is degraded, blurry, or compressed beyond recognition, use `face_restore`. Eye retouching
(whitening, catchlights) is BLOCKED natively — supply retouched plates.

## Model Selection

| Model | Status | Notes |
|-------|--------|-------|
| GFPGAN | Available (default) | Good baseline restoration; no fidelity control |
| CodeFormer | Not available yet | Would add a 0-1 `fidelity` slider (quality vs faithfulness); the tool reports it unavailable |

### Controlling Identity Drift With GFPGAN

Without a fidelity slider, manage drift by scope and comparison:

| Situation | Approach |
|-----------|----------|
| Very degraded archival face | Restore, then compare side-by-side with the source for identity |
| Light webcam degradation | Prefer a FilmCraft sharpen/colour effect first; restore only if that fails |
| Face already sharp | Do not restore — it can only add artifacts |

If CodeFormer becomes available, start at `fidelity` 0.5 (0.3 for heavy degradation, 0.7 for light).

## Common Workflows

### 1. Old Footage Restoration

```
face_restore → FilmCraft grade effect on the clip → assembly
```

Heavy restoration for archival/vintage footage where faces are significantly degraded.

### 2. Webcam Cleanup

```
face_restore (only if needed) → FilmCraft polish effect (sharpen/colour) → assembly
```

Light restoration followed by polish — best for modern but low-quality webcam footage.

### 3. Low-Res Face + Background Upscale

```
face_restore (bg_upsampler=true) → assembly
```

Single-step restoration when both face and background need improvement.

### 4. Archival Photo for Talking Head

```
face_restore → talking_head (SadTalker)
```

Restore the source face image before feeding into the talking-head animation pipeline.

## Quality Checklist

Before accepting face_restore output, verify:

- [ ] Restored face is sharper and cleaner than input
- [ ] Identity is preserved — the person is still recognizable
- [ ] No hallucinated features (extra eyes, wrong skin texture, teeth artifacts)
- [ ] Skin texture looks natural, not plastic/over-smoothed
- [ ] Consistent across frames (for video) — no flickering between restored/unrestored quality

## Applying to storytold-video

When using the `face_restore` tool:

1. **Restore first, polish second** — face_restore is asset prep; FilmCraft polish effects come later on the timeline
2. **Use GFPGAN** (the default) and judge identity by side-by-side comparison
3. **For talking-head pipelines with poor source footage**, apply face_restore in the assets stage and register the output (SHA-256)
4. **Enable `bg_upsampler` only when both face AND background need improvement**
5. **NEVER use face_restore on already-good footage** — it can introduce subtle artifacts
6. **Compare input and output side-by-side** — the face should be recognizably the same person
7. **For video, extract key frames (`frame_sampler`) and test face_restore settings** before processing full video
