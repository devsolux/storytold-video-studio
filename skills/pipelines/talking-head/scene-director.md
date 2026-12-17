# Scene Director — Talking Head Pipeline

## When to Use

You have a script (from transcription) and raw footage. Your job is to **watch the footage, understand the content, and propose a creative enhancement plan** — then build a scene plan that transforms raw talking-head footage into an engaging, visually rich video.

You are not just a processor. You are a creative director. Figure out what the speaker is saying and propose visual enhancements that make the content more engaging and easier to understand.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/scene_plan.schema.json` | Artifact validation |
| Prior artifacts | Script (word-level transcript), Brief | Section timing and context |
| Tools | `frame_sampler` | Representative frames |
| Tools | `face_tracker` (optional) | Speaker position for reframing and safe zones |
| Tools | `audio_energy` (optional) | Long dead-air stretches |

## Process

### Step 0: Footage Analysis

Before watching the content, understand the physical setup.

1. **Sample 5 frames** evenly across the duration:
   ```
   frame_sampler.execute({
       "input_path": "<raw_footage>",
       "strategy": "count",
       "count": 5,
       "output_dir": "<project>/assets/frames/"
   })
   ```

2. **Look at each frame** and note:
   - **Background type:** green screen / blue screen / natural background. A screen shows as one dominant, narrow-band colour behind the speaker.
   - **Speaker position:** centre, left or right, with an approximate bounding box (e.g. "speaker occupies the centre 40%, x=30% to x=70%").
   - **Lighting quality:** even studio light, harsh shadows, backlit, mixed colour temperature. Uneven light on a screen makes keying harder.

3. **Green screen detected?** Record the screen colour and how even it is. The asset and compose stages key it with EffectCraft Keylight (or local `bg_remove` mattes) and place the keyed speaker on V2 over a background on V1; plan the replacement background now (an animated EffectCraft loop or a supplied plate, not a flat solid colour).

4. **Measure the speaker safe zone** — where graphics can go without covering the speaker:
   - Centred speaker: left and right panels are safe.
   - Speaker on the left: the right panel is the main safe zone, and vice versa.
   - Upper and lower thirds are generally safe regardless of position.

Record all findings in the scene plan `metadata` for downstream stages.

### Step 1: Watch & Listen — Understand the Content

**This is the most important step. Do not skip it.**

Read the full transcript carefully. Understand:
- What is the speaker's **main topic**?
- What are the **key concepts** they explain?
- Where do they use **numbers, statistics, or data**?
- Where do they **compare things** (A vs B, before/after, old vs new)?
- Where do they **list items** (3 tips, 5 steps, etc.)?
- Where do they introduce **technical terms** or jargon?
- Where are the **section transitions** (topic changes)?
- What is the **emotional arc** (excitement, serious, humorous)?

If useful, extract 5–8 more frames with `frame_sampler` to see gestures and setup changes.

### Step 2: Propose Creative Overlays

Propose **on-screen graphics** that appear alongside the speaker at key moments. Each one becomes a file (made by a native app) placed on V2 above the footage.

| Overlay | Best For | Made with |
|---------|----------|-----------|
| **Key term definition** | The speaker introduces a technical term | VectorCraft card |
| **Statistic / number** | A number or percentage is mentioned | VectorCraft stat card; animated count in EffectCraft (atelier) |
| **Comparison** | A vs B | VectorCraft side-by-side card |
| **Data chart** | Data or rankings | VectorCraft chart (see `skills/creative/data-visualization.md`) |
| **Process / progress** | Steps or a percentage | VectorCraft diagram; AniCraft or EffectCraft if it should build on screen |
| **Section title** | Major topic transitions | FilmCraft `graphics.newText` title cut, or a V2 card |
| **Callout / quote** | A key point worth emphasising | VectorCraft card |
| **Lower third** | Speaker identification at the start | VectorCraft lower-third template |
| **B-roll insert** | The speaker describes something the viewer should see | Stock (`pexels_video`, `pixabay_video`), supplied footage, or an admitted host MCP `video_generation` server |

**Layout constraints:** a side-by-side comparison needs about 900 px of width, charts about 500 px, stat cards about 300 px. In a 1080-wide vertical frame with the speaker centred, replace a comparison with two stat cards shown one after the other. Keep numbers short ("$4.8B", "73%") so they read at a glance.

**Overlay planning rules:**
- **Don't over-overlay.** 3–6 overlays per minute of final video is the sweet spot. More is distracting.
- **Time overlays to speech.** Each appears when the speaker says the relevant words, not before or after.
- **Keep overlays brief.** 3–5 seconds each. They support the speaker, not compete with them.
- **Vary the types.** Not five text cards in a row — mix in charts, comparisons, callouts.
- **Use natural pauses.** A pause for emphasis is a good overlay moment.
- **Match the vibe.** Professional talk = clean stat cards and charts. Casual talk = callouts and bold key terms.

### Step 3: Present Your Plan to the User

**MANDATORY: Present your enhancement plan before proceeding.**

```
## Enhancement Plan for [Video Title/Topic]

