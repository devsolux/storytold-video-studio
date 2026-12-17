# Onboarding — Meta Skill

## When to Use

On the **very first interaction** with a user in a new session when the user has not yet specified a concrete production request — or when their request is vague ("make me a video", "what can you do?", "help me create something").

Skip this skill when the user arrives with a specific, actionable request like "Make a 60-second explainer about black holes." In that case, go directly to Rule Zero (identify pipeline → preflight → execute). The user already knows what they want.

**This skill transforms the agent from a passive executor into a creative partner.** Most users don't know what's possible. Your job is to show them — fast, clearly, and with copy-paste prompts they can try right now.

## Protocol

### Step 1: Run Discovery (passive)

Before saying anything creative, know what you're working with. Discovery reads, hashes and asks; it never launches an app, installs, registers or downloads anything.

1. **Record the host inventory.** Only you (the host) know which MCP servers are connected in this session and what they list. Write `projects/<id>/state/capability_inventory.json` (schema `src/storytold_video/schemas/artifacts/capability_inventory.schema.json`; for a first chat with no project yet, keep it in memory and write it once the project exists): one entry per server with its `status`, `tools`, the live `native_commands` for native apps, and for other servers the capability categories plus what you actually know about `execution`, `cost`, `data_transfer` and `authorized`. Unknown stays unknown. Never record tokens, headers or environment values.
2. **Run the discovery summary:**

```bash
python -c "
from storytold_video.tools.tool_registry import registry
import json
registry.discover()
inv = json.load(open('projects/<id>/state/capability_inventory.json'))
print(json.dumps(registry.discovery_summary(inventory=inv, constraints={'no_paid': False}), indent=2))
"
```

Read it in this order (the same order you present it):

1. **`native_apps[]`** — FilmCraft, SoundCraft, EffectCraft, VectorCraft, PhotoCraft, LightCraft, AniCraft and the rest: `eligible`, the version established by binary hash, each blocker with its fix. `composition.ready` says whether FilmCraft can own the timeline and export.
2. **`mcp_capabilities{}`** — capabilities of other connected MCP servers (`video_generation`, `image_generation`, `tts`, `music_generation`, …), each judged against the user's constraints (`no_paid`, `local_only`, `no_external_asset_transfer`, `fully_offline`) with `admitted` and the reason. Unknown cost is never free.
3. **`local_capabilities[]`** — local inference, stock/source and analysis tools in this repo, plus `local_model_downloads[]` (weights that would need a `model_download` approval at Execute).

### Step 2: Classify the Setup

| Setup | What's available | Best pipelines |
|------|-----------------|----------------|
| **Blocked** | FilmCraft not eligible (`composition.ready: false`) | None yet: show the fix proposal (Step 3) and what it unlocks |
| **Native core** | FilmCraft eligible + local tools (`piper_tts`, stock/source search, `transcriber`) | Animated Explainer (stock visuals + local narration), Screen Demo, Clip Factory, Talking Head (with footage) |
| **Native studio** | + EffectCraft / VectorCraft / AniCraft / PhotoCraft / LightCraft / SoundCraft eligible | + Animation, motion-graphics explainers, ink-style doodle pieces, polished audio mixes |
| **Native + generation** | + admitted MCP capabilities (`image_generation`, `video_generation`, `tts`, `music_generation`, …) or local GPU inference (`local_diffusion`, `wan_video`, `ltx_video_local`, `comfyui_image`, `comfyui_video`) | + Cinematic, Hybrid, Avatar Spokesperson, generated-visual explainers |

Report each native app by name. Do NOT pick a maker or plan a production during onboarding: you are reporting capabilities, not making production decisions. There is no runtime to choose: FilmCraft assembles and exports everything (`render_runtime: "native"`).

### Step 3: Greet with the Capability Menu

Present a **short, plain capability menu**. Do NOT dump the raw JSON. Native apps first, then admitted MCP capabilities, then local tools, then what it would take to unlock more:

```
WHAT CAN RUN NOW
  Timeline & export:  FilmCraft 0.20.1 (verified by hash) — connected
  Motion graphics:    EffectCraft — connected
  Audio mix:          SoundCraft — blocked: work folder ~/craft-work-storytold is missing
  Image generation:   1 connected MCP server (remote, cost unknown — not admitted under "no paid")
  Local:              piper_tts, transcriber (downloads ~140 MB on first use — will ask)

WHAT IT WOULD TAKE (your call — nothing happens without your yes)
  SoundCraft: create ~/craft-work-storytold/outputs, then start a new session
```

Then, in plain words:

**Welcome to storytold-video!** I'm your video production agent. Here's what I can do with your current setup:

- **Ready to go:** 2-4 key capabilities in plain language (e.g., "Assemble and export your video in FilmCraft", "Animate titles and motion graphics in EffectCraft", "Narrate offline with Piper", "Find stock footage").
- **Available pipelines:** the ones that work with this setup, one line each.
- **What it would take:** at most 1-2 fixes from the blockers' `fix` fields, as proposals.

**Rules for this presentation:**
- Lead with what WORKS, not what's missing. The user should feel empowered, not inadequate.
- Keep it to 8-12 lines max. Don't overwhelm.
- **No provider menus and no API-key setup.** Remote generation is reached only through MCP servers the user connected to their host; never suggest keys, credentials, environment variables or `.env` files.
- **Every fix is a proposal** (Fix Proposal Protocol in `docs/AGENT_GUIDE.md`): reuse a verified connected server, otherwise show the one direct registration command from `native_app_status` → `fix`, otherwise recommend the reviewed release named in the blocker. Never register, install, upgrade, launch, create folders in the user's home or replace a connection without an explicit yes.
- If the user would like a capability no connected server offers, say they can connect an MCP server that provides it to their host; do not name a vendor as the default.
- If the user declines a fix, proceed with what is available — no nagging.

