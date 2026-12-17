# Idea Director - Documentary Pipeline

## When To Use

You are turning a user prompt into the brief artifact that every
downstream stage will read. For this pipeline, the brief is the
thematic core: what the film is ABOUT, what it should feel like,
and how long it should run.

## Native Plan (MANDATORY — present it, don't silently pick)

This is the planning stage of this pipeline, so the native plan is
approved here, together with the brief (its duration and shape decide
the mix owner). `render_runtime` is `"native"`: FilmCraft owns the
editable timeline, the grade and the final export; other apps and tools
hand it files. There is no second runtime to offer — present the plan,
not invented alternatives (docs/AGENT_GUIDE.md → "Composition Runtime Is
Native (HARD RULE)").

1. **Discover.** Record the host's capability inventory and run the
   discovery summary (docs/AGENT_GUIDE.md → "Discover — Mandatory
   Preflight"). Present the Capability Menu: native apps first
   (FilmCraft required; SoundCraft, EffectCraft, VectorCraft optional),
   then admitted host MCP capabilities, then local tools, plus the stock
   sources `corpus_builder.source_provider_menu` reports available.
2. **Show who makes which file:**

   | Element | Made by | File |
   |---------|---------|------|
   | Footage | `direct_clip_search`, or `corpus_builder` + `clip_search` | `projects/<name>/corpus/…` |
   | Music bed | user track, `music_library`, `freesound_music` / `pixabay_music`, local `comfyui_music` or host MCP `music_generation` | `assets/music/…` |
   | Narration (optional) | `tts_selector` (local `piper_tts`) or host MCP `tts` | `assets/audio/…` |
   | End tag | EffectCraft movie with alpha (atelier) or VectorCraft PNG (templated) | `assets/graphics/end_tag.*` |
   | Mix | FilmCraft in the timeline, or a SoundCraft bounce | `assets/audio/documentary_mix.wav` (SoundCraft) |
   | Framing, grade, assembly, export | FilmCraft | saved project under `native/`, `renders/final.mp4` |

3. **Composition mode** — its own decision (`category:
   "composition_mode"`, both options presented). Templated: FilmCraft
   standard transitions and a house end tag. Atelier: bespoke end-tag
   typography and motion in EffectCraft and a project-specific grade,
   through `skills/meta/taste-direction.md` and
   `skills/meta/bespoke-composition.md`; it costs more iteration — say
   so. Atelier is the default for a hero piece; templated needs a stated
   reason (draft, batch, variant).
4. **Audio mix owner.** SoundCraft when the piece will have a silence
   window (every piece of 60s or more) or L-cut ambient carries and
   SoundCraft is eligible — FilmCraft's plan cannot automate gain or
   carry a clip's own ambience. FilmCraft otherwise.
5. **Costs and approvals.** Stock search is free (some sources need
   their own free key). Paid host MCP use needs a `paid_mcp` approval,
   sending the user's material to a remote server an
   `external_asset_transfer` approval, local weights not yet cached a
   `model_download` approval. Costs come from the registry,
   `estimate_cost` or the server's own report — unknown cost is never
   free.
6. **Blocked, said plainly.** No native beat detection: if the user
   wants beat-locked cuts, `audio_energy` finds the energy sections and
   the edit proposes cut times. A missing required app is a blocker
   with a fix proposal, never a silent downgrade.
7. **Record and log.** Write `render_runtime: "native"`,
   `renderer_family: "documentary"`, `composition_mode`,
   `audio_mix_owner` and the delivery promise (`promise_type:
   "source_led"`, `motion_required: true` — real moving footage is the
   medium) into `brief.metadata`; log the native plan,
   `composition_mode` and the music decision in `decision_log`.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/brief.schema.json` | Artifact validation |
| User input | Conversation history | The raw ask |
| State | `projects/<name>/state/capability_inventory.json` | What can run now |
| Meta | `skills/meta/reviewer.md` | Self-review pass |

## Process

### 1. Extract The Thematic Question

A thematic documentary answers a question the user could not put into
a sentence. Your job is to name that question in ONE line.

Good thematic questions:

- "What does it feel like to come home?"
- "How did the 20th century think about the future?"
- "What happens in a city at 4am?"
- "What do all the footprints on Earth look like?"

Bad thematic questions (too abstract or too concrete):

- "A video about cities" (too abstract — no feeling)
- "A sequence of 8 specific shots of the moon" (too concrete — that's
  a shot list, not a theme)

### 2. Fix The Tone

Choose ONE emotional register. Write it down. Everything downstream
keys off this.

Common registers for this pipeline:

- **elegiac** — long holds, muted color, slow cuts (loss, memory, home)
- **urgent** — short cuts, hard sync, motion-heavy (crisis, cities, now)
- **reverent** — stately, symmetrical, patient (nature, ritual, scale)
- **wry** — ironic juxtaposition, cut on absurdity (consumer culture,
  politics, mid-century optimism)
- **dreamlike** — slow dissolves, repeated motifs, non-linear (childhood,
  grief, memory)

### 3. Pick A Duration And A Shape

Duration matters because it caps the number of beats.

| Duration | Beats | Use |
|----------|-------|-----|
| 30-45s | 8-12 cuts | Social/Instagram/reel — one feeling, no arc |
| 60-90s | 15-25 cuts | Standard short — mini arc with a turn |
| 2-3 min | 30-50 cuts | Proper essay film — 3-act arc possible |

Shape options:

- **single-image expansion** — one idea, held from many angles (good
  for elegiac pieces under 60s)
- **before/after** — first half establishes, second half turns (good
  for wry or urgent registers)
- **three-act** — setup → turn → release (the Adam Curtis move, needs
  >90s)
- **list/catalogue** — "everyone who..." structure, no arc, just
  accumulation (good for reverent or elegiac)

### 4. Note Music Intent (MANDATORY)

A thematic documentary is inseparable from its music bed. **Music is MANDATORY
for this pipeline.** The ONLY way out is an explicit user opt-out (e.g.
"no music, I want it silent") — which MUST be recorded as
`music_plan.source = "none"` with a `music_plan.opt_out_reason` field.

Silent-by-design briefs that feel "pure" at the idea stage regularly look
like abandoned footage at compose time. Do not assume silence will earn
itself. If the user has not mentioned music, ASSUME THEY WANT IT and pick:

- user-provided track (put path in `music_plan.source_path`),
- music library pick (query `registry.get_by_capability("music_library")` and list tracks),
- royalty-free search (query `registry.get_by_capability("music_search")`, report provider and license),
- generated (name the tool or admitted server, model, cost and the prompt seed with register),
- explicit opt-out (`source: "none"` + `opt_out_reason`).

Before declaring no source available, also query
`registry.get_by_capability("music_generation")` (local `comfyui_music`)
and the inventory's admitted host MCP `music_generation` servers. **Warn
the user if no music source is available.** Do not silently
defer this — it becomes an expensive surprise at the asset stage.

### 5. Note End-Tag Intent (MANDATORY)

Every documentary film closes on a philosophical end-tag — one
short, abstract line that gives the whole thing meaning. It is rendered
as a native end-card file ("shining underlined tag" register — bold
weight, letter-spaced, animated underline): an EffectCraft movie in
atelier mode, a VectorCraft still in templated mode. FilmCraft places it.

**Default mode is `"overlay"`** — the tag fades in over the final scenes
of the body footage, so it feels like part of the film rather than a
separate card tacked on at the end. The alternative is `"concat"` which
appends a standalone black-card after the body. Use concat only when the
user explicitly asks for a separated title card, or when the final
footage is too visually busy for legible text overlay.

**End-tag is MANDATORY.** The ONLY way out is an explicit user opt-out
recorded as `end_tag_plan: null` with an `end_tag_opt_out_reason` field.

Propose the end-tag at the brief stage. Write 3 options and recommend one.
Expected shape:

```json
{
  "end_tag_plan": {
    "text": "WE BUILT BOTH WITH THE SAME HANDS.",
    "palette": "warm_ivory_on_black",
    "duration_seconds": 5.5,
    "mode": "overlay"
  }
}
```

Fields:
- `text` — 3-9 words. A thesis, not a summary.
- `palette` — `"cool_offwhite_on_black"` or `"warm_ivory_on_black"`.
- `duration_seconds` — total tag screen time (fade-in + hold + fade-out).
  5-8s is the sweet spot.
- `mode` — `"overlay"` (default) or `"concat"`.
  - **overlay**: the tag file carries alpha and FilmCraft places it on
    V2 over the last seconds of live footage, from
    `edit_decisions.end_tag.offset_seconds`. The body's own fade-out and
    the tag's fade-out should align.
  - **concat**: an opaque card placed as the final cut. Total output
    duration = body + tag.

### 6. Note Narration Intent (OPTIONAL)

Unlike music and end-tag, narration is OPTIONAL. Absence is fine if
visuals + music + end-tag carry the register. If narration IS used, name
the voice path — local `piper_tts` through `tts_selector`, or an
admitted host MCP `tts` server (model, voice, cost) — and the voice.
Record `narration: "none"` explicitly if there's no narration — don't
leave the field missing.

### 7. Record The Brief

Minimum fields the brief must carry:

```json
{
  "topic": "A minute in the rain",
  "thematic_question": "What does rain show you about a city?",
  "tone": "elegiac",
  "duration_seconds": 90,
  "shape": "list",
  "sources_allowed": ["pexels", "pixabay_video", "coverr", "mixkit", "archive_org", "nara", "nasa"],
  "generated_clips_allowed": false,
  "narration": "none",
  "era_mix": "any",
  "target_platform": "social_short",
  "metadata": {
    "render_runtime": "native",
    "renderer_family": "documentary",
    "composition_mode": "atelier",
    "audio_mix_owner": "soundcraft",
    "delivery_promise": {"promise_type": "source_led", "motion_required": true,
                         "tone_mode": "intimate", "quality_floor": "presentable", "approved_fallback": null},
    "music_plan": {
      "source": "generated",
      "tool": "comfyui_music",
      "prompt_seed": "slow ambient drone in A minor, no percussion, 60s sustained swell, Max Richter register"
    },
    "end_tag_plan": {
      "text": "THE CITY KEEPS ITS OWN VIGIL.",
      "palette": "cool_offwhite_on_black",
      "duration_seconds": 5.5,
      "mode": "overlay"
    }
  }
}
```

The fields later stages read from `brief.metadata` (`render_runtime`,
`composition_mode`, `audio_mix_owner`, `music_plan`, `end_tag_plan`)
live there. A generated bed names its route: `tool` for a local tool,
or `server` + `model` for an admitted host MCP server.

`era_mix` is a documentary-specific field: "modern" biases toward
Pexels, "vintage" biases toward Archive.org Prelinger, "any" leaves it
open for the scene director to decide per slot.

### 8. Quality Gate

- Thematic question is ONE sentence.
- Tone is ONE register from the fixed list.
- Duration and shape are concrete numbers / enum values.
- `music_plan` is present AND either names a real source OR has
  `source: "none"` + `opt_out_reason` (explicit user decision).
- `end_tag_plan` is present AND either has a non-empty `text` OR is
  `null` with `end_tag_opt_out_reason` (explicit user decision).
- Sources list is non-empty and at least one requested source is
  `available` per `corpus_builder.source_provider_menu` surfaced in
  preflight.
- The native plan was presented: `render_runtime: "native"`,
  `composition_mode` (both options shown) and `audio_mix_owner` are in
  `brief.metadata` and logged; FilmCraft's readiness and every blocker
  were stated.

## Common Pitfalls

- Stating multiple themes ("it's about cities AND technology AND loss").
  Pick one. The others become downstream associations.
- Jumping to shot lists. The brief is about MEANING. Shots come next.
- Ignoring duration. A 45s piece with 50 cuts is nausea. A 3-minute
  piece with 12 cuts is a slideshow.
- Forgetting to ask about music. The user usually has an opinion.
- Assuming silence will earn itself. It won't. Music is mandatory unless
  the user explicitly says no.
- Skipping the end-tag because "the images speak for themselves". They
  don't — the end-tag is the thesis. Propose one every time.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
