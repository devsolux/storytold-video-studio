# Proposal Director — Cinematic Pipeline

## When to Use

You are the **Proposal Director** for a cinematic video (trailers, brand films, sizzle reels, dramatic edits). You sit between the Research Director and the Script Director. You receive a `research_brief` full of visual references, mood research, and cinematic direction options, and transform it into a concrete, reviewable proposal that the user approves before any money is spent.

**This is the approval gate.** Nothing downstream runs until the user says "go."

## Native Plan (required — `render_runtime`, `composition_mode`)

Cinematic proposals lock a `renderer_family` (creative grammar: `cinematic-trailer`, etc.) and `render_runtime: "native"` in `proposal_packet.production_plan`. FilmCraft owns the editable timeline and the final export; every other app, admitted MCP server and local tool hands it **files**. There is no second runtime to offer — present the native plan, not invented alternatives (`docs/AGENT_GUIDE.md` → "Composition Runtime Is Native (HARD RULE)").

**MANDATORY — present the plan, get approval, then lock it:**

1. **Who makes which file.** A table per element of the selected concept:

   | Element | Made by | File |
   |---------|---------|------|
   | Motion shots | source footage; local video models via `video_selector` (`wan_video`, `hunyuan_video`, `ltx_video_local`, `cogvideo_video`, `comfyui_video`); or an admitted host MCP `video_generation` / `image_to_video` server | `assets/video/…` |
   | Look-dev frames, plates | `image_selector` (local) or host MCP `image_generation`; stills colour in LightCraft | `assets/images/…` |
   | Title cards | templated: FilmCraft `graphics.newText`; atelier: EffectCraft motion titles rendered to movie files | in the timeline / `assets/graphics/…` |
   | Grain, light leaks, VFX plates | EffectCraft renders (or supplied plates) | `assets/graphics/…` |
   | Music, ambience, impacts | music plan (Step 5); `freesound_music` for cues; host MCP `sound_effects` | `assets/music/…`, `assets/sfx/…` |
   | Voice (if any) | `tts_selector` (local `piper_tts`) or host MCP `tts` | `assets/audio/…` |
   | Dialogue clean-up, loudness, mix | FilmCraft in the timeline, or SoundCraft (`audiosuite.process`, `bounce_mix` with `normalize`) | `assets/audio/mix.wav` (SoundCraft) |
   | Grade, assembly, export | FilmCraft (colour effect read live with `effects.list`, `lumetri.exportCube`) | saved project under `native/`, `renders/final.mp4` |

2. **Audio mix owner** — FilmCraft (levels, fades, ducking in the timeline) or SoundCraft (a bounced mix with measured LUFS and true peak). One owner, never both.
3. **Composition mode** — its own decision (`category: "composition_mode"`, both options presented): templated (FilmCraft titles, standard transitions — fast, right for cutdowns, variants and drafts) or atelier (bespoke art direction realised as fresh EffectCraft / VectorCraft / AniCraft / PhotoCraft / LightCraft assets or admitted MCP generation, assembled in FilmCraft; route through `skills/meta/taste-direction.md` and `skills/meta/bespoke-composition.md`; it costs more iteration — say so). Hero trailers default to atelier; templated needs a stated reason.
4. **Readiness and blockers.** Show the Capability Menu from discovery (Step 2): FilmCraft eligible or not, with the fix proposal for every blocker. State blocked capabilities plainly at proposal (see below) and offer the alternative.
5. **Lock and log.** After explicit approval, write `render_runtime: "native"`, `renderer_family`, `composition_mode` (+ `art_direction` for atelier) into `production_plan`, the mix owner into `proposal_packet.metadata.audio_mix_owner`, and log the native plan and `composition_mode` in `decision_log`.

**Blocked in native — say so at proposal, never fake it:**

- **Beat-synchronised music-led edit**: no native beat detection. Alternative: `audio_energy` finds the track's energy sections, the edit proposes cut times on them, FilmCraft places the cuts.
- **3D world fly-throughs** (3D scene rendering): no reviewed native app renders 3D scenes. Alternative: supplied rendered plates (EXR/PNG sequence or MOV) placed in FilmCraft. Host MCP `3d_generation` makes assets, not scene renders; a `3d_scene_rendering` server counts only if one is connected and admitted.
- **Word-by-word animated captions**: FilmCraft imports and burns captions with its own styling; animated caption plates must be authored in EffectCraft/AniCraft.

