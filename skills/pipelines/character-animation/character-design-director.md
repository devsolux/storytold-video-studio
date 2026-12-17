# Character Design Director - Character Animation Pipeline

## Goal

Produce `character_design`: a small cast with clear silhouettes, roles,
emotions, actions, and style anchors.

> **Hand-drawn ink "doodle" character?** (a stick/pencil figure that draws itself, then walks / dances / waves / jumps) → design it as VectorCraft line art with separate limbs, then animate it in AniCraft: a stroke-reveal draw-on (frame-by-frame or shape tweens), then poses from the pose library. No native app retargets motion capture, so moves are keyed from poses and the action timeline — tell the user when a brief expects mocap-quality dance.

## Process

1. List every character with `id`, role, body type, and style.
2. Identify the minimum emotional range needed by the story.
3. Identify the minimum action list needed by the story.
4. Decide required views: front, 3/4, side, back. Keep MVPs to one or two views.
5. Note props attached to characters, such as scarf, feather, bag, glasses.

## Constraints

- One or two characters is the MVP sweet spot.
- Animal characters need species-specific parts and action cycles.
- More views multiply asset and pose requirements.
- Do not invent more poses than the approved duration can use.

## Tool Use

Use `character_spec_generator` for structured drafts. Draw character sheets in
VectorCraft when the style is vector (parts rig and scale best). Use `image_selector`
or an admitted host MCP `image_generation` server only after the visual style and
character sheet requirements are explicit; before generating, read the tool's
Layer 3 skills from the registry and get any `paid_mcp` approval the plan needs.

## Quality Bar

A character design is ready only when an animator or tool can infer what parts,
expressions, and actions must exist.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
