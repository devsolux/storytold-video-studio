# storytold-video Provider Guide

storytold-video does not call hosted generation APIs directly. It works with
two kinds of providers:

1. **MCP servers your AI host has connected.** All remote generation (video,
   image, 3D, TTS, music, sound effects, avatars, voice conversion, upscaling)
   happens through them. The host discovers them and reports them in a
   capability inventory; their credentials stay with the host.
2. **Tools in this repository** that run on your machine (local inference) or
   fetch existing media (stock search, downloads, transcripts, music library).

No API key is required to start. There are no provider-specific Python
wrappers for hosted generation APIs: each hosted capability is an MCP server
the host connects. What each production capability uses, with status and
evidence, is in [CAPABILITY_MATRIX.md](CAPABILITY_MATRIX.md).

---

## Quick Start

| You want | Set up |
|----------|--------|
| Remote video, image, voice, music, sound effects, avatars, 3D or upscaling | Connect an MCP server for that capability in your AI host. Nothing to configure here. |
| Free offline narration | `make setup` or `pip install -e ".[tts]"` (see [Piper TTS](#piper-tts)) |
| Free stock footage and photos | `PIXABAY_API_KEY` and/or `PEXELS_API_KEY` (free keys; Pexels has paused new keys), plus the keyless and optional sources in [Source Acquisition](#source-acquisition) |
| Free music and sound clips | `FREESOUND_API_KEY`, `PIXABAY_API_KEY`, or a local `music_library` folder |
| Local AI video on your GPU | `STORYTOLD_LOCAL_ENABLED=true` and `STORYTOLD_LOCAL_MODEL` (see [Local video generation](#local-video-generation-gpu-required)) |
| Local AI images | `local_diffusion`, `qwen_image_21` or a local ComfyUI server |
| Transcription | `pip install faster-whisper` for the local `transcriber` |

All variables are listed with comments in [`.env.example`](../.env.example).

---

## Remote Generation Through Host-Connected MCP Servers

### How discovery works

The AI host owns every MCP connection. During Discover it records the servers
and tools it observes in `projects/<id>/state/capability_inventory.json`.
Refresh the inventory before Execute. It expires after two hours. The inventory
records observations, and authorization comes from the user. See the
[inventory schema](../src/storytold_video/schemas/artifacts/capability_inventory.schema.json)
and [validation and policy checks](../src/storytold_video/native/inventory.py).

Each server entry records:

| Field | Values | Meaning |
|-------|--------|---------|
| `capabilities` | inventory categories (below) | What the host classified the server as able to do |
| `execution` | `local` / `remote` / `unknown` | Whether the work runs on this machine. A localhost endpoint can still call a cloud service, so only host-verified local execution counts as `local`. |
| `cost` | `free` / `paid` / `unknown` | Whether a call can spend money. **Unknown cost is never treated as free.** |
| `data_transfer` | `none` / `uploads_inputs` / `unknown` | Whether your prompts, images, audio or footage leave the machine |
| `authorized` | `true` / `false` / text | Whether the user has authorized using the server. A server marked `false` is never used. |

Inventory categories: `image_generation`, `image_edit`, `video_generation`,
`image_to_video`, `video_extension`, `tts`, `voice_clone`, `music_generation`,
`sound_effects`, `lip_sync`, `avatar`, `upscale`, `background_removal`,
`3d_generation`, `transcription`, `analysis`, `translation`, `research`,
`stock_media`, `source_acquisition`, `3d_scene_rendering`.

### Policies

The user's constraints are independent and all apply at once
(`storytold_video.native.inventory.policy_admits`):

| Policy | A server is admitted only if |
|--------|------------------------------|
| `no_paid` | `cost` is `free` (a server with `paid` or `unknown` cost is excluded) |
| `local_only` | `execution` is `local` |
| `no_external_asset_transfer` | `data_transfer` is `none` (`uploads_inputs` or `unknown` is excluded) |
| `fully_offline` | `execution` is `local` |

Whatever the policy, a server the user has not authorized is not used, and
spending still follows the budget and approval rules of the pipeline.
`policy_admits` rejects only an explicit `"authorized": false`; before a
hosted route is used, the host also confirms the user's affirmative
authorization, because an unknown authorization is not consent (see
[Choosing a hosted route](#choosing-a-hosted-route)).

### What the selectors do

`video_selector`, `image_selector` and `tts_selector` rank **local tools only**.
They never ask for an API key and never call a hosted API. When no local tool
fits the request (none installed, none ready, or none that supports the
operation or requested model), the selector returns a structured route instead
of a result:

```json
{
  "route": "host_mcp",
  "capability": "video_generation",
  "reason": "No local video_generation tool is ready on this machine (cogvideo_video, comfyui_video, hunyuan_video, ltx_video_local, wan_video not set up).",
  "operation": "image_to_video",
  "inventory_categories": ["image_to_video", "video_generation"],
  "local_tools_considered": ["cogvideo_video", "comfyui_video", "hunyuan_video", "ltx_video_local", "wan_video"]
}
```

The call reports `success: false` (nothing was generated). The agent then
picks a connected server from the capability inventory for that capability,
applying the policies above and the order in
[Choosing a hosted route](#choosing-a-hosted-route). The selector does not
name a server or rank vendors; it cannot see the host's connections.

Stock search tools (`pexels_*`, `pixabay_*`) are listed under the
`image_generation` / `video_generation` capabilities for discovery, but the
selectors do not rank them as generators. They stay available as explicit
source tools and as degraded fallbacks.

### Which capability to look for

| You want | Capability to look for in the inventory | Local alternative in this repo |
|-----------------|------------------------------------------|--------------------------------|
| Hosted text-to-video | `video_generation` | `wan_video`, `hunyuan_video`, `ltx_video_local`, `cogvideo_video`, `comfyui_video` |
| Hosted image-to-video | `image_to_video` (or `video_generation`) | `wan_video`, `hunyuan_video`, `ltx_video_local`, `cogvideo_video` (5B), `comfyui_video` |
| Hosted video extension | `video_extension` | `wan_video` (chained segments, `first_last_frame`) |
| Hosted image generation | `image_generation` | `local_diffusion`, `qwen_image_21`, `comfyui_image` |
| Hosted image editing | `image_edit` | none |
| Cloud TTS | `tts` | `piper_tts` |
| Voice cloning / voice conversion | `voice_clone` | none |
| Music generation | `music_generation` | `comfyui_music`; existing tracks via `music_library`, `freesound_music`, `pixabay_music` |
| Sound effects | `sound_effects` | none (`freesound_music` searches existing Freesound audio) |
| Avatars / talking heads | `avatar` | `talking_head` (SadTalker, MuseTalk) |
| Lip sync | `lip_sync` | `lip_sync` (Wav2Lip) |
| Upscaling | `upscale` | `upscale` (Real-ESRGAN) |
| Background removal | `background_removal` | `bg_remove` (rembg) |
| 3D asset generation | `3d_generation` | none |

### Hosted providers and their MCP servers

These providers offer hosted generation. storytold-video reaches each one only
through an MCP server connected to your AI host, and holds no keys for them:
connecting a server is your (or your administrator's) action in the host, and
the agent records it in the capability inventory. Only servers published by the
provider itself are listed; community servers exist for many of them.

Servers change often. This table reflects each provider's own documentation as
checked on 17 December 2026; confirm the linked page and the server's live tool
list before you rely on a capability. **Remote** is a hosted endpoint the host
connects to. **Local** is a server process the host starts on your machine;
it still calls the provider's API. A key a server needs goes in the host's MCP
server configuration, not in this repository's `.env`.

Every generation call sends prompts and input assets to the provider and is
usually billed, so it needs the approvals described under
[Policies](#policies): unknown cost is never free.

**Multi-model platforms**, in the order [Choosing a hosted route](#choosing-a-hosted-route)
prefers them:

| Provider | What the server offers | Server | Access and billing |
|---|---|---|---|
| [muapi.ai](https://muapi.ai/docs/mcp) | Image generation and editing, text- and image-to-video, lip sync, music, sound effects, upscaling and background removal across many models (Veo, Kling, Wan, Seedance, FLUX and others); see [Using muapi.ai](#using-muapiai) | Remote: `https://api.muapi.ai/mcp`; local: `muapi mcp serve` from the `muapi-cli` package | muapi API key, set in the host; muapi credits |
| [fal.ai](https://fal.ai/docs/documentation/setting-up/mcp) | Search, price and run any model in the fal catalogue (image, video and audio) | Remote: `https://mcp.fal.ai/mcp-relay` | Sign in with fal; runs use fal credits at API prices |
| [Runway](https://runway.com/mcp) | Image and video generation (Runway's example prompts also use music, sound-effect and 3D tools); models include Gen-4.5, Seedance 2.5, Kling 3.0, Veo 3.1 and Nano Banana Pro | Remote: `https://mcp.runwayml.com/mcp` | Sign in with Runway; Runway credits; model access depends on the plan |
| [Atlas Cloud](https://www.atlascloud.ai/docs/en/mcp-server) | Image (including Hunyuan 3D), video and text-to-speech models | Local: `npx -y atlascloud-mcp` (Node.js 18 or later); generation runs on Atlas Cloud | `ATLASCLOUD_API_KEY`; pay per use |
| [Comfy Cloud](https://docs.comfy.org/agent-tools/mcp) (Comfy Org) | ComfyUI templates and workflows, plus partner models (Black Forest Labs, Gemini, OpenAI, Ideogram, Seedance and others) | Remote: `https://cloud.comfy.org/mcp`; local `comfy-mcp` for a ComfyUI on your machine | Sign in or API key; generation needs a Comfy Cloud subscription, partner models spend credits |
| [Replicate](https://replicate.com/docs/reference/mcp) | Search, compare and run any Replicate model | Remote: `https://mcp.replicate.com/sse`; local: `npx -y replicate-mcp` | Replicate API token; usage billed by Replicate |

**Video, image, avatars and 3D**

| Provider | What the server offers | Server | Access and billing |
|---|---|---|---|
| [Kling AI](https://kling.ai/blog/kling-mcp-cinematic-performance-workflow) | Image generation and image-to-video | Remote: `https://kling.ai/mcp` (global accounts; China accounts use klingai.com) | Sign in with Kling; Kling credits |
| [MiniMax](https://github.com/MiniMax-AI/MiniMax-MCP) | Text-to-speech, voice cloning and design, image and video generation | Local: `uvx minimax-mcp` or `npx -y minimax-mcp-js` | `MINIMAX_API_KEY` and a `MINIMAX_API_HOST` matching the key's region; usage billed |
| [Pika](https://pika.art/mcp) | Images, video, music, sound effects and speech | Remote: `https://mcp.pika.art/mcp` | Sign in with Pika; Pika credits |
| [Higgsfield](https://higgsfield.ai/mcp) | Image and video generation and editing across Higgsfield's and partner models (Ideogram 4.6 and MAGI-2 among them), speech with voice cloning, music, lip sync and dubbing, upscaling, background removal and 3D (Meshy, Tripo, Hunyuan3D, Rodin, TRELLIS); a few entries serve only Higgsfield's own game or Property Studio flows | Remote: `https://mcp.higgsfield.ai/mcp`. Claude's Higgsfield connector is read-only: it lists models, workspaces, the balance and past generations, and its tools point to the full server for generating, editing and uploading | Sign in; every MCP generation spends credits, whatever the plan; the balance tool reads the selected workspace |
| [HeyGen](https://developers.heygen.com/docs/mcp/overview) | Avatar video, text- and image-to-video, voice cloning and design, translation and lip sync | Remote: `https://mcp.heygen.com/mcp/v1/` | Sign in; plan credits; the text-, image- and reference-to-video tools make 5 to 30 second videos; HeyGen recommends its API, not MCP, for apps and automation tools |
| [Black Forest Labs](https://docs.bfl.ai/api_integration/mcp_integration) | FLUX image generation and editing, video generation and upscaling | Remote: `https://mcp.bfl.ai` | Sign in; billed by Black Forest Labs |
| [Ideogram](https://ideogram.ai/features/mcp/) | Image generation and editing (upscale, background removal, vectorise), plus partner image and video models | Remote: `https://mcp.ideogram.ai/mcp` | Sign in; workspace credits |
| [Bria AI](https://docs.bria.ai/mcp-authentication) | Image generation and editing, background removal, upscaling, video background removal | Remote: `https://mcp.prod.bria-api.com/mcp`; local: `uvx bria-mcp` | Bria API token or sign-in; your plan's limits |
| [Meshy](https://docs.meshy.ai/en/api/remote-mcp) | Text- and image-to-3D, retexturing, rigging and animation | Remote: `https://mcp.meshy.ai/mcp` (`mcp.meshy.cn` in China) | Sign in or API key; Meshy credits |
| [Google Cloud Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/mcp) | Gemini `generate_content`, which can return images; no Imagen, Veo, Chirp or Lyria tools | Remote: `https://aiplatform.googleapis.com/mcp/generate` | Google Cloud IAM or an API key |
| [Google GenMedia servers](https://github.com/GoogleCloudPlatform/vertex-ai-creative-studio/tree/main/experiments/mcp-genmedia) | Veo video, Gemini image, Gemini TTS, Chirp 3 HD speech and Lyria music | Local binaries from Google's installer | Google Cloud credentials and a Cloud Storage bucket; Google marks them "not an officially supported Google product" |
| [Alibaba Cloud Model Studio](https://help.aliyun.com/zh/model-studio/cli/mcp-skill) (DashScope) | Image generation, video generation, speech synthesis and speech recognition | Remote: `https://dashscope.aliyuncs.com/api/v1/mcps/<name>/mcp` with `TextGenerateImage`, `VideoGenerate`, `TextGenerateSpeech` or `SpeechGenerateText` | DashScope API key; usage may incur fees; documented on the China site |
| [Tencent Hunyuan](https://cloud.tencent.com/developer/mcp/server/11765) | Hunyuan text-to-image, image-to-image, outpainting and refinement (no video) | Hosted on Tencent Cloud | Tencent Cloud SecretId and SecretKey |

**Speech and music**

| Provider | What the server offers | Server | Access and billing |
|---|---|---|---|
| [ElevenLabs](https://elevenlabs.io/docs/eleven-creative/mcp) | Text-to-speech, voice design, speech-to-text, dubbing, music, sound effects, image and video | Remote: `https://api.elevenlabs.io/v1/mcp-creative` (EU, India and Singapore regions also available) | Sign in; credits as in the ElevenLabs app |
| [Fish Audio](https://docs.fish.audio/overview/mcp) | Text-to-speech, voice cloning, speech-to-text, image and video | Remote: `https://api.fish.audio/mcp` | Sign in; billed like the web app; outputs are public, permanent links |
| [Cartesia](https://docs.cartesia.ai/tools/ai/mcp) | Text-to-speech, speech-to-text, voice cloning and localisation | Remote: `https://mcp.cartesia.ai/mcp`; local: `uvx cartesia-mcp` | Sign in, or `CARTESIA_API_KEY` for the local server |
| [Inworld AI](https://docs.inworld.ai/router/resources/vibe-coding) | Text-to-speech, voice cloning and design, speech-to-text | Local: `inworld mcp` from the `@inworld/cli` package | `INWORLD_API_KEY` or `inworld login` |
| [Azure AI Speech](https://learn.microsoft.com/en-us/azure/developer/azure-mcp-server/tools/ai-services-speech) | Speech-to-text and text-to-speech | Local: Azure MCP Server (`npx -y @azure/mcp@latest server start`); a remote Speech MCP endpoint is documented for Foundry Agent Service | Microsoft Entra ID; Speech usage billed by Azure |
| [Suno](https://suno.com/mcp) | Songs from a text idea or uploaded audio, covers, extensions and visuals (beta) | Remote: `https://api.suno.com/mcp` | Sign in; plan credits |

**No generation server found** (as of 17 December 2026):

- **OpenAI, xAI and LTX (Lightricks)** publish documentation-only MCP servers.
- **Mistral AI's** server manages Mistral Studio workspaces and has no speech or
  transcription tools. storytold-video calls Mistral transcription directly
  (`mistral_stt`).
- **Microsoft Foundry's** server manages agents, models and deployments, with no
  image or speech tools; for speech, use Azure AI Speech above.
- **Modal's** server runs code in Modal sandboxes and has no generation tools.
- **Volcengine** (Ark/Seedance, Jimeng, Doubao speech) has no official
  generation server. Seedance models are offered through Runway, Ideogram and
  Comfy Cloud.

### Choosing a hosted route

Hosted generation prefers the multi-model platforms in this order:

**MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud → Replicate**

For each operation, use the first eligible platform and consider every model it can
serve for that operation. When none of the six qualifies, recommend the best eligible
connected specialist for that operation. Every provider gets the same plan, credit,
budget and privacy checks, and no credits are spent to find out whether a route works.
The order applies within hosted generation: native apps, admitted MCP capabilities and
local tools keep their order in the Capability Menu, and the local selectors stay local.

**Hosted video is the one exception.** For text-to-video, image/reference-to-video and
video extension, the first reply puts up to three verified models to the user (1 Lowest
cost, 2 Balanced, 3 Best measured quality), compared across platforms and specialists by
measured quality for the brief and whole-job cost, and waits for the user's pick.
[`hosted_video_choice.py`](../src/storytold_video/native/hosted_video_choice.py) validates
the evidence, prices the work, assigns the numbers and renders the reply; the platform
order only breaks exact ties between equivalent routes to one model. Preparing the
choices allows read-only checks only: catalog pages, live tool schemas, each route's
pricing tool or the official pricing source listed below, and balance and plan tools.
Nothing is uploaded, generated, test-rendered, reserved or downloaded, and no private
prompt or asset is sent to obtain a quote. Procedure:
[three verified choices](../skills/meta/hosted-route-selection.md#hosted-video-three-verified-choices).

The host owns discovery, credentials and every call. It follows
[`skills/meta/hosted-route-selection.md`](../skills/meta/hosted-route-selection.md);
[`hosted_routing.py`](../src/storytold_video/native/hosted_routing.py) turns the
evidence the host gathered into the labels and order below, offline. There is no
Python MCP client, no direct vendor adapter and no static model list.

#### Evidence to verify on each platform

Check each connected platform against its current documentation and live tool
schemas: the actual server, transport, non-secret account scope, operation, model ID
(and revision where available), controls, output format, completion path, output
expiry and the date of the evidence. Check account access separately: a published
model can be missing from a transport, region or plan.

| Platform (priority order) | Evidence to verify |
|---|---|
| MuAPI | The hosted `https://api.muapi.ai/mcp` or the official `muapi mcp serve` connection (muapi recommends the local one for Claude Code). They list different tools: `search_models` is on the hosted server only, while `muapi_upload_file` and the social tools are on the local one. Check the media tool schemas, accepted upload methods, `muapi_account_balance` and `muapi_predict_result`. No MCP tool quotes a media job before it is submitted (the hosted server listed 23 tools on 17 December 2026), and `max_cost_usd` caps only data API lookups (`muapi_data_api_call`), which exclude media generation. Quote from muapi's public pricing API instead, which needs no key and runs no model: `GET https://api.muapi.ai/api/v1/models` lists every model with `cost`, `dynamic_pricing`, `estimate_endpoint`, `input_fields` and `is_enabled`, and for a model with `dynamic_pricing: true` `POST https://api.muapi.ai/api/v1/models/<model>/estimate-cost` with a request body returns the USD charge for that body. The MCP media tools take only some inputs (`muapi_video_generate`: prompt, model, aspect ratio and duration) and the server fills in the rest itself: on 17 December 2026 it sent `resolution: 1080p` for `veo3.1-lite-text-to-video` and `veo3.1-lite-image-to-video`, so each 8-second 9:16 shot cost $0.39 (the 1080p quote) instead of the $0.30 quoted for the model's 720p default, yet every delivered file was 720×1280 and identical to the job's base file. Quote with the inputs the server actually sends (`muapi_predict_result` lists them under `inputs`), and compare the `cost` that the submit and `muapi_predict_result` responses report with the quote before submitting more. Results carry an `expires_at` 30 days after creation; download the outputs before then. [MuAPI MCP](https://muapi.ai/docs/mcp), [pricing](https://muapi.ai/docs/pricing) |
| fal | The fal MCP server's OAuth relay at `https://mcp.fal.ai/mcp-relay`. Verify the active billing account, model lookup, the exact input and output schema and current pricing with `search_models`, `get_model_schema` and `get_pricing`. fal bills per output (per image or megapixel, per second of video, per character), or per GPU-second for a model without a fixed price, and the server has no balance tool: pricing alone does not prove remaining credits. Check `run_model` or `submit_job`, then `check_job`, `get_job_result` and `cancel_job` for queued work. Send inputs only by the approved method (`upload_file`, a public URL or small base64 data) and download results before they expire: `expiration_seconds` sets their lifetime, which otherwise follows the account default. [fal MCP](https://fal.ai/docs/documentation/setting-up/mcp), [model API pricing](https://fal.ai/docs/documentation/model-apis/pricing) |
| Runway | **Runway MCP**, the generation server at `https://mcp.runwayml.com/mcp`, against the user's account, plan and available tools: model access depends on the plan, and generation spends the account's Runway credits. Check the explicit model and settings, the credits, the generation receipt and how to fetch a result (Runway's examples poll `get_task`). Runway does not say whether a retried call is charged again, so count a retry as a new charge. Runway Dev MCP (`https://dev.runwayml.com/mcp`) is a separate integration that signs in to a Developer Portal account: keep its tasks, credentials and pricing apart from Runway MCP. [Runway MCP](https://runway.com/mcp), [connecting to Runway MCP](https://help.runwayml.com/hc/en-us/articles/51931843164691-Connecting-to-Runway-MCP), [Runway Dev MCP](https://docs.dev.runwayml.com/guides/mcp/) |
| Atlas Cloud | The official `atlascloud-mcp` npm package, Node.js 18 or later and `ATLASCLOUD_API_KEY` held by the host. The server runs locally and generation runs on Atlas Cloud. Check `atlas_get_balance`, `atlas_list_models`, `atlas_get_model_info`, `atlas_get_model_costs`, the explicit generation tool (`atlas_generate_image`, which also covers 3D, `atlas_generate_video` or `atlas_generate_audio`) and `atlas_get_prediction`. `atlas_quick_generate` picks the model by keyword, so it is unsuitable for a pinned model until it can show the exact model and inputs before submission. Verify the selected model's rates (per generation; video varies with model, duration and resolution; failed tasks are not charged) and the approved upload path (`atlas_upload_media`). [Atlas Cloud MCP](https://www.atlascloud.ai/docs/en/mcp-server), [pricing](https://www.atlascloud.ai/docs/en/models/price) |
| Comfy Cloud | `https://cloud.comfy.org/mcp`: an active subscription (credits alone do not grant access), the workflow, its nodes, model availability and job retrieval (`get_job_status`, `wait_for_job`, `get_output`, `cancel_job`). Count cloud GPU time, billed per active GPU second, and partner API charges: `estimate_credits` prices paid API nodes only and excludes GPU, queue and storage time, so zero can still mean billable GPU time. `get_billing_status` is hidden on most connections, and `get_usage_report` and `get_billing_activity` show spending, not the live balance. A local ComfyUI (`comfy-mcp`) is a different route; check any remote nodes it uses separately. [Comfy MCP and billing](https://docs.comfy.org/agent-tools/mcp) |
| Replicate | The official hosted `https://mcp.replicate.com/sse` route, or the official `replicate-mcp` package for a host that needs a local process; the token stays with the host. Inspect the live prediction tools and the exact owner/model, version or deployment. `owner/model:version` pins a community model's version; an official model exposes no version list and runs its current version under the model name (`create_models_predictions`), so it cannot meet a pinned-version request. The server has no balance, billing or pricing tool: take the price from the model's page and the account's billing settings. Read the model's pricing unit (most bill by run time on the chosen hardware, some per output) and check prediction completion, cancellation and output retention: API predictions lose their inputs, outputs and logs after one hour by default. Use only the prediction tools for generation: leave model, deployment, training and account operations alone, and do not use the experimental code mode (`--tools=code`), which replaces the operation tools with sandboxed code execution. [Replicate MCP](https://replicate.com/docs/reference/mcp), [hosted setup](https://mcp.replicate.com/), [pricing](https://replicate.com/pricing), [data retention](https://replicate.com/docs/topics/predictions/data-retention) |

Keep tokens out of URLs, prompts, logs, project files and `.env`. A local MCP process
that calls a hosted model is `execution: remote` for that operation. Verifying a route
never includes installing, registering, signing in, changing connections, managing
keys, topping up, upgrading a plan or publishing: those are the user's or
administrator's actions.

#### Eligible, blocked or pending

Before recommending a route, and again immediately before a sample, a batch or an
authorized retry, each offer (a server, a tool and a model for one operation) passes
six checks:

1. **Admission**: a fresh inventory, the connected server listing the tool and the
   operation, the user's affirmative authorization, and the four policies, each on its
   own. `policy_admits()` rejects only an explicit `false`, so an unknown authorization
   is pending, not consent.
2. **The request**: a binding platform or account the user named, an exact pinned model
   that the live catalog lists, and every required control.
3. **Entitlement**: account or workspace, role, region, plan status, model tier,
   features, input limits, resolution, clip length, watermark, usage rights and quotas.
4. **Quote**: sample and remaining batch priced separately from current rates, within any
   hard cap. A variable charge gets a conservative bound with its assumptions.
5. **Capacity**: the live usable balance (or remaining allowance, or verified
   pay-as-you-go headroom) minus commitments it does not reflect yet, per billing pool.
   Account aliases share one pool; unrelated accounts never do. On a route not known to
   be free, nothing usable left is a shortfall before any quote.
6. **Budget**: the USD quote against `CostTracker.usable_budget_usd`, which already
   counts spending, reservations and the holdback. Credits convert to USD only at a
   documented account rate.

| Label | Meaning |
|---|---|
| eligible | Every check passed. Only an eligible offer may receive uploads or a generation call. |
| blocked | A confirmed incompatibility or shortfall. |
| pending verification | Evidence is missing, incomplete or stale. The offer stays out of the executable shortlist. |

These are planning labels; the inventory schema does not change. Record the check time,
source, required units, sufficiency and blocker, never private billing details.

#### Specialist candidates

When no multi-model platform qualifies for an operation, rank the eligible connected
specialists by capability, then quality, cost and turnaround, keeping an approved model
or voice consistent across scenes. These are discovery leads; the server table above and
the live inventory decide.

| Production need | Specialists to check | Required evidence |
|---|---|---|
| Moving shots | Kling AI, MiniMax, Pika, Higgsfield | Actual motion, reference and camera controls, first and last frames when required, continuity, aspect ratio, duration, resolution and audio |
| Key art, titles and edits | Black Forest Labs, Ideogram, Bria, Higgsfield | Exact generation or edit mode, typography, masks, transparency, identity and product fidelity |
| Presenter or dubbing | HeyGen, Higgsfield (talking head, lip sync and dubbing) or another verified avatar or lip-sync server | Consent for the look and voice, language, timing, lip sync, allowed footage and engine access |
| 3D assets | Meshy, Higgsfield or another verified 3D server | Mesh format, textures, rigging where required, import compatibility and licensing |
| Narration, dubbing or voice design | ElevenLabs, Fish Audio, Cartesia, Inworld AI, Azure AI Speech, Higgsfield | Exact operation, locale, pronunciation, pacing, voice rights and consent, character or minute limits, output privacy |
| Score, songs or effects | Suno, ElevenLabs, Higgsfield (music) or another verified music or effects server | Correct operation, duration, edit or loop controls, audio quality, remaining allowance and distribution rights |

Check the project music library and licensed search options at proposal time, as the
[music plan](AGENT_GUIDE.md#music-plan-mandatory) requires, before generating music.

<details>
<summary>Proposal order for all 64 combinations of connected platforms</summary>

Each row assumes every listed platform passes all six checks for one operation and the
user named no platform. The first entry wins; the later ones are planning alternatives.
If some platforms fail a check, use the row for the eligible ones. Across the 64
combinations MuAPI wins 32, fal 16, Runway 8, Atlas Cloud 4, Comfy Cloud 2 and
Replicate 1; one has no eligible multi-model platform.

| Connected and eligible platforms | Proposal order |
|---|---|
| None | Evaluate connected specialists |
| MuAPI | MuAPI |
| fal | fal |
| Runway | Runway |
| Atlas Cloud | Atlas Cloud |
| Comfy Cloud | Comfy Cloud |
| Replicate | Replicate |
| MuAPI, fal | MuAPI → fal |
| MuAPI, Runway | MuAPI → Runway |
| MuAPI, Atlas Cloud | MuAPI → Atlas Cloud |
| MuAPI, Comfy Cloud | MuAPI → Comfy Cloud |
| MuAPI, Replicate | MuAPI → Replicate |
| fal, Runway | fal → Runway |
| fal, Atlas Cloud | fal → Atlas Cloud |
| fal, Comfy Cloud | fal → Comfy Cloud |
| fal, Replicate | fal → Replicate |
| Runway, Atlas Cloud | Runway → Atlas Cloud |
| Runway, Comfy Cloud | Runway → Comfy Cloud |
| Runway, Replicate | Runway → Replicate |
| Atlas Cloud, Comfy Cloud | Atlas Cloud → Comfy Cloud |
| Atlas Cloud, Replicate | Atlas Cloud → Replicate |
| Comfy Cloud, Replicate | Comfy Cloud → Replicate |
| MuAPI, fal, Runway | MuAPI → fal → Runway |
| MuAPI, fal, Atlas Cloud | MuAPI → fal → Atlas Cloud |
| MuAPI, fal, Comfy Cloud | MuAPI → fal → Comfy Cloud |
| MuAPI, fal, Replicate | MuAPI → fal → Replicate |
| MuAPI, Runway, Atlas Cloud | MuAPI → Runway → Atlas Cloud |
| MuAPI, Runway, Comfy Cloud | MuAPI → Runway → Comfy Cloud |
| MuAPI, Runway, Replicate | MuAPI → Runway → Replicate |
| MuAPI, Atlas Cloud, Comfy Cloud | MuAPI → Atlas Cloud → Comfy Cloud |
| MuAPI, Atlas Cloud, Replicate | MuAPI → Atlas Cloud → Replicate |
| MuAPI, Comfy Cloud, Replicate | MuAPI → Comfy Cloud → Replicate |
| fal, Runway, Atlas Cloud | fal → Runway → Atlas Cloud |
| fal, Runway, Comfy Cloud | fal → Runway → Comfy Cloud |
| fal, Runway, Replicate | fal → Runway → Replicate |
| fal, Atlas Cloud, Comfy Cloud | fal → Atlas Cloud → Comfy Cloud |
| fal, Atlas Cloud, Replicate | fal → Atlas Cloud → Replicate |
| fal, Comfy Cloud, Replicate | fal → Comfy Cloud → Replicate |
| Runway, Atlas Cloud, Comfy Cloud | Runway → Atlas Cloud → Comfy Cloud |
| Runway, Atlas Cloud, Replicate | Runway → Atlas Cloud → Replicate |
| Runway, Comfy Cloud, Replicate | Runway → Comfy Cloud → Replicate |
| Atlas Cloud, Comfy Cloud, Replicate | Atlas Cloud → Comfy Cloud → Replicate |
| MuAPI, fal, Runway, Atlas Cloud | MuAPI → fal → Runway → Atlas Cloud |
| MuAPI, fal, Runway, Comfy Cloud | MuAPI → fal → Runway → Comfy Cloud |
| MuAPI, fal, Runway, Replicate | MuAPI → fal → Runway → Replicate |
| MuAPI, fal, Atlas Cloud, Comfy Cloud | MuAPI → fal → Atlas Cloud → Comfy Cloud |
| MuAPI, fal, Atlas Cloud, Replicate | MuAPI → fal → Atlas Cloud → Replicate |
| MuAPI, fal, Comfy Cloud, Replicate | MuAPI → fal → Comfy Cloud → Replicate |
| MuAPI, Runway, Atlas Cloud, Comfy Cloud | MuAPI → Runway → Atlas Cloud → Comfy Cloud |
| MuAPI, Runway, Atlas Cloud, Replicate | MuAPI → Runway → Atlas Cloud → Replicate |
| MuAPI, Runway, Comfy Cloud, Replicate | MuAPI → Runway → Comfy Cloud → Replicate |
| MuAPI, Atlas Cloud, Comfy Cloud, Replicate | MuAPI → Atlas Cloud → Comfy Cloud → Replicate |
| fal, Runway, Atlas Cloud, Comfy Cloud | fal → Runway → Atlas Cloud → Comfy Cloud |
| fal, Runway, Atlas Cloud, Replicate | fal → Runway → Atlas Cloud → Replicate |
| fal, Runway, Comfy Cloud, Replicate | fal → Runway → Comfy Cloud → Replicate |
| fal, Atlas Cloud, Comfy Cloud, Replicate | fal → Atlas Cloud → Comfy Cloud → Replicate |
| Runway, Atlas Cloud, Comfy Cloud, Replicate | Runway → Atlas Cloud → Comfy Cloud → Replicate |
| MuAPI, fal, Runway, Atlas Cloud, Comfy Cloud | MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud |
| MuAPI, fal, Runway, Atlas Cloud, Replicate | MuAPI → fal → Runway → Atlas Cloud → Replicate |
| MuAPI, fal, Runway, Comfy Cloud, Replicate | MuAPI → fal → Runway → Comfy Cloud → Replicate |
| MuAPI, fal, Atlas Cloud, Comfy Cloud, Replicate | MuAPI → fal → Atlas Cloud → Comfy Cloud → Replicate |
| MuAPI, Runway, Atlas Cloud, Comfy Cloud, Replicate | MuAPI → Runway → Atlas Cloud → Comfy Cloud → Replicate |
| fal, Runway, Atlas Cloud, Comfy Cloud, Replicate | fal → Runway → Atlas Cloud → Comfy Cloud → Replicate |
| MuAPI, fal, Runway, Atlas Cloud, Comfy Cloud, Replicate | MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud → Replicate |

</details>

#### Scenarios

All amounts are synthetic test data; `tests/native/test_hosted_routing.py` and
`tests/native/test_hosted_video_choice.py` check each decision.

| Scenario | Decision |
|---|---|
| MuAPI, fal and a specialist expose the same qualifying model | MuAPI. If its plan excludes the required mode, fal before the specialist. |
| MuAPI has 100 credits, 25 of them reserved locally but still in that balance; four clips cost 20 credits each | Only 75 are usable for an 80-credit batch: recommend an eligible fal. An affordable sample does not establish batch capacity. |
| MuAPI's balance is zero and nothing is quoted yet | Blocked on capacity: any paid job exceeds an empty balance. Recommend the next eligible platform, or ask the user whether to top up; never top up for them. |
| Two MuAPI connections share 100 credits; video needs 70 and music 40 | 110 exceeds the pool: move the unapproved operation to the next eligible platform and recheck the total. |
| MuAPI quotes $0.48 and fal $0.38 with equivalent settings | MuAPI when both fit. fal with $0.40 of usable budget, or when the user asked for the lowest cost across providers. For a hosted video model, the three verified choices compare them instead. |
| A hosted video brief; seven eligible models tested on the same 100 shots, 80 passes required | Three numbered choices from `hosted_video_choice`: 1 the cheapest that passes, 3 the best measured, 2 the largest quality gain for its extra cost. A model that falls short or is beaten on both price and quality is not shown. The user picks by number or name. |
| A hosted video brief with no comparable evaluation | Up to three eligible models by price, unnumbered and labelled quality unverified. Offer to use an existing evaluation, or let the user choose by price and capabilities. |
| The user pinned a hosted video model | Quote that model on its own, with or without a benchmark, and wait for an explicit pick. |
| The price of the chosen video model changes before the batch | Stop: show the difference and get fresh approval (`selection_blockers`). Never switch to another listed model without asking. |
| Runway MCP lacks credits; Atlas Cloud has verified pay-as-you-go headroom | Atlas Cloud, if no higher route is eligible. A Runway Dev MCP connection does not establish Runway MCP credits. |
| Comfy Cloud reports zero API-node credits but GPU cost is unknown | Pending. Recommend Replicate if it is eligible and no higher route is. |
| All six are connected but only Replicate exposes the pinned version, a community model's `owner/model:version` | Replicate. Never substitute a similarly named revision. |
| No platform meets the required avatar controls; a connected HeyGen has the look, consent and allowance | HeyGen for the avatar; rank the other assets separately. |
| No platform offers the approved voice; one speech specialist has unknown quota, another verified minutes | The second, if it supports the approved voice and every other requirement. The first stays pending. |
| No eligible hosted music route remains | Offer the licensed library, approved local generation or a user-provided track. Ask before changing or dropping the music. |
| A policy excludes every connected hosted route | Offer only compatible alternatives. A local launcher never bypasses a remote-execution or transfer constraint. |
| The approved account loses access, is rate-limited or runs out of credits | Stop, check for work it already accepted, update the quote and ask before any change. |
| A submission times out with an ambiguous receipt | Keep the reservation and reconcile through the same provider and account before any new submission. |

### Using muapi.ai

[muapi.ai](https://muapi.ai/docs/mcp) offers one MCP server for many hosted
image, video and audio models. This section shows how it fits the inventory,
cost and approval flow; muapi's own page is the reference for setup and models.

**Connect it in the host.** Connecting a server is your action, not the
agent's. Put your muapi API key (from the [muapi dashboard](https://muapi.ai/dashboard))
in the host's server configuration, never in this repository. In Claude Code,
for example, either the remote server:

```bash
claude mcp add --transport http muapi https://api.muapi.ai/mcp --header "Authorization: Bearer $MUAPI_API_KEY"
```

or the local server from the `muapi-cli` package, which muapi's MCP page
recommends for Claude Code:

```bash
claude mcp add muapi -e MUAPI_API_KEY="$MUAPI_API_KEY" -- muapi mcp serve
```

Don't use the endpoint variant that puts the key in the URL: muapi notes that
the key then ends up in logs.

**Record it in the inventory.** The host lists every tool it observes; the
list is shortened here. muapi is a paid remote service that receives your
prompts and any uploaded inputs:

```json
{
  "name": "muapi",
  "status": "connected",
  "tools": ["muapi_image_generate", "muapi_image_edit", "muapi_video_generate", "muapi_video_from_image", "muapi_edit_lipsync", "muapi_audio_create", "muapi_audio_from_text", "muapi_enhance_upscale", "muapi_enhance_bg_remove", "muapi_upload_image", "muapi_predict_result", "muapi_account_balance"],
  "capabilities": ["image_generation", "image_edit", "video_generation", "image_to_video", "lip_sync", "music_generation", "sound_effects", "upscale", "background_removal"],
  "execution": "remote",
  "cost": "paid",
  "data_transfer": "uploads_inputs",
  "authorized": true
}
```

Set `authorized` to `true` only after you approve its use. Under the
`no_paid`, `local_only`, `no_external_asset_transfer` or `fully_offline` policy
muapi is not admitted.

| Tool | Inventory category or role |
|------|----------------------------|
| `muapi_image_generate` | `image_generation` (FLUX, HiDream, Midjourney, Seedream, Qwen and others) |
| `muapi_image_edit` | `image_edit` (FLUX Kontext, SeedEdit, Qwen and others) |
| `muapi_video_generate` | `video_generation` (Veo, Kling, Wan, Seedance, HunyuanVideo, Runway, PixVerse, Vidu, MiniMax) |
| `muapi_video_from_image` | `image_to_video` (Veo, Kling, Wan, Seedance, Midjourney, MiniMax) |
| `muapi_edit_lipsync` | `lip_sync` (sync, LatentSync, Creatify, VEED, LTX and others) |
| `muapi_audio_create` | `music_generation` (Suno) |
| `muapi_audio_from_text` | `sound_effects` (MMAudio) |
| `muapi_enhance_upscale` | `upscale` |
| `muapi_enhance_bg_remove` | `background_removal` |
| `muapi_upload_image`, `muapi_upload_file` | Uploads an input file to muapi (`muapi_upload_file` is on the local server only); needs the external asset transfer approval |
| `muapi_predict_result` | Job status and output URLs |
| `muapi_account_balance` | Credit balance, to check before a paid run; a balance of zero blocks every paid job |
| `search_models` | Catalog lookup by keyword or category (hosted server only): confirm a named model is listed before proposing it |

Neither muapi MCP server has a text-to-speech, voice cloning, avatar or 3D
tool. muapi's catalog does list speech and voice clone models (ElevenLabs,
Gemini TTS, Seed TTS, Fish Audio, MiniMax Speech) and image-to-3D models,
but only its REST API reaches them, and this project calls no vendor API
directly. For narration use another server or a local tool, or a video
model that generates speech with the picture (Veo 3.1, for example): each
shot is a separate take, so the voice can vary between shots; check it in
a sample before the batch. Separate text-to-video shots do not keep a
person's look either: for a person who returns, edit a still from a frame of
an approved shot (`muapi_image_edit`, after `muapi_upload_image`) and animate
it with `muapi_video_from_image`.

**Run a job.** muapi's generation tools are asynchronous: they return a
`request_id` and the status `processing`, and the output comes later. The
hosted and local servers list different tools (`search_models` is hosted
only; `muapi_upload_file` and the social tools are local only), so record what
the connected one lists. Quote the selected media operation with the public
`estimate-cost` endpoint (see the MuAPI row under
[Choosing a hosted route](#choosing-a-hosted-route)): `max_cost_usd` caps only
data API lookups, which exclude media generation.

1. Estimate and reserve the cost with `CostTracker.estimate` and `reserve`,
   and get the paid MCP approval (and the external asset transfer approval if
   you upload inputs).
2. Call the generation tool, then record its `request_id` straight away with
   `CostTracker.record_job(entry_id, request_id)`.
3. Poll `muapi_predict_result` with the request id until the status is
   `completed`. The output URLs are in `outputs`. Treat any other final status
   as a failure.
4. Download each output into the project before its `expires_at` (30 days
   after creation on 17 December 2026). Then call `CostTracker.reconcile`
   with the actual charge (the `cost.amount_usd` that the submit and
   `muapi_predict_result` responses report), and add the asset to the
   asset manifest with `source_tool` (the tool the host called, such as
   `mcp__muapi__muapi_video_generate`), `provider` (`muapi`), `model`,
   `provider_job_id` and `original_url`.

If a run is interrupted, `CostTracker.pending_jobs()` lists the jobs that were
submitted but not reconciled. Poll those with `muapi_predict_result` before
submitting again, so a job is never paid for twice. A submitted job cannot be
refunded in the tracker; reconcile it with the actual charge (zero if muapi did
not charge).

**Tools the agent never calls.** Pipelines use only the generation, upload,
job status, catalog and balance tools. `muapi_account_topup` opens a payment,
`muapi_keys_*` create and delete API keys, and `muapi_social_*` publish to
your connected social accounts: those are your actions. The data API tools
(`muapi_data_api_*`) are not media generation and are not used.
`muapi_enhance_face_swap` puts a real person's face on other images or
footage: use it only with that person's documented consent, as for voice
cloning.

### Hosted model examples

These operations are documented by the providers. Availability in a project
depends on the connected MCP server, its live tool schema and account access.
Use the model identifier exposed by the tool when requesting a specific model.
They are regression examples next to full catalog discovery: the
[route priority](#choosing-a-hosted-route) and account checks apply even when
an example names a particular route.

| Model | Inventory category | Documented operations and what to check | Status |
|-------|--------------------|------------------------------------------|----------------------------|
| Ideogram 4.6 | `image_generation`, `image_edit` | Ideogram's MCP server offers generation and editing, including precise edits; its API has Generate and Precise Edit endpoints, and fal publishes separate generation and edit routes (`edit_precision: high` uses Precise Edit). MuAPI lists `ideogram-v4` for generation and `ideogram-character` and `ideogram-v3-reframe` for editing, nothing named 4.6, and its image tools take no mask or `background`. Higgsfield, a specialist and so checked after the multi-model platforms, lists `ideogram_4_6` (generation and edits with up to five source images, a mask, `background`, `quality` `low` to `high`, 2K or 4K, `magic_prompt` and `seed`) and `ideogram_4_6_precise_edit` (a mask and a `context_window`). Replicate lists the official `ideogram-ai/ideogram-4-6` for generation and editing, with `prompt`, up to five source `images`, `mask`, `quality`, `size`, `seed` and `num_images`, and the official `ideogram-ai/ideogram-4-6-precise-edit` for precise edits, with `image`, `mask`, `prompt`, `reference_images`, `quality`, `seed`, `num_images` and `context_window` (up to 4K, or 8K with a context window); neither has a pinnable version. Confirm the exact model identifier for each operation on each available MCP route. Check `background` (Ideogram's Generate: `transparent`, `opaque` or `auto`; fal: `transparent` or `opaque`, on generation and regular edits only; Higgsfield: `auto`, `opaque` or `transparent`; Replicate: not offered, so a transparent result needs another route), `quality` (`very_low` to `high`), size (up to 4K; fixed when a mask is used) and masks (black is edited, white kept). Safety controls differ: fal exposes `enable_safety_checker` (on by default), while Ideogram's API has `enable_copyright_detection` and reports `is_image_safe`; the Replicate and Higgsfield listings expose neither. Keep upstream safety controls on and record missing controls as gaps. Ideogram states no attribution requirement but asks that AI-edited content be identified where the publishing context requires it. Check whether results name the model that actually ran. [Ideogram model](https://ideogram.ai/models/4.6/), [generation reference](https://developer.ideogram.ai/v2/api-reference/images/generate/ideogram-4-6.md), [Ideogram MCP](https://ideogram.ai/features/mcp/), [fal generation](https://fal.ai/models/ideogram/v4.6), [fal edit](https://fal.ai/models/ideogram/v4.6/edit), [Replicate model](https://replicate.com/ideogram-ai/ideogram-4-6) | Documentation checked 17 December 2026. Replicate's listings and input schemas, MuAPI's catalog and tool schemas and Higgsfield's catalog (through its read-only connector) read through a connected host on 17 December 2026, not run; the other routes not yet discovered |
| HeyGen Avatar 6 and Avatar 6 Turbo | `avatar` | HeyGen documents `heygen-avatar-6` and `heygen-avatar-6-turbo` at `1080p` (default) or `2k`. The engine is an `engine` object; `reference_look_id` sits inside it for Avatar V and Avatar 6 and must be a digital-twin look in the same avatar group, accessible to the workspace, with completed consent and eligible for Avatar 6 (Avatar 6 does not accept it on image requests). Send the engine explicitly: when it is omitted, the default moves from Avatar IV to Avatar 6 on 1 January 2027. The `fast` service tier renders up to 2.5 times faster at twice the rate, for both Avatar 6 engines. HeyGen's estimate API cannot price `POST /v3/videos` yet, so an avatar video quote stays pending until account evidence covers it. In MCP, `create_video_from_avatar` takes an optional `engine`; check that the host tool maps it and any reference look as the API expects, and confirm job status or resume support. Replicate's only HeyGen avatar models are `heygen/avatar-iv` and `heygen/avatar-v`, whose inputs have no engine or reference look, so it cannot serve a request for Avatar 6; its other HeyGen listings are lip-sync, translation and video-agent models (`heygen/lipsync-precision`, `heygen/lipsync-speed`, `heygen/video-translate`, `heygen/video-agent`). MuAPI has no avatar tool; its lip-sync tool offers only `heygen-video-translate`. Higgsfield lists no HeyGen model. [Avatar 6](https://developers.heygen.com/docs/models/avatar-6.md), [create video](https://developers.heygen.com/reference/create-video.md), [service tier](https://developers.heygen.com/docs/service-tier.md), [pricing estimates](https://developers.heygen.com/docs/pricing-estimate.md), [changelog](https://developers.heygen.com/changelog.md), [HeyGen MCP](https://developers.heygen.com/docs/mcp/overview) | Documentation checked 17 December 2026. Replicate's, MuAPI's and Higgsfield's listings read through a connected host on 17 December 2026; the HeyGen MCP route not yet discovered |
| Sand AI MAGI-2 | `video_generation`, `image_to_video` | MuAPI, first in the [route priority](#choosing-a-hosted-route), lists `magi-2-text-to-video`, `magi-2-image-to-video` and `magi-2-reference-to-video`, but its tools take only a prompt, the model, aspect ratio, duration and image URLs (one reference image): a request that needs `generate_audio`, the safety checker, prompt expansion or several reference files is blocked there and goes to fal. Higgsfield's `magi_2` takes `generate_audio`, `enhance_prompt` and `seed`, a first frame (with an optional last frame) or up to 10 images, 5 videos and 5 audio clips as references, at 1080p for 4 to 30 seconds, and lists no safety checker; as a specialist it comes after the multi-model platforms. Replicate lists no MAGI-2 model. fal lists three routes for the hosted MAGI-2: text-to-video (1080p, 4 to 30 seconds, six aspect ratios), image-to-video (a starting frame and an optional ending frame) and reference-to-video (up to 10 images, 5 videos and 5 audio clips). Verify the MCP route for each, its input limits, `generate_audio` (native synchronized audio), `enable_safety_checker` and `enable_prompt_expansion`. fal bills per requested second of video ($0.10 per second at 1080p on 17 December 2026); reference media is not billed. Keep the hosted flagship apart from the smaller MAGI-2 Preview research release. [Sand AI model](https://sand.ai/blog/magi-2/), [fal text-to-video](https://fal.ai/models/sand-ai/magi-2/text-to-video), [fal image-to-video](https://fal.ai/models/sand-ai/magi-2/image-to-video), [fal reference-to-video](https://fal.ai/models/sand-ai/magi-2/reference-to-video) | Documentation checked 17 December 2026. MuAPI's catalog and tool schemas, Higgsfield's catalog (through its read-only connector) and Replicate's search read through a connected host on 17 December 2026, not run; fal not yet discovered |

Where the upstream API and the MCP contract differ, the MCP tool's input schema
decides. If a needed field, operation or account check is missing, name who owns
it and record the limitation. An upstream mapping that the MCP contract neither
exposes nor documents stays unverified.

Before an authorized call, check current pricing and what the tool sends
off-machine. Ideogram's MCP calls consume workspace credits, HeyGen's fast tier
doubles the rate, and fal bills MAGI-2 by requested duration. Use the actual
operation and account for the estimate. Record unknown costs as unquoted and
follow the pipeline's budget, paid MCP and external asset transfer approvals.
[Ideogram MCP billing](https://ideogram.ai/features/mcp/),
[HeyGen service tiers](https://developers.heygen.com/docs/service-tier),
[fal MAGI-2 billing](https://fal.ai/models/sand-ai/magi-2/text-to-video)

<details>
<summary>AI prompt for verifying a hosted model</summary>

> Read `docs/AGENT_GUIDE.md`, `docs/PROJECT_CONTEXT.md`, the selected pipeline manifest
> and director skills, and `skills/meta/hosted-route-selection.md`. Audit the
> requested models and operations using the provider's current documentation and
> the live schema of the host-connected MCP tool, applying the hosted route
> priority and account checks. Report which operations are documented upstream,
> discovered in the host, eligible and tested end to end. Include model identifiers, account eligibility,
> price or quote status, data transfer and any missing controls. Use the
> existing inventory and approval flow. Preserve current defaults and route
> hosted generation through the AI host. Make a targeted documentation update
> or fix a demonstrated repository-owned gap and test it offline. Reserve paid
> calls and asset uploads for a separately authorized live sample. For an
> interrupted submission, reconcile the existing attempt from job or output
> evidence before submitting again. Report the checks run and any host setup
> still needed.

</details>

---

## Local Inference

These tools run on your machine. They need no API key and cost nothing per
call. Some need a GPU, and model weights that are not cached yet must be
downloaded once (the tool tells you which and where).

### Piper TTS

**Tool:** `piper_tts` | **Runtime:** CPU | **Env var:** none

```bash
python -m pip install -e ".[tts]"
python -m piper.download_voices --download-dir ~/.piper/models en_US-lessac-medium
```

Run the install in the project's environment. Check the Python and platform
wheel limitations for `[tts]` before installing. `tts_selector` routes to
installed Piper when `piper` is on `PATH`. If Piper is unavailable, the selector
returns a `host_mcp` route for `tts`. [Optional extras](../README.md#optional-extras)

### Local video generation (GPU required)

**Tools:** `wan_video`, `hunyuan_video`, `ltx_video_local`, `cogvideo_video`
**Env vars:** `STORYTOLD_LOCAL_ENABLED=true`, `STORYTOLD_LOCAL_MODEL=<variant>`

```bash
make install-gpu
# or, in the project's environment: pip install -e ".[gpu]"
```

See [optional extras](../README.md#optional-extras) for Windows, alternate CUDA
versions and CPU-only wheels, or [Apple Silicon setup](APPLE_SILICON_MPS.md)
for MPS.

`STORYTOLD_LOCAL_MODEL` names your preferred local model **variant**.
`video_selector` prefers the local tool that declares that variant (within the
usual score gap) and passes it to that tool as `model_variant`. A variant is
never sent to a tool that does not declare it, an explicit `model_variant` from
the caller always wins, and no variant ever routes to a remote service. When
the tool that owns the variant is not ready, the selector picks another ready
local tool (with its own default variant) or returns a `host_mcp` route.

VRAM figures are the variants' resource profiles in `src/storytold_video/tools/video/_shared.py`.

| `STORYTOLD_LOCAL_MODEL` | Tool | VRAM | Notes |
|-------------------------|------|------|-------|
| `wan2.2-ti2v-5b` | `wan_video` | 12GB | Default. 720p @ 24fps, one checkpoint for T2V/I2V/V2V |
| `wan2.2-t2v-a14b` | `wan_video` | 40GB | Wan 2.2 A14B text-to-video |
| `wan2.2-i2v-a14b` | `wan_video` | 40GB | Wan 2.2 A14B image-to-video |
| `wan2.1-1.3b` | `wan_video` | 8GB | Entry-level, text-to-video only |
| `wan2.1-14b` | `wan_video` | 24GB | Best Wan 2.1 quality |
| `hunyuan-1.5` | `hunyuan_video` | 14GB | Mid-range GPUs |
| `ltx2-local` | `ltx_video_local` | 12GB | Fastest, quick drafts |
| `cogvideo-5b` | `cogvideo_video` | 12GB | Balanced; image-to-video needs this variant |
| `cogvideo-2b` | `cogvideo_video` | 6GB | Lightest, text-to-video only |

Image-to-video is not universal: Wan 2.1 has no 1.3B I2V weights and
CogVideo 2B is text-only. Each variant's real operation list is `operations`
in `src/storytold_video/tools/video/_shared.py`, and the tools refuse an operation the selected
checkpoint cannot do.

#### WAN: the operation matrix

| `operation` | What it does | Extra inputs |
|-------------|--------------|--------------|
| `text_to_video` | Prompt to clip | none |
| `image_to_video` | Animate a still | `reference_image_path` / `reference_image_url` |
| `video_to_video` | Restyle an existing clip | `source_video_path`, `strength` |
| `first_last_frame` | Interpolate between two stills | `reference_image_*` + `last_image_*` |
| `text_to_image` | Single frame, saved as PNG | none |

Geometry is snapped to what the VAE can encode: frame counts land on `4k + 1`,
and width/height on a multiple of 32 for the TI2V line (720p is **1280x704**)
or 16 elsewhere.

Wan is trained for roughly five-second passes. Ask for more with
`duration_seconds` and the tool chains segments, each seeded with the previous
segment's last frame:

```python
wan_video.execute({
    "prompt": "A red convertible on a coastal road at golden hour",
    "duration_seconds": 30,          # -> 720 frames @ 24fps -> 6 chained segments
    "width": 704, "height": 480,
    "num_inference_steps": 20,
    "offload_mode": "sequential",
    "segment_prompts": [...],        # optional shot list, one entry per segment
})
```

`correct_drift` (on by default) re-grades each segment to the opening
segment's colour statistics. `precision` (`auto`/`bf16`/`int8`/`int4`) and
`offload_mode` (`auto`/`model`/`sequential`) default to `auto` and are picked
from visible VRAM; on a 12GB card `auto` selects sequential offload.

> **NVIDIA driver note.** If the loaded kernel module and the installed
> userspace libraries are different versions, `nvmlInit` fails and real OOMs
> surface as an internal assert. Compare `cat /proc/driver/nvidia/version` with
> `nvidia-smi`; if they disagree, reboot. `wan_video` detects this and says so.

### ComfyUI (image, video, music)

**Tools:** `comfyui_image`, `comfyui_video`, `comfyui_music`
**Env vars (optional):** `COMFYUI_SERVER_URL` (default `http://localhost:8188`),
`COMFYUI_VIDEO_SERVER_URL` (video-specific override)

Bundled and caller-supplied workflows run on the ComfyUI machine; every
`comfyui_video` model family is local:

| `model_family` | Workflow |
|----------------|----------|
| `wan2.2` (default) | Bundled WAN 2.2 workflow (WAN 2.2 models and LightX2V LoRAs) |
| `minimax_h3_local` | The official open-weight MiniMax H3 workflow, passed in API format with `workflow_json` or `workflow_path`, plus its `output_node` |
| `ltx_2.5_local` | An installed LTX-2.5 model stack and an exported API workflow via `workflow_json` or `workflow_path`, plus `output_node` |

An unknown family is refused, never substituted. The tool exposes the official
download URLs and destination folders in its metadata rather than downloading
large weights silently; uncached weights need a `model_download` approval.
Hosted video models are reached through a host-connected MCP server, not
through ComfyUI.

### Local Diffusion

**Tool:** `local_diffusion` | **Runtime:** local GPU (Apple Silicon MPS and CPU also work, slowly)

```bash
make install-gpu   # or: pip install -e ".[gpu]"
```

Stable Diffusion text-to-image with negative prompts, seeds and custom sizes.
The `model` input accepts any diffusers model id; the default is a small,
reachable SD 2.1 base checkpoint (about 4GB on first download).

### Qwen Image 2.1 (local weights)

**Tool:** `qwen_image_21` | **Env var:** `QWEN_IMAGE_21_PATH`

Point `QWEN_IMAGE_21_PATH` at an already-downloaded Diffusers model directory.
Without it the tool reports itself unavailable; it never downloads weights on
its own.

### Other local tools

| Tool | Install | What it does |
|------|---------|--------------|
| `transcriber` | `pip install faster-whisper`; install `whisperx` and configure `HF_TOKEN` for optional diarization | Speech-to-text with word-level timestamps |
| `video_understand` | `make install-gpu` | CLIP, BLIP-2 or LLaVA visual analysis |
| `lip_sync` | Clone [Wav2Lip](https://github.com/Rudrabha/Wav2Lip), set `WAV2LIP_PATH` | Audio-driven lip synchronization |
| `talking_head` | Clone [SadTalker](https://github.com/OpenTalker/SadTalker), set `SADTALKER_PATH` | Avatar animation from photo + audio |
| `upscale` | `make install-gpu`, then `pip install realesrgan` | Real-ESRGAN image/video upscaling |
| `face_restore` | `make install-gpu`, then `pip install gfpgan` | CodeFormer/GFPGAN face restoration |
| `bg_remove` | `pip install rembg` (or `rembg[gpu]`) | Remove image/video backgrounds |

---

## Source Acquisition

These tools find or fetch existing media. Search requests go to the named
service; nothing is generated.

| Tool | Env var | Notes |
|------|---------|-------|
| `pexels_image`, `pexels_video` | `PEXELS_API_KEY` | Free key. No attribution required, commercial use allowed. About 200 requests/hour, 20,000/month. |
| `pixabay_image`, `pixabay_video` | `PIXABAY_API_KEY` | Free key. Standard API images are limited to 1280px. |
| `pixabay_music` | `PIXABAY_API_KEY` | Royalty-free music search |
| `freesound_music` | `FREESOUND_API_KEY` | Free key. Check each clip's Creative Commons license. |
| `music_library` | `MUSIC_LIBRARY_DIR` (optional) | Your own local tracks |
| Unsplash source (used by `corpus_builder`, `direct_clip_search`) | `UNSPLASH_ACCESS_KEY` | Free developer key |
| Coverr, Videvo, Pond5 Public Domain, NARA sources (same users) | `COVERR_API_KEY` (optional), `VIDEVO_API_KEY`, `POND5_API_KEY`, `NARA_API_KEY` | Stock and archival video; NARA keys are requested by email |
| Openverse source (same users) | `OPENVERSE_CLIENT_ID`, `OPENVERSE_CLIENT_SECRET` (optional), `OPENVERSE_LICENSE_TYPE` | Openly licensed images; anonymous use is rate-limited |
| Internet Archive, Wikimedia Commons, Library of Congress, NASA, ESA, JAXA, NOAA, Mixkit, Dareful sources (same users) | none | Open-licensed and public-domain media |
| `video_downloader` | none (`yt-dlp`) | Download footage you have the rights to use |
| `transcript_fetcher` | none | Fetch existing video transcripts |
| `clip_search`, `corpus_builder`, `direct_clip_search` | stock keys above | Build and search a clip corpus from stock sources |

Get the free keys at [pexels.com/api](https://www.pexels.com/api/) (new keys
paused as of December 2026), [pixabay.com/api/docs](https://pixabay.com/api/docs/),
[freesound.org/apiv2/apply](https://freesound.org/apiv2/apply/) and
[unsplash.com/developers](https://unsplash.com/developers). The sign-up page for
every other source is next to its variable in [`.env.example`](../.env.example).

---

## Direct-Remote Speech-to-Text Tools

Three speech-to-text analysis tools call a vendor API directly. They are
optional, need their own key, and upload the audio you give them. The local
`transcriber` is the default and the only choice under `fully_offline`,
`local_only` or `no_external_asset_transfer`.

| Tool | Env vars | Notes |
|------|----------|-------|
| `azure_stt` | `AZURE_SPEECH_KEY` + `AZURE_SPEECH_REGION` (or `AZURE_SPEECH_ENDPOINT`) | Azure AI Speech Fast Transcription: local file upload, word timestamps, diarization, language identification. Billed per audio hour. |
| `dashscope_asr` | `DASHSCOPE_API_KEY` | Qwen ASR (`qwen3-asr-flash-filetrans`) with word timestamps. Audio must be at a public URL; local files are not supported. |
| `mistral_stt` | `MISTRAL_API_KEY` | Mistral speech-to-text. Price needs a quote, so dry runs report the cost as unknown, never as free. |

---

## FAQ

**Do I need any API key to start?** No. Without keys you can use local tools,
your own media, and whatever MCP servers your host has connected.

**Where do I put a key for a hosted generation service?** Nowhere in this
repository. Connect an MCP server that offers the service to your AI host; the
host keeps the credentials.

**Why did the selector return `route: host_mcp` instead of a video?** No local
tool could do the job on this machine. Pick a connected server for the named
capability from the capability inventory, or install or enable a local tool
(for example set `STORYTOLD_LOCAL_ENABLED=true`).

**A server reports `cost: unknown`. Is it free?** No. Under `no_paid` it is
excluded, and otherwise it needs the same spending approval as a paid server.