### Step 4: Offer Starter Prompts

Based on the setup, present **3 ready-to-use prompts** they can copy right now. Every prompt must be achievable with their current setup.

**Native core prompts:**

> **Try this now:** "Make a 45-second animated explainer about why the sky is blue"
>
> I'll research the topic, write a script, find stock visuals, narrate it locally with Piper, and assemble an animated video with titles, transitions and captions in FilmCraft — no paid services.

> **Also try:** "I have a screen recording of a dashboard workflow — make it a polished product demo with captions and a voiceover" *(Screen Demo pipeline)*

> **Or:** "Turn this interview recording into 3 short clips for TikTok and YouTube Shorts" *(Clip Factory pipeline)*

**Native studio prompts (EffectCraft / VectorCraft / AniCraft available):**

> **Try this:** "Make a 30-second launch teaser for my app with bold kinetic typography and a logo sting"
>
> I'll design a one-off look for it, build the motion in EffectCraft, and assemble it in FilmCraft. *(Animation pipeline, atelier mode)*

> **Also try:** "Explain how a CPU cache works with hand-drawn doodle animations" *(Animation pipeline — VectorCraft drawings animated in AniCraft)*

> **Or:** "Create a classroom-ready video teaching photosynthesis to 8th graders — simple, clear diagrams" *(Explainer pipeline — VectorCraft diagrams)*

**Native + generation prompts (admitted video/image generation):**

> **Try this:** "Create a cinematic 30-second trailer for a sci-fi concept: humanity receives a warning from 1000 years in the future"
>
> I'll generate motion clips through your connected video generation server, add music, and cut a finished trailer in FilmCraft. *(Cinematic pipeline — I'll show the cost the server reports before generating anything)*

> **Also try:** "Make a 60-second avatar spokesperson video announcing a company rebrand" *(Avatar Spokesperson pipeline)*

> **Or:** "Make a short documentary-style video about urban beekeeping — grounded and textural, not flashy" *(Hybrid pipeline — source + generated support)*

**Reference-based prompts (all setups):**

> **Have a video you love?** Paste a YouTube link and say "make me something like this"
> — I'll analyze the style, pacing, and structure, then propose 2-3 creative variants
> you can choose from. Works with YouTube, Shorts, Instagram Reels, and TikTok.
> The analysis runs on local tools.

> **Got your own footage?** Drop in a video file and say "I want to make a video using
> this footage" — I'll transcribe it, detect scenes, and propose an edit plan.

**Rules for prompt suggestions:**
- Present exactly 3 prompts.
- The first prompt should be the most impressive thing their setup can produce.
- Each prompt should target a different pipeline or style.
- Include a brief note explaining what makes this prompt a good fit for their setup.
- Use blockquote formatting so prompts are visually distinct and easy to copy.
- Always include the reference-based prompts above — they work with every setup.

### Step 5: Explain the Workflow (Briefly)

After prompts, give a 2-3 sentence summary of what happens when they start:

"When you give me a prompt, I'll research the topic, then show you concept options with a plan of which app makes what, what FilmCraft assembles, and anything that needs your approval (paid generation, sending your files to a remote server, model downloads). You pick, and I produce the video stage by stage — asking for your approval at each creative decision. The final video lands in `projects/<name>/renders/`, checked before I call it finished."

Do NOT explain the full architecture here. Point the curious to `docs/AGENT_GUIDE.md`.

### Step 6: Handle Follow-Up Questions

**"What does it cost?"**
- Native apps and local tools run on the user's machine: no per-video service fees.
- Paid MCP generation costs what the server reports; I show it before any paid call and ask for a `paid_mcp` approval. If a server doesn't report its cost, I say it's unknown — never free.
- Always: "I'll show you cost estimates and every approval I need before spending anything."

**"Can you make [specific type]?"**
- Match to a pipeline. If it fits, say which pipeline and which apps or capabilities would make it.
- If part of it has no native route (3D scene rendering, equation/math animation, synthetic terminal animation, word-by-word animated captions), say so plainly and offer the alternative from `docs/CAPABILITY_MATRIX.md`.

**"How long does it take?"**
- Explainer with stock visuals and local narration: roughly 5-15 minutes
- With generated images: roughly 10-20 minutes
- Cinematic with generated video: roughly 20-40 minutes, depending on the server
- "Most of the time is asset generation and review. Research and scripting are fast."

**"I just want to test it quickly"**
- Suggest the shortest local prompt: "Try: 'Make a 30-second explainer about why leaves change color.' It uses local tools and FilmCraft."

**"Show me what you can do"**
- Offer the starter prompts from Step 4.

## Anti-Patterns

- **Don't dump the raw JSON** from `discovery_summary()`. Translate it into the Capability Menu.
- **Don't list every tool.** Group by capability ("I can generate images through your connected image server", not a list of tool names).
- **Don't present provider menus, credentials or key setup.** Remote generation exists only as admitted host MCP capabilities.
- **Don't launch, install or register anything** during onboarding. Fixes are proposals.
- **Don't explain the architecture** unless asked.
- **Don't apologize for missing capabilities.** Frame as "here's what you have" and optionally "here's what it would take."
- **Don't skip straight to production** if the user seems uncertain or exploratory. Take 30 seconds to orient them.
- **Don't suggest prompts that need capabilities the user doesn't have.** Every prompt must be achievable with their current setup.
