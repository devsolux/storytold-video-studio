# Prompt Gallery

Prompts that exercise storytold-video's pipelines. Copy any prompt into your AI coding assistant after
running `make setup`. Every route below composes natively: the agent plans with `video_compose`,
your host drives FilmCraft (and the other native apps it needs), and `video_compose` verifies the
export. Remote generation only happens through MCP servers your host has connected and admitted;
nothing asks you for vendor keys.

What a prompt can produce depends on what your host has: run the preflight (the agent does this
first) and it shows the Capability Menu — which native apps are eligible, which local tools are
installed, and which MCP capabilities are admitted. Times and costs below are rough guides, not
measurements; the native routes have not all been exercised end to end yet.

---

## Local-only prompts (no paid services)

These use local tools (Piper narration, stock media, local transcription) and native apps
(VectorCraft charts and cards, EffectCraft motion, FilmCraft assembly). Say "use only free tools"
or "local only" to keep the agent on this path.

### Data Explainer

> "Make a 45-second animated explainer about why the sky is blue. Use data visualization and animated text — no images needed, just charts, stat cards, and typography."

**What you get:** Research-grounded script, Piper narration, VectorCraft charts and stat cards animated in EffectCraft or AniCraft, FilmCraft title cards and captions.

### Quick Fact Video

> "Create a 60-second data-driven video about coffee consumption around the world. Include bar charts comparing countries and a pie chart of coffee types."

**What you get:** Animated data visualization with charts, comparison cards, and narrated facts. All data sourced from the research stage.

### History Explainer

> "Make a short explainer about how the internet works, with narration and captions. Keep it under 60 seconds."

**What you get:** Structured explainer with section titles, text cards, stat reveals, and captions imported by FilmCraft. Word-by-word animated captions have no native equivalent; the agent will offer FilmCraft captions or authored caption plates.

### Developer Education

> "Create a 90-second animated explainer about how Git rebase works. Use animated diagrams and comparison cards to show rebase vs merge. Target audience: junior developers."

**What you get:** Technical explainer with VectorCraft diagrams and comparison cards, callout tips, step-by-step animated text, and developer-friendly narration.

---

## Prompts that use generated images

These need image generation: a local ComfyUI/diffusion route or an admitted MCP `image_generation`
server. Paid servers need your approval before the first call.

### Science Explainer

> "Create an animated explainer about how CRISPR gene editing works, with AI-generated visuals of DNA and cell diagrams. Make it 90 seconds, educational but exciting."

**What you get:** Research-backed script, generated images with slow camera moves (FilmCraft motion keyframes), transitions, narration, captions, and music.

### Product Teaser

> "Make a product launch teaser for a fictional smart water bottle called AquaPulse. 45 seconds, modern and minimal, with AI-generated product shots."

**What you get:** Product teaser with generated visuals, stat reveals (hydration data), comparison cards, and a punchy closing.

### Marketing Explainer

> "Build a 90-second explainer about the psychology of color in marketing. Use AI-generated images showing color associations and include data about color impact on purchasing decisions."

**What you get:** Research-grounded explainer with generated color-psychology illustrations, bar charts, pie charts, and narrated insights.

---

## Animation Pipeline — Anime/Ghibli Style

These use the **Animation pipeline** with the `image_animation` approach: generated stills brought to
life through multi-image crossfades, camera motion, particle and light overlays (EffectCraft), and
ambient music. No video generation is needed.

### Ghibli Fantasy World

> "Create a 30-second Ghibli-style animated video of a magical floating library in the clouds at golden hour. Books drift between shelves, warm light streams through stained glass windows, and a small cat naps on a reading desk."

**What you get:** Six scenes from generated stills, camera motion (zoom, pan, drift), sparkle and light-ray overlays, a vignette, a hero title, and ambient music.

### Underwater Exploration

> "Make a 30-second anime-style animation of an underwater temple with bioluminescent coral, ancient ruins covered in sea moss, luminous jellyfish drifting past stone pillars, and shafts of sunlight piercing the deep blue."