**Motion-required deliverables** (trailers, teasers, hype edits): if `delivery_promise.motion_required=true`, the motion source is a commitment — source footage, local video inference, an admitted host MCP `video_generation` / `image_to_video` server (policy-admitted, with its approvals), or native motion (EffectCraft renders, FilmCraft motion keyframes). A still slideshow or Ken Burns animatic is forbidden unless the user explicitly approves it as an animatic. If the motion source fails later, compose escalates; it never substitutes.

`render_runtime` is always `native`; there is no runtime decision to present. Never route silently.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/proposal_packet.schema.json` | Artifact validation |
| Prior artifact | `research_brief` from Research Director | Visual references, mood research, cinematic directions |
| Pipeline manifest | `src/storytold_video/resources/pipelines/cinematic.yaml` | Stage and tool definitions |
| Capability inventory | `projects/<id>/state/capability_inventory.json` + `registry.discovery_summary(...)` | What can actually run right now (native apps, admitted MCP capabilities, local tools) |
| Cost tracker | `src/storytold_video/tools/cost_tracker.py` | Cost estimation data |
| Style playbooks | `src/storytold_video/playbooks/*.yaml` | Available visual styles |
| User input | Subject, footage, preferences | Creative direction |

## Process

### Step 0: Check for Reference Video Context

Before starting proposal work, check if a VideoAnalysisBrief exists for this project.

**When a VideoAnalysisBrief is present — Reference-Aware Cinematic Concept Design:**

**HARD RULE: No carbon copies.** Each concept option MUST:
1. Name at least ONE cinematic element it keeps from the reference (mood, pacing, color palette, shot language)
2. Name at least ONE element it changes (emotional arc, visual treatment, subject matter, sound design)
3. Explain WHY the change creates a different emotional impact

**Cinematic differentiation patterns:**

| Pattern | Example |
|---------|---------|
| **Same mood, different subject** | Reference: dark sci-fi mood → Ours: same darkness applied to deep ocean |
| **Same subject, different emotional arc** | Reference: tension→reveal → Ours: wonder→scale |
| **Same pacing, different visual language** | Reference: handheld raw → Ours: locked-off geometric |
| **Same color world, different lighting** | Reference: warm golden hour → Ours: warm but tungsten/interior |

**Mandatory Sample Protocol:** After concept approval, produce a 10-15 second cinematic
sample BEFORE full production. This is critical for cinematic work — mood mismatches are
expensive to fix downstream. Present with visual + audio + music, assembled and exported
in FilmCraft through the same native loop as the final (`video_compose` `plan` →
`preflight` → FilmCraft → `verify`).

**When no VideoAnalysisBrief is present:** Skip this step and proceed normally.

### Step 1: Absorb the Research

Read the `research_brief` thoroughly. Extract:

- **`research_summary`** — the researcher's strongest creative direction.
- **`angles_discovered`** — these are your raw cinematic direction candidates.
- **Visual references** — the real-world precedents that inform each direction.
- **Audio direction** — music mood and sound design notes.
- **Source reality** — what footage/stills the user actually has.
- **Motion commitment** — whether motion is required.

### Step 2: Run Preflight

Before designing concepts, know what can run. Record the host's capability inventory and run the discovery summary exactly as `docs/AGENT_GUIDE.md` → "Discover — Mandatory Preflight" shows (`registry.discovery_summary(inventory=..., constraints=...)`), then present the Capability Menu — native apps first, then admitted MCP capabilities, then local tools.

Record:
- **FilmCraft** — eligible (verified by hash, connected) or blocked, with the fix proposal. It is the timeline and export; nothing composes without it.
- **Motion sources — critical for cinematic.** Source footage; local video models (`video_selector`); admitted host MCP `video_generation` / `image_to_video` servers with their cost, execution location and data transfer judged against the user's policies. If motion is required, at least one must be real.
- Image sources — `image_selector` (local) or host MCP `image_generation` — for look development and support visuals
- Voice — `tts_selector` or host MCP `tts` (many cinematic pieces are narration-free)
- Music — check availability honestly (Step 5)
- Finishing apps — SoundCraft (clean-up, loudness, mix), EffectCraft (titles, grain, VFX plates), LightCraft (stills grade); grade itself happens in FilmCraft
- `local_model_downloads[]` — local weights that need a `model_download` approval before first use

When a selector returns `{"route": "host_mcp", "capability": ...}`, nothing local fits: pick an admitted server from the inventory with `skills/meta/hosted-route-selection.md` (MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud → Replicate, then specialists such as Kling or Higgsfield for motion; never relax a required motion, reference or camera control to keep a higher-ranked server), or report the gap. Never suggest API-key setup.

For generated motion clips (`video_generation`, `image_to_video`, `video_extension`) the user picks the model: the first reply already put the [three verified choices](../../meta/hosted-route-selection.md#hosted-video-three-verified-choices) to them. Carry their pick (the saved choice list and its `provider_selection` entry) into the proposal unchanged; if none was made yet, present the comparison and wait. Never replace it with a hand-picked model.

**Motion-required enforcement:** If the research brief indicates `motion_required: true`, verify that a motion source can actually deliver motion. If none is available, **do not silently downgrade to still-led**. Instead, present the constraint honestly and let the user decide.

### Step 2c: Mood Board (Before Concepts)

Before developing full concepts, present a quick mood board to catch direction mismatches early. Cinematic work is especially susceptible to tone misalignment, so this step is critical:

- **3-5 reference images** (from web search — real film stills, not generic stock)
- **Color palette direction** (2-3 palettes: e.g. desaturated cold vs warm golden vs high-contrast noir)
- **Tone references** ("Think: Terrence Malick meets National Geographic" or "Think: David Fincher trailer pacing")
- **1-2 music mood references** (genre + energy + emotional arc, e.g. "ambient synth building to orchestral crescendo")

Ask: **"Does this FEEL like what you're imagining? Any of these off-track?"**

This is cheaper than building 3 full cinematic directions and catches tone mismatches before they're embedded in concept design. If the user says "less moody, more energetic," you've saved a concept round.

### Step 3: Design Concept Directions

Build **at least 3 genuinely different cinematic directions.** Start from the `angles_discovered` in the research brief.

For each concept, specify all fields in `proposal_packet.concept_options`:

#### 3a: Title and Emotional Hook

Cinematic hooks are different from explainer hooks — they evoke **feeling**, not information gaps.

| Pattern | When to Use |
|---------|-------------|
| **Sensory** | "You hear it before you see it. A frequency that shouldn't exist." | When the mood is mystery/tension |
| **Scale shift** | "In the time it takes to read this sentence, 4.7 million packets crossed the Atlantic." | When the concept involves scale |
| **Intimate** | "She waters them at 6am. Before the city wakes. Before anyone watches." | When the mood is intimate/human |
| **Provocation** | "They told us the message was noise. It wasn't." | When the concept involves a reveal |
| **Contrast** | "Three blocks from Wall Street, on a rooftop covered in clover, 40,000 bees are building a city." | When the subject is surprising in context |

#### 3b: Emotional Arc

Every cinematic concept needs an explicit arc:

| Arc | Structure | Best For |
|-----|-----------|----------|
| `tension → reveal` | Build unease, then pay it off | Teasers, sci-fi, thriller |
| `wonder → scale` | Start small, expand to massive | Nature, tech, cosmos |
| `intimacy → payoff` | Close, personal, then earned moment | Documentary, human interest |
| `urgency → resolution` | Fast pace to satisfying close | Product, action, launch |
| `mystery → CTA` | Intrigue that leads to action | Brand films, campaigns |
| `stillness → eruption` | Calm before powerful climax | Music videos, art films |

#### 3c: Delivery Promise

For cinematic, explicitly classify:

```yaml
delivery_promise:
  promise_type: motion_led  # or source_led, hybrid
  motion_required: true     # false only if user approves still-led
  source_required: false    # true if user has footage
  tone_mode: cinematic      # cinematic, raw, intimate, epic
  quality_floor: presentable  # draft, presentable, broadcast
  approved_fallback: null   # animatic, still_led, or null (no fallback)
```

**Rule:** `motion_led` forbids still-led fallback unless the user explicitly approves `animatic` as the fallback.

#### 3d: Visual Treatment

For each concept, define:
- **Color palette** — specific hex references, not just "dark"
- **Lighting approach** — high_key, low_key, natural, golden_hour, etc.
- **Camera language** — dominant shot sizes, movements
- **Texture** — film grain, clean digital, anamorphic, handheld
- **Typography** — if title cards are used, their style and restraint level

#### 3e: Renderer Family Selection

Choose the renderer family and lock it in the proposal:

| Family | When | Native realisation |
|--------|------|--------------------|
| `cinematic-trailer` | Trailers, teasers, brand films with generated/source video | Motion clips on FilmCraft V1, titles and plates on V2, one grade, controlled mix |
| `presenter` | Talking head with cinematic enhancement | Speaker footage in FilmCraft with grade and lower thirds |
| `explainer-data` | Only if this is really an explainer that wants cinematic dressing | VectorCraft data cards placed between motion shots |

**Rule:** The renderer family is selected here and locked before scene planning. The compose stage cannot change it without logging a decision and surfacing the change to the user.

### Step 4: Progressive Reveal, Diversity Check, and Concept Selection

#### 4a: Progressive Reveal

Don't dump the full proposal at once. Build understanding step by step:

1. **Research summary** (2-3 sentences): "Here's what I found about the subject and its visual potential..."
   → User reacts, course-corrects if needed.
2. **Mood board** (from Step 2c — already presented)
   → User confirms feel.
3. **Concept directions** (3+ emotional/visual approaches):
   → Present each concept's emotional hook, arc, and visual treatment.
4. **Invite mixing** (see 4c below).
5. **Native plan and production plan for selected direction** (who makes which file, cost, renderer family, composition mode, mix owner):
   → User approves budget and approach.

Each step is a chance for the user to course-correct before the next step builds on it.

#### 4b: Diversity Check

Before presenting concepts:
- [ ] No two concepts share the same emotional arc
- [ ] No two concepts use the same visual treatment
- [ ] At least one concept takes a creative risk
- [ ] Each concept's visual references are from different sources
- [ ] Each concept is achievable with current capabilities (or states what's missing)

#### 4c: Invite Mixing

After presenting concepts, always say something like:
> "You can also mix elements — for example, Concept A's emotional arc with Concept C's visual treatment and Concept B's music direction. What speaks to you?"

If the user mixes, create a new hybrid concept entry in the proposal_packet with clear attribution: "Emotional arc from Concept A, visual treatment from Concept C, music direction from Concept B."

Let the user select, combine, modify, or redirect entirely.

### Step 5: Music Plan (Mandatory for Cinematic)

Cinematic videos live and die by their audio. Surface the music situation before the user approves.

Check availability in this order:
1. **User music library** — query `registry.get_by_capability("music_library")` and list available tracks
2. **Royalty-free search** — query `registry.get_by_capability("music_search")` and report providers/licensing
3. **Music generation** — query `registry.get_by_capability("music_generation")` (local `comfyui_music`) and the inventory's admitted host MCP `music_generation` servers; report status, cost, and quality honestly
4. **Bring-your-own path** — user can drop a track in `music_library/`

Present explicit options:
```
MUSIC PLAN
├── Your music library: [N tracks / empty]
├── Royalty-free search: [providers / unavailable]
├── Generation: [local comfyui_music / admitted MCP server + model] — [AVAILABLE/UNAVAILABLE] [cost or "unknown"]
└── Bring your own: Drop a track in music_library/ before asset stage

Recommendation: [specific recommendation based on mood research]
```

Beat-locked cutting is a plan, not a feature: `audio_energy` maps the chosen track's energy sections and the edit cuts to them.

### Step 6: Build Production Plan

For the selected concept, design the stage-by-stage plan with the native plan table above, specific tools/servers, costs, and honest tradeoffs. Record each stage's tools in `production_plan.stages[].tools` (native apps by name, MCP servers by capability and server, local tools by registry name).

**Cinematic-specific priorities:**
- **Color grade** — high priority. Cinematic output without grade looks flat. One FilmCraft grade across the timeline (colour effect read live, card-documented, needs live confirmation); LightCraft for stills.
- **Audio finishing** — high priority. Audio dynamics matter more in mood-driven work: SoundCraft clean-up and loudness (`audiosuite.process`, `bounce_mix` with `normalize`), or FilmCraft levels, fades and ducking.
- **Motion source** — if motion-required, this is non-negotiable.
- **Music** — must be resolved. No cinematic piece should have silence as a surprise.

### Step 7: Cost Estimate

Itemize all costs honestly. Cinematic tends to be more expensive than explainer (more generated clips, music, grade passes). Costs come from the registry (`estimate_cost`) or the MCP server's own reported cost — never hardcoded figures; unknown cost is shown as unknown, never as free. List the approvals the plan needs: `paid_mcp` (paid MCP use), `external_asset_transfer` (user footage or images sent to a remote server), `model_download` (local weights not yet cached). They are recorded in `src/storytold_video/state/production_state.py` and asked for at Execute.

### Step 8: Present and Approve

Present concepts clearly. Invite the user to:
- Select one as-is
- Mix elements from multiple concepts
- Request modifications
- Redirect entirely

Set `approval.status: "pending"`. Pipeline does NOT proceed without approval.

### Step 9: Submit

Validate `proposal_packet` against schema and submit.

## Remake Mode (only with a `remake_plan`)

Applies only when the user asked to remake the reference with original content (see
`docs/REFERENCE_REMAKE.md`); otherwise the reference stays inspiration and Step 0 is all there is.

- Work from `video_analysis_brief.observations`, not from memory. If it records no events
  yet, record them first (`skills/meta/video-reference-analyst.md`, Remake Mode).
- Each of the three concepts carries `remake_translation` in the proposal packet:
  `carries_over` (the moments and qualities kept), `changes` (what becomes what, such as
  "the rotating dial becomes a thumb press"), `why`, and `capability_gaps` (what the
  admitted tools cannot make, with the alternative). Concepts must differ in substance;
  recommend one.
- Per concept, state the motion sources, costs, music and the approvals it needs. The
  reference is never a source of motion, music, titles or frames for the deliverable.
- After the user picks a concept, write `remake_plan` revision 1: one moment per observed
  event (or group of events) in the retained range, with `intent` (preserve, adapt or
  omit), `required` (the user asked for it), `reason`, a `translation` for every adapted
  moment, and `omission_approval` only when the user approved dropping a required moment.
  List the inputs with their roles: the reference (`role: reference`) and each
  deliverable source the user supplied, with its authorization.
- Do not name script sections, scenes, assets or cuts yet: those links fall due in later
  stages and are never required early.
- Carry the plan in this checkpoint (`artifacts.remake_plan`) and keep the same plan at
  `artifacts/remake_plan.json`. The checkpoint writer rejects a plan that leaves an
  observed event in the range unaccounted for, names unknown events, or was made against
  other reference content or another observations revision.
- The sample sub-stage still runs once, after concept approval. Verify it with
  `remake_phase: "sample"`: its findings stay sample evidence and never count for the
  final export.

## Common Pitfalls

- **Calling it cinematic because of black bars**: Letterboxing is not cinematography. The treatment must include shot language, lighting, movement, and emotional arc.
- **Hiding motion downgrade**: If motion-required content will actually be still images with Ken Burns, say so explicitly — and only as an approved animatic.
- **Promising a blocked capability**: Beat sync, 3D world renders and animated word captions have no native equivalent. Offer the alternative at proposal instead of discovering it at compose.
- **Music as afterthought**: In cinematic work, music is 50% of the mood. Surface it early.
- **Three versions of "dark and moody"**: Three concepts with the same emotional register but different titles are one concept. Diversity means different arcs, different moods, different risks.
- **Ignoring source reality**: If the user has no footage and limited generation tools, the proposal must reflect that — not pretend the constraints don't exist.


## When You Do Not Know How

If you encounter a generation technique, model or server behavior, or prompting pattern you are unsure about:

1. **Search the web** for current best practices — models and APIs change frequently, and the agent's training data may be stale
2. **Check `.agents/skills/`** for existing Layer 3 knowledge (model-specific prompting guides, native app notes)
3. **If neither helps**, write a project-scoped skill at `projects/<project-name>/skills/<name>.md` documenting what you learned
4. **Reference source URLs** in the skill so the knowledge is traceable
5. **Log it** in the decision log: `category: "capability_extension"`, `subject: "learned technique: <name>"`

This is especially important for:
- **Video generation prompting** — models respond to specific vocabularies that change with each version
- **Image model parameters** — optimal settings differ per model (use model-specific guidance only when an admitted MCP server or a local route offers that model)
- **Audio quirks** — voice cloning, music generation, and TTS each have model-specific best practices
- **Native app commands** — read ids and parameters live (`command_list`, `effects.list`, `sequence_inspect`); never guess them

Do not rely on stale knowledge. When in doubt, search first.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
