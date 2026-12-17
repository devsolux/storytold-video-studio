# Taste Direction - Meta Skill

## When to Use

Use this before committing to visual identity, mood boards, proposal packets, custom playbooks, atelier composition, image reference batches, or brand-heavy videos.

This skill defines storytold-video's video taste profile contract. Do not treat it as a frontend style recipe. The output is a compact video taste profile that travels through proposal, scene planning, asset prompts, edit, compose, and review.

## Output Contract

Write a `taste_profile` when the proposal or playbook needs a stronger creative contract:

```json
{
  "design_read": "Premium expert explainer: calm authority, high trust, low ornament.",
  "visual_variance": 4,
  "motion_intensity": 3,
  "information_density": 5,
  "palette_discipline": "Neutral base, one accent, no decorative gradients.",
  "layout_variation": "Alternate editorial split frames with data-forward full-frame scenes.",
  "reference_strategy": "One reference still per scene family before asset generation.",
  "anti_patterns": ["generic AI-purple gradient backgrounds"],
  "quality_gates": ["Every scene should carry the design read without explanatory labels."]
}
```

`visual_variance`, `motion_intensity`, and `information_density` are 1-10 integer dials:

| Dial | Low | Mid | High |
|------|-----|-----|------|
| `visual_variance` | Tight system, repeated grammar | Pattern with purposeful scene families | Each beat may use a distinct visual mode |
| `motion_intensity` | Calm holds, small transitions | Clear motion accents and reveals | Fast kinetic language, frequent directional changes |
| `information_density` | One idea per frame | Main idea plus support detail | Dense dashboards, diagrams, or layered callouts |

## Process

### 1. Make a Design Read

Before choosing a playbook or palette, state what the video needs to feel like and why. Tie it to the audience, promise, platform, and subject matter.

Good reads are specific:

- "Investor-facing AI launch: precise, restrained, and credible; avoid hype visuals."
- "Youth science short: bright, curious, and kinetic; make invisible physics feel tactile."
- "Security incident explainer: tense and surgical; high contrast, low ornament, readable evidence."

Weak reads are only adjectives:

- "modern and clean"
- "cinematic"
- "professional"

### 2. Set the Three Dials

Pick `visual_variance`, `motion_intensity`, and `information_density` before writing concepts. These numbers should explain later choices:

- High motion plus low information means short kinetic beats, not dense diagrams.
- Low motion plus high information means stable frames, chart builds, and long readable holds.
- High variance means scene families need stronger anchors: recurring type, palette, framing, or sound motif.

### 3. Choose a Style Path

Use the dials to pick one of three paths:

| Path | Use When | Artifact |
|------|----------|----------|
| Existing playbook | A preset honestly matches the read | `production_plan.playbook` |
| Custom playbook | The subject has its own visual world | generated `src/storytold_video/playbooks/<name>.yaml` with `taste_profile` |
| Atelier art direction | Hero work needs a one-off language | `production_plan.art_direction` plus `taste_profile`; continue in `skills/meta/bespoke-composition.md` |

Do not let preset availability override the design read. If the content calls for a custom visual world, write the custom playbook or art direction.

### 4. Plan References

If the work uses AI image/video, mood boards, brand assets, or atelier composition, create a reference strategy:

- Use one reference still per scene family or major beat.
- Do not compress the whole direction into one mood board image.
- For brand/product work, create or inspect a brand kit before asset generation.
- For screen demos, inspect the real UI and write a redesign/audit note before styling overlays.

### 5. Carry the Profile Downstream

At proposal stage:

- Add `production_plan.taste_profile`.
- Log style/playbook selection in `decision_log`.
- Explain how the dials affect composition mode, the native plan (which app or capability makes which asset), and asset generation.

At scene planning:

- Vary layouts according to `visual_variance`.
- Keep on-screen text and callouts within `information_density`.
- Set transition families and camera movement from `motion_intensity`.

At assets:

- Include palette, texture, framing, and reference strategy in image/video prompts.
- Generate reference stills before full batches when the profile depends on visual nuance.

At edit/compose:

- Match hold times and cut rhythm to the motion dial.
- Avoid adding decorative overlays that violate the design read.

## Handoff to Atelier

When the style path is atelier art direction, hand the profile to `skills/meta/bespoke-composition.md`
as its starting point: the design read becomes the art direction's first line, the dials choose the
maker mix (`skills/meta/animation-runtime-selector.md`: high `motion_intensity` earns EffectCraft or
AniCraft hero beats; low motion with high `information_density` favours stable VectorCraft builds and
longer holds in FilmCraft), and the anti-patterns become the distinctness review's checklist. Write
`projects/<id>/art-direction.md` before any asset is made.

## Anti-Default Checklist

Flag these before moving forward:

- Generic AI-purple gradients or default corporate-blue visuals with no subject reason.
- Same transition on every cut when `visual_variance` is 4 or higher.
- Kinetic motion that makes narration harder to follow.
- Dense callouts when `information_density` is 4 or lower.
- Text-only slides unless the design read intentionally calls for typographic storytelling.
- Mood boards that look attractive but do not map to concrete scene families.
- Brand/product videos that never show or inspect the real brand/product surface.

## Review Hooks

Reviewer should check:

- Does `taste_profile.design_read` explain a real creative choice?
- Do scene plans and edits respect the three dials?
- Are anti-patterns actually avoided?
- Is the reference strategy present when AI images/video or atelier work depends on visual nuance?
- Could this video belong to any topic after replacing the title? If yes, the taste direction is too generic.