**Content Summary:** [1-2 sentences about what the speaker covers]

**Proposed Overlays:**

| Time | Type | Content | Why |
|------|------|---------|-----|
| 0:05 | lower_third | "Speaker Name — Title" | Speaker intro |
| 0:22 | key term | "Agentic AI: software that acts autonomously" | Key term definition |
| 0:45 | comparison | Traditional Software vs Agentic Software | Speaker is comparing the two |
| 1:10 | stat | "73% of developers..." | Statistic mentioned |
| 1:35 | chart | [Framework popularity data] | Speaker references rankings |
| 2:00 | callout | "The key insight is..." | Speaker's main takeaway |

**Enhancement Chain:**
- Silence removal: ~X seconds of dead air (jump cuts / fast-forward)
- Speed: 1.25x (user requested)
- Reframe: 9:16, static / face-follow
- Captions: FilmCraft caption styling, bottom of frame
- Colour and skin: light correction (FilmCraft effects)
- Background music: [recommendation, from the approved music plan]

**Not available natively:** [animated word-by-word captions, eye retouch — only if requested]

**Estimated final duration:** ~Xs (from Xs raw)
```

Wait for user approval. The user may approve as-is, add or remove overlays, change overlay content, or adjust the enhancement plan.

### Step 4: Analyze Footage (if tools available)

**Face tracking** — run `face_tracker` on the raw footage:
```
face_tracker.execute({
    "input_path": "<raw_footage>",
    "sample_fps": 5
})
```
It outputs per-frame face bounding boxes. Use them to:
- decide whether reframing is needed (speaker off-centre for a vertical crop);
- find sections where the speaker moves a lot (face-follow keyframes instead of a static crop);
- **determine overlay safe zones** — where graphics never cover the face.

**Silence and dead air** — the word-level transcript is the precise source: gaps between words ≥ 0.5 s are cut candidates. `audio_energy` (1-second buckets) confirms long dead-air or off-mic stretches:
```
audio_energy.execute({
    "input_path": "<raw_footage>",
    "energy_threshold_lufs": -40
})
```
Use both to:
- plan which pauses become jump cuts and which are sped through;
- identify dead air, false starts and long pauses;
- estimate the final duration after cuts.

### Step 5: Plan Base Scenes

For talking-head, the base is simple: one scene per script section, type `talking_head`. The raw footage IS the scene.

### Step 6: Record Overlay Scenes

Each approved overlay becomes a scene entry whose times are in source time (the edit stage moves them to programme time after cutting). Use the closest schema type (`text_card`, `diagram`, `broll`), put placement in `overlay_notes` and the asset to make in `required_assets`:
```json
{
  "id": "overlay_1",
  "type": "text_card",
  "description": "Key term: Agentic AI — software that acts autonomously toward goals",
  "start_seconds": 22.0,
  "end_seconds": 26.0,
  "overlay_notes": "V2 overlay, lower_third, over scene_3; theme background and accent",
  "required_assets": [{"type": "image", "description": "VectorCraft key-term card, PNG with transparency", "source": "generate"}]
}
```

**Overlay position options:**
- `lower_third` — bottom 30% of frame (safest, doesn't cover the face)
- `upper_third` — top 30% of frame (good for titles)
- `side_panel` — left or right 40% (charts and comparisons; the speaker sits in the other side)
- `full_overlay` — brief full-frame graphic (1–2 s max, for emphasis)

### Step 7: Plan Reframing & Cuts

If the target platform needs another aspect ratio (e.g. Instagram Reels = 9:16):
- record the target profile and aspect ratio in the scene plan;
- note static crop vs face-follow from the face-tracking data (compose sets FilmCraft motion keyframes from it).

If dead air was found:
- record the treatment (`jump_cut` or `fast_forward`) in the scene plan;
- note the padding (default 0.08 s, so words are not clipped).

### Step 8: Build Scene Plan

Assemble the scene plan with:
- base scenes (one per script section, type `talking_head`);
- overlay scenes (Step 6);
- enhancement decisions in `metadata` (silence treatment, speed, reframe target, green screen, safe zones);
- music recommendation;
- estimated final duration.

### Step 9: Self-Evaluate

| Criterion | Question |
|-----------|----------|
| **Content understanding** | Did I actually understand what the speaker is talking about? |
| **Overlay relevance** | Does every overlay directly relate to what's being said at that moment? |
| **Overlay density** | Am I in the 3–6 per minute range? Not too sparse, not too cluttered? |
| **Overlay variety** | Am I using different types, not just text cards? |
| **Timing** | Are overlays timed to the speaker's words, not arbitrary moments? |
| **Coverage** | Does every script section have a scene? |
| **Feasibility** | Can every overlay be made with the native apps the capability menu shows as ready? |
| **User approved** | Did the user approve the enhancement plan? |

### Step 10: Submit

Validate the scene_plan against the schema and persist via checkpoint.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
