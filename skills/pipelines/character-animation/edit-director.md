# Edit Director - Character Animation Pipeline

## Goal

Produce `edit_decisions` and `action_timeline`.

## Process

1. Carry `render_runtime: "native"`, `renderer_family`, `composition_mode` and the delivery
   promise forward from the approved proposal, unchanged.
2. Convert scene beats into timed character actions.
3. Add anticipation, hold, action, and follow-through where appropriate.
4. Align mouth/gesture beats to dialogue or music.
5. Keep action density readable.

## Timing Pattern

Most acting beats need:

```text
anticipation -> action -> hold/reaction -> settle
```

Do not animate everything continuously. Holds are part of acting.

## Tool Use

Use `action_timeline_compiler` for a first pass, then revise the timeline if the
acting or rhythm is weak.

Write `edit_decisions` in the native shape (`skills/native/filmcraft-composition.md`): one cut per
scene whose `source` is the asset id of that scene's character shot, which compose animates in
AniCraft from this action timeline and exports before planning. Effects plates go in `overlays[]`,
narration/dialogue, music and sfx in `audio`, captions as an SRT/VTT from `subtitle_gen` in
`subtitles`; transitions are `cut`, `fade` or `dissolve` unless FilmCraft has a live match.

## Quality Bar

Every scene has timed actions. Every action maps to a pose, action cycle, or
procedural effect that AniCraft (or EffectCraft for effects) can key.
