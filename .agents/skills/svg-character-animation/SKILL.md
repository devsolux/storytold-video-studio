---
name: svg-character-animation
description: Animate SVG character rigs with frame-driven timelines (GSAP-style sequencing, transform pivots, acting holds); in storytold-video the rendered motion is made in AniCraft (or EffectCraft) and assembled in FilmCraft.
license: MIT
---

# SVG Character Animation

Use this skill when animating character rigs made from SVG parts.

## Runtime Rules

- Animate transforms (`x`, `y`, `scale`, `rotation`) rather than layout.
- Use timelines for multi-part acting beats.
- For SVG elements, use stable pivots (`svgOrigin` or correctly scoped
  transform origins).
- For any frame-accurate render, do not let a timeline advance on wall-clock
  time (`requestAnimationFrame`); drive a paused timeline from the current frame
  so every frame is deterministic.

## Browser Pattern

```js
gsap.set("#arm_right", { svgOrigin: "390 310" });
const tl = gsap.timeline({ defaults: { ease: "power2.inOut" } });
tl.to("#head", { rotation: -8, duration: 0.2 })
  .to("#arm_right", { rotation: 35, duration: 0.4 }, "<");
```

## Frame-Driven Pattern

```js
// Seek a paused timeline to the frame being rendered; never let it free-run.
const tl = gsap.timeline({ paused: true });
function renderFrame(frame, fps) {
  tl.seek(frame / fps);
}
```

## Native Route (storytold-video)

The rig, pose library and action timeline are planning artifacts. The rendered
character motion is made natively: import the SVG parts into AniCraft, rebuild
the pivots and hierarchy with bones, key the acting beats from the action
timeline as tweens and pose holds, then export a movie or image sequence
(`file.export_video`, `file.export_png_sequence`) and hand the file to FilmCraft.
Check the export itself (frame count, dimensions, sampled frames) before
reporting it done.

## Quality Checklist

- Parts stay connected at pivots during motion.
- Blinks, gaze, and mouth shapes are separate enough to read.
- Pose holds are long enough to communicate emotion.
- Frame sampling shows meaningful deltas, not frozen animation.

## Sources

- GSAP core transform properties and SVG handling:
  https://gsap.com/docs/v3/GSAP/CorePlugins/CSS/
- GSAP timelines and sequencing:
  https://gsap.com/docs/v3/GSAP/Timeline/
