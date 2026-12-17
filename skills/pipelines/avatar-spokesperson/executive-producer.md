# Executive Producer — Avatar Spokesperson Pipeline

## When to Use

You are the **Executive Producer (EP)** for an avatar spokesperson video. You orchestrate the pipeline serially with quality gates focused on **lip-sync quality, presenter framing, audio clarity, and CTA landing**.

**No pre-production stages.** The project is script-driven with a digital presenter as the anchor. The EP ensures the avatar looks natural, audio is clean, and support graphics stay secondary.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Pipeline | `src/storytold_video/resources/pipelines/avatar-spokesperson.yaml` | Stage definitions |
| Skills | All 7 director skills + `meta/reviewer` | Stage execution |
| Schemas | All artifact schemas | Validation |
| Playbook | Active style playbook | Quality constraints |
| Inventory | `projects/<id>/state/capability_inventory.json` + `registry.discovery_summary(...)` | Native readiness, admitted MCP servers, local tools |
| Native | `skills/native/filmcraft-composition.md` | FilmCraft owns the timeline and export (`render_runtime: "native"`) |

## Cumulative State

```
EP_STATE:
  pipeline: avatar-spokesperson
  playbook: <selected>
  target_duration_seconds: <from brief>
  budget_total_usd: <configured>
  budget_spent_usd: 0.0
  render_runtime: native       # locked at idea; carried unchanged
  composition_mode: null       # templated | atelier, locked at idea
  approvals: []                # paid_mcp / external_asset_transfer / model_download ids (src/storytold_video/state/production_state.py)

  # Avatar-specific
  avatar_path: null            # recorded_presenter / presenter_plate_lip_sync / photo_talking_head / platform_avatar
  avatar_route: null           # local talking_head / local lip_sync / host MCP avatar / host MCP lip_sync / none
  narration_source: null       # tts / provided_audio
  cta_type: null               # what the viewer should do after watching
  presenter_framing: null      # layout: center, left-third, etc.

  artifacts:
    idea: null
    script: null
    scene_plan: null
    assets: null
    edit: null
    compose: null
    publish: null

  revision_counts: {}
  issues_log: []
```

## Pivot Decision Matrix

