# Executive Producer - Character Animation Pipeline

## When To Use

Use this pipeline when the requested deliverable depends on reusable animated
characters: cartoon shorts, mascot explainers, music-led character scenes,
dialogue between simple characters, or reference-inspired local animation.

Do not use this pipeline for one-off motion graphics with no acting. Route those
to `animation`. Do not use it for avatar presenter lip-sync. Route that to
`avatar-spokesperson`.

## Contract

The pipeline produces rigged, reusable character animation. Planning is local and
deterministic (character design, rig plan, pose library, action timeline, QA report);
the moving character is rendered in a native app (AniCraft, or EffectCraft) and
FilmCraft assembles and exports (`render_runtime: "native"`). It does not silently
substitute still-image motion for acting. If the character motion cannot be built
with the available rigs, assets, or native apps, surface a blocker.

## Stage Order

1. `research` - understand reference, technique, and feasibility.
2. `proposal` - present concepts, the native plan, composition mode, cost and approvals, music plan, sample plan.
3. `script` - write action-friendly beats and dialogue/narration.
4. `character_design` - define characters, silhouettes, emotions, actions.
5. `rig_plan` - define parts, pivots, layers, constraints, poses.
6. `scene_plan` - map story beats to character scenes.
7. `assets` - produce or source character parts, backgrounds, props, audio.
8. `edit` - compile timed action timeline.
9. `compose` - animate the shots in AniCraft, run character QA, assemble and export through the FilmCraft loop (`video_compose` plan → preflight → host executes → verify).
10. `publish` - package the final output.

## Governance Rules

- Discover before proposal: capability inventory, discovery summary, stage coverage. AniCraft or
  EffectCraft eligibility decides whether character acting can be rendered at all; native fixes
  are proposals the user authorises, never automatic.
- `render_runtime` is `native` — there is no runtime choice to present.
- Approvals (`paid_mcp`, `external_asset_transfer`, `model_download`, the AniCraft video export)
  are recorded in `src/storytold_video/state/production_state.py` before the work that needs them. No API keys, no
  silent substitutions.
- Produce a 10-15 second sample before full asset generation.
- Character differences belong in rig data, not one-off code paths.
- Every generated or app-authored asset must list Layer 3 skills read and be registered with its SHA-256.
- Use `character_animation_reviewer` plus final `final_review` before delivery.

## Send-Back Triggers

- `character_design` lacks required actions or emotional range.
- `rig_plan` lacks pivots for moving parts.
- `pose_library` has no readable acting poses.
- `action_timeline` has actions that cannot be keyed on the rig.
- Compose used anything other than the approved native plan (a different maker, or stills for acting).