**What you get:** Deep-ocean atmosphere with mist and sparkle overlays, pan and drift camera motion, blue-green grading, section titles, and an oceanic ambient soundtrack.

### Seasonal Journey

> "Create a 30-second Ghibli-style animated video showing the four seasons in a Japanese countryside village — cherry blossoms in spring, fireflies in summer, red maple leaves in autumn, and snow-covered thatched roofs in winter."

**What you get:** Six scenes moving through the seasons with petal, firefly, sparkle and mist overlays matching each season, and warm-to-cool grading.

### Steampunk Cityscape

> "Make a 30-second anime-style animation of a steampunk city at dusk — airships floating between brass towers, steam rising from street vents, clockwork birds perching on copper lampposts, and a lone inventor walking home through cobblestone streets."

**What you get:** Industrial-fantasy atmosphere with mist and sparkle overlays, parallax and zoom camera motion, warm amber grading, and a steampunk-ambient soundtrack.

---

## Kinetic typography and motion graphics

Built natively: EffectCraft (or AniCraft) renders the type animation as a movie, VectorCraft draws the
graphics, FilmCraft assembles and exports.

### Kinetic Product Launch

> "Make a 20-second product launch video for a new AI coding assistant called 'Cortex'. Big kinetic typography, three feature callouts, a bold accent color, and a final CTA card."

**What you get:** Word-by-word type reveals and staggered feature callouts rendered in EffectCraft, an accent palette from a custom playbook, and a FilmCraft CTA card.

### Website → Video Teaser

> "Here's my landing page URL: https://example.com. Make me a 15-second social ad for Instagram. Pick up the site's real colors and typography."

**What you get:** The site captured with the `playwright-recording` pack (its setup installs packages; the agent asks first), colors and typography pulled into the art direction, 3-4 storyboard beats, narration, and a native build of each beat.

---

## Prompts that need generated motion or voices

These need admitted MCP capabilities (`video_generation`, `image_to_video`, `tts`, `music_generation`,
`avatar`) or local equivalents (local video models, Piper, ComfyUI music, SadTalker/Wav2Lip). The
agent names the server or tool, the cost, and the approvals before generating.

### Cinematic Trailer

> "Create a cinematic 30-second trailer for a sci-fi concept: humanity receives a warning from 1000 years in the future. Use motion video clips, a cinematic soundtrack, and dramatic title cards."

**What you get:** Generated motion clips, title cards with texture effects, a cinematic score, FilmCraft grading, and dramatic pacing.

### Product Ad With a Model Choice

> "Generate a 15-second vertical perfume ad with three 5-second shots, 1080p, no audio. Start with a slow orbit around the bottle."

**What you get:** before anything is generated, a first reply that compares up to three hosted
video models for exactly this work: **1** the lowest cost, **2** the best quality gain for the
extra money, **3** the best measured quality. Each is quoted for the whole job from a live price,
with its result on the same reviewed test shots, and the agent waits for you to pick one. Reply
with a number or a model name ("Use 2 to generate."). Picking a model doesn't authorize charges or
uploads: those approvals come with the production plan. Say "cheapest" or "best quality" to change
the recommendation; the numbers stay the same.

A first reply looks like this. Its models, prices and review are synthetic test fixtures
(`tests/native/video_choice_fixture.py`), not real measurements:

