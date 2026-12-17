# Asset Director - Character Animation Pipeline

## Goal

Produce `asset_manifest` with character parts, backgrounds, props, audio, music,
and rig-test previews. Every file is made by the maker in the approved native plan,
written under `projects/<project-name>/assets/`, and registered with its SHA-256 in
`src/storytold_video/state/production_state.py`. The character shots themselves are animated at compose,
once the action timeline exists.

## Layer 3 Gate

Before authoring or generating animation assets, read the relevant Layer 3 skills:

- `character-rigging`
- `svg-character-animation`
- `pose-library-design`
- `canvas-procedural-animation` for procedural effect technique (realised in EffectCraft)
- `character-animation-qa` before review
- `gsap-core` and `gsap-timeline` for timing and easing principles (technique only; the
  motion is keyed in AniCraft)

Read the native app cards before using them: `skills/native/apps/vectorcraft.md`,
`anicraft.md`, `effectcraft.md`. Before image/TTS/music generation, read the tool's
`agent_skills` from the registry; `image_selector` and `tts_selector` rank local tools
and return `{"route": "host_mcp", ...}` when an admitted MCP server must do the job
(with `paid_mcp` / `external_asset_transfer` approvals as needed).

## Asset Organization

Write character assets under:

```text
projects/<project-name>/assets/characters/<character-id>/
```

Use subfolders:

```text
parts/       # one file (or SVG layer) per moving part
poses/       # pose reference stills
previews/    # rig-test renders and review stills
renders/     # per-scene character shots, exported at compose
```

Generated backgrounds go under:

```text
projects/<project-name>/assets/backgrounds/
```

## Process

1. Produce or source only the parts required by `rig_plan` — VectorCraft vector parts by
   preference; generated raster parts need `bg_remove` for clean transparency.
2. Keep each moving part separate.
3. Preserve transparent backgrounds for parts.
4. Record prompts, seeds, tools or servers, and model names.
5. Build a small rig test in AniCraft before full asset expansion: import the parts, set the
   pivots, key one or two poses, and look at `anicraft_render` stills (export the ones worth
   keeping with `file.export_png` into `previews/`). Save the `.anicraft` beside the parts for
   compose. If AniCraft is not eligible, only a static check of the parts against `rig_plan` is
   possible — report that reduced confidence; do not pretend a rendered preview exists.
6. Produce narration or dialogue (`tts_selector` or an admitted host MCP `tts` server) and music
   per the approved audio architecture and music plan; register each file.

## Quality Bar

All parts referenced by `rig_plan` must exist before compose. Missing parts are a
blocker unless the action timeline removes the action requiring them.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