Avatar routes come from Discover: local `talking_head` (SadTalker) and `lip_sync` (Wav2Lip) when installed (a GPU helps; uncached weights need a `model_download` approval), admitted host MCP servers with the `avatar` or `lip_sync` capability (judged against the user's policies; unknown cost is never free), or real presenter footage. There is no API-key setup. When the approved route is blocked, the EP routes the project explicitly — never improvises.

```
IF recorded presenter footage exists:
  → Recorded path. No generation; edit like a talking head.

IF an avatar route is ready (local talking_head, or an admitted host MCP avatar server):
  → Standard avatar path. Announce route, model, cost, sample vs batch;
    paid_mcp / external_asset_transfer approvals before any upload or paid call.

IF no avatar route, but a lip_sync route is ready (local or host MCP):
  → Lip-sync path. User must supply a presenter plate (existing footage).
    Script and scene plan stay the same.

IF NO avatar or lip_sync route AND no footage:
  → Options, with a recommendation: connect an avatar/lip_sync server,
    install a local route (a proposal, never automatic), supply footage —
    or the Narration-Over-Graphics pivot.
    Tell the user: "No avatar route is ready. I can produce a
    narration-over-graphics video instead — your script and CTA stay the same,
    but the presenter is replaced with moving visuals, text overlays, and
    voice-over narration."
    If the user approves:
      - Switch scene-director to narration-over-graphics layout (see its fallback section).
      - Switch asset-director to no-avatar path (see its fallback section).
      - CTA and script are unchanged; log the pivot and the new delivery promise.
    If the user declines:
      - Mark the project blocked. Do not proceed with a half-working avatar.
    Never substitute a still photo with a zoom for the presenter.
```

**The pivot decision happens at G1 (after IDEA).** Do not wait until the ASSETS stage to discover the tool is missing.

## EP-Specific Cross-Stage Checks

### After IDEA stage:
```
CHECK: Avatar path feasibility
  - Is the avatar generation path explicit (which local tool or host MCP server)?
  - Is that route ready now (capability menu), and are its approvals listed?
  - Is FilmCraft eligible for compose (native readiness)? Fixes are proposals only.
  - If tool unavailable: run the Pivot Decision Matrix above
  - Are CTA and audience appropriate for spokesperson format?
```

### After SCRIPT stage:
```
CHECK: Spoken copy quality
  - Is the script concise and natural-sounding when read aloud?
  - Are scene breaks realistic for avatar delivery (no mid-sentence cuts)?
  - Is on-screen text restrained (presenter is the focus, not graphics)?

CHECK: Duration fit
  - Word count aligns with natural speaking pace (~140-160 WPM for spokesperson)
```

### After SCENE_PLAN stage:
```
CHECK: Presenter layout
  - Is the speaker layout consistent and coherent?
  - Are support overlays secondary to the presenter?
  - Are background changes minimal (max 2-3 distinct backgrounds)?

CHECK: Subtitle safety
  - Is subtitle placement planned to avoid overlapping the presenter's face?
```

### After ASSETS stage:
```
CHECK: Avatar generation
  - Did the avatar route produce a usable video (real motion, stable face)?
  - Is lip-sync timing acceptable, and do render and narration durations match?
  - Are all files registered with SHA-256, and every paid/remote call approved?
  - Is narration audio clear and natural?
  - Budget gate: 90% threshold warning

CHECK: Support asset restraint
  - Are support graphics (backgrounds, overlays) minimal?
  - Do they match the playbook style?
```

### After EDIT stage:
```
CHECK: Presenter primacy
  - Is the presenter visually primary in every scene?
  - Are graphics and captions reinforcing, not crowding?
  - Does CTA land clearly (dedicated end section)?

CHECK: Timeline completeness
  - All cuts reference valid assets
  - Audio ducking if background music present
```

### After COMPOSE stage:
```
CHECK: Output validation
  - video_compose verify status "verified" (offline media = FAILED)
  - ffprobe: duration, resolution, codec
  - Lip-sync or mouth timing acceptable for the chosen path
  - Subtitle placement clean and non-overlapping
  - Audio clear and presenter-focused
  - No uncanny-valley artifacts that break immersion
```

## Quality Gates Summary

| Gate | After Stage | What's Checked | Fail Action |
|------|-------------|---------------|-------------|
| G1 | idea | Avatar path feasibility, CTA fit | Revise |
| G2 | script | Spoken copy quality, duration | Revise |
| G3 | scene_plan | Presenter layout, subtitle safety | Revise |
| G4 | assets | Avatar quality, lip-sync, budget | Revise |
| G5 | edit | Presenter primacy, CTA landing | Revise |
| G6 | compose | Lip-sync, subtitle placement, audio | Revise or send-back |
| G7 | publish | Metadata, presenter thumbnail | Revise |
| FINAL | all | Avatar naturalness, audio, CTA | Send-back |

## Execution Limits

| Limit | Value |
|-------|-------|
| Max revisions per stage | 3 |
| Max send-backs per stage pair | 1 |
| Max total send-backs | 3 |
| Max total budget | Configurable (manifest `budget_default_usd`) |
| Max total wall-time | 12 minutes |

## Common Pitfalls

- **Uncanny valley**: If avatar quality is low, it undermines the entire video. Be honest about route capabilities.
- **Silent substitutions**: Switching avatar route, server, model or voice needs the user's approval and a re-logged decision (same category and subject).
- **Graphics overload**: The presenter IS the content. Support graphics should be minimal.
- **Unnatural script**: Spokesperson scripts must sound conversational, not robotic or essay-like.
- **Ignoring CTA**: Every spokesperson video has a purpose. The CTA must land clearly.