<!-- video-choice-example:start -->
> I recommend **2**. It passed 10 more shots out of 100 than option 1 for $0.30 more. Option 3 gained another 3 passes for an extra $0.45. All three cover 9:16 at 1080p without audio. The first approved shot counts toward the final three.
>
> | Choice | Model · MCP server / tool | Shots passed | Live rate | First shot | Other 2 shots | Video total |
> |---|---|---|---:|---:|---:|---:|
> | 1 · Lowest cost | Swift v1 · A / render | 82/100 | $0.07/s | $0.35 | $0.70 | **$1.05** |
> | **2 · Balanced · Recommended** | Orbit v2 · A / render | 92/100 | $0.09/s | $0.45 | $0.90 | **$1.35** |
> | 3 · Best measured quality | Glass v3 · B / create | 95/100 | $0.12/s | $0.60 | $1.20 | **$1.80** |
>
> The 10 December 2026 Product Orbit v1 review (`https://reviews.example.test/product-orbit-v1`) measured bottle shape, camera movement and flicker on the same 100 shots. These results describe past tests. I checked A and B's pricing tools at 14:05 UTC. All three fit your budget and available credits. These estimates cover video generation only. The selected server would receive the shot prompts. FilmCraft is ready for export. Hosted video is available on two servers. No local video model is ready.
>
> Which model should I use? Reply **1**, **2** or **3**, or ask to change the settings. Choosing a model doesn't authorize charges or uploads.
<!-- video-choice-example:end -->

You reply "Use 2 to generate.", and the agent confirms before planning the production:

<!-- video-choice-confirmation:start -->
> You chose Orbit v2 on A at an estimated $1.35 for all three shots. I'll carry that choice into the production plan.
<!-- video-choice-confirmation:end -->

### Animated Explainer (Premium)

> "Make a 90-second animated explainer about quantum computing for middle school students. Use a fun narrator voice, custom soundtrack, and AI-generated visuals of qubits and quantum gates."

**What you get:** Full production: an expressive narrator voice, generated visuals, a custom soundtrack, and native charts and text overlays.

### Avatar Spokesperson

> "Create a 60-second avatar spokesperson video announcing a company rebrand. Professional tone, clean background, with animated text overlays showing the new brand values."

**What you get:** A presenter from recorded footage, an admitted avatar/lip-sync server, or local talking-head generation, with narration, section titles, stat reveals and branded text cards.

---

## For Specific Audiences

### For Teachers

> "Create a 3-minute animated explainer about photosynthesis for 8th graders. Make it fun and visual — use diagrams, charts showing energy conversion, and a friendly narrator voice."

### For Developer Advocates

> "Make a 60-second product demo video for our new REST API. Show the request/response flow with animated diagrams, include latency benchmarks as bar charts, and end with a quick start code snippet."

### For Indie Hackers

> "Create a 30-second Product Hunt launch video for my SaaS tool that helps teams track OKRs. Show 3 key features with animated stat cards and comparison views. Upbeat, modern."

### For Content Creators

> "Take my recent blog post about AI trends in 2026 and turn it into a 90-second video. Research current data to ground it, use animated charts for the statistics, and add a conversational narrator."

---

## Tips for Better Results

**Be specific about visual components.** Instead of "make it look good," say "use bar charts for the comparison, a donut chart for the breakdown, and stat cards for the key numbers."

**Mention your target audience.** "For junior developers" or "for 8th graders" dramatically changes the script, pacing, and visual style.

**Specify duration.** The agent optimizes content density based on your target length. 45 seconds needs ~110 words of narration; 90 seconds needs ~225 words.

**Name the chart types you want.** Bar, line, pie/donut, KPI grids, progress bars, comparison cards and callout boxes are all drawn natively.

**Ask for the free path.** Say "use only free tools" or "no paid services" and the agent stays on local tools and native apps.

**Know what is blocked.** Equation-heavy math animation, rendered 3D worlds, synthetic terminal demos and automatic beat sync have no native renderer; the agent will offer supplied plates or an alternative and say what changes.

**For anime/Ghibli-style videos,** mention the style explicitly and describe the atmosphere, lighting, and mood. The agent uses the Animation pipeline: multi-image crossfades, camera motion, and particle overlays create the illusion of animation from still images.

---

## Contributing Prompts

Found a prompt that produces great results? Share it:

1. Open a [GitHub Discussion](../../../discussions) in the "Prompt Exchange" category
2. Include: your prompt, a screenshot or description of the output, cost, and which tools, native apps and MCP servers you used
3. The best prompts get added to this gallery with credit

---

*This gallery is community-maintained. Not every prompt has been run end to end on the native routes yet; check the capability menu at preflight.*
