# Storytold Video Studio

[![License: MIT](https://img.shields.io/github/license/devsolux/storytold-video-studio)](LICENSE)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Fdevsolux%2Fstorytold-video-studio%2Fmain%2Fpyproject.toml)](pyproject.toml)
[![MCP-first](https://img.shields.io/badge/MCP-first-6E56CF)](https://modelcontextprotocol.io)
[![Ruff](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fastral-sh%2Fruff%2Fmain%2Fassets%2Fbadge%2Fv2.json)](https://github.com/astral-sh/ruff)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](.pre-commit-config.yaml)
[![Changelog](https://img.shields.io/badge/changelog-Keep%20a%20Changelog-E05735)](CHANGELOG.md)
[![Last commit](https://img.shields.io/github/last-commit/devsolux/storytold-video-studio)](https://github.com/devsolux/storytold-video-studio/commits/main)

An MCP-first, instruction-driven video production system. Your AI host (Claude Code,
Codex, …) is the director. Native ArtCraft apps do the craft work over the host's **direct** MCP
connections, and **FilmCraft owns the editable timeline and the final export**.

## How it works: Discover → Enhance → Execute

```
Discover   passive: which native apps are installed, direct, reviewed and connected;
           which other MCP servers the host connected (and under which constraints they may be used);
           which local tools exist. Nothing is launched, installed, registered or downloaded.
Enhance    pipeline manifest + director skills -> research, proposal, script, scene plan, edit,
           with the approvals the plan needs (budget, paid MCP use, uploads, model downloads).
Execute    the host drives native apps and admitted MCP servers; Python plans deterministically
           (exact frame timing, ordered native calls) and verifies the outputs from evidence.
```

- **FilmCraft**: editable sequence, cuts, speed, transitions, titles, captions, audio placement and
  gain, ducking, export. Exports are verified. An export that rendered *MEDIA NOT FOUND* placeholders
  is a failure even when the job "succeeded", and the saved project is reopened and checked.
- **SoundCraft, EffectCraft, PhotoCraft, LightCraft, VectorCraft, AniCraft** (and the other apps in the
  reviewed catalog) produce files that FilmCraft assembles. Apps exchange files, never internal ids.
- **Other MCP servers** your host has connected (image, video, voice, music and sound generation,
  stock, research) are used when the user's constraints admit them: *no paid services* (unknown cost
  is not free), *local only*, *no external asset transfer*, *fully offline*.
- **Local tools**: local inference (diffusers, ComfyUI, Piper, whisper, Real-ESRGAN, …), source
  acquisition (stock search, yt-dlp, transcripts, music library, screen capture) and analysis. Model
  weights are downloaded only during an Execute step the user approved (`model_download` approval).

There are no provider menus and no API keys to set up for generation: remote generation goes through
MCP servers you connect to your host. What each production capability uses, and how far it has been
verified, is in [`docs/CAPABILITY_MATRIX.md`](docs/CAPABILITY_MATRIX.md).

## Architecture

```mermaid
flowchart TB
    SV(["storytold-video"])

    subgraph PHASES["Production lifecycle"]
        direction LR
        DISCOVER["Discover"] --> ENHANCE["Enhance"] --> EXECUTE["Execute"]
    end

    PTM["Production & Task Management<br/>Skills · Pipelines · Tasks · Assets · Backlot · Approvals"]

    subgraph LOGIC["Native app logic · adopted from devsolux/storytold"]
        direction LR
        L1["Application discovery<br/>Version verification"]
        L2["Direct MCP registration<br/>Headless execution"]
        L3["Workspace staging<br/>Artifact verification"]
    end

    subgraph NATIVE["Direct native ArtCraft MCP"]
        PHOTO["PhotoCraft"]
        SOUND["SoundCraft"]
        EFFECT["EffectCraft"]
        VECTOR["VectorCraft"]
        LIGHT["LightCraft"]
        OTHER["Other reviewed apps"]
        FILM["FilmCraft<br/>Authoritative timeline & final export"]
    end

    subgraph GEN["Generative MCP"]
        MCPF["MCP-first<br/>host-connected servers"]
        LOCAL["Local AI fallback<br/>local models"]
    end

    OUT[["Verified professional deliverables<br/>Native editable projects & final exports"]]

    SV --> DISCOVER
    PTM -.- PHASES
    EXECUTE --> NATIVE
    EXECUTE --> GEN
    LOGIC -.-> NATIVE
    MCPF -->|fallback| LOCAL
    PHOTO & SOUND & EFFECT & VECTOR & LIGHT & OTHER --> FILM
    MCPF & LOCAL --> FILM
    FILM --> OUT
```

| Layer | Responsibility |
|---|---|
| **Production lifecycle** | Every request moves through **Discover → Enhance → Execute**. Discovery is passive, enhancement turns the brief into an approved plan, and execution produces and verifies the media. |
| **Production & task management** | Skills, pipeline manifests, tasks, attempts, asset revisions and approvals are persisted per project and surfaced live on the **Backlot** board. |
| **Native app logic** (from [Storytold](https://github.com/devsolux/storytold)) | Discovers installed apps and verifies their binaries by SHA-256; confirms each MCP registration is direct and reports the exact fix when it is not (it never registers anything on its own); applies headless and root launch rules; stages files into each app's workspace and verifies every artifact it returns. |
| **Direct native ArtCraft MCP** | PhotoCraft, SoundCraft, EffectCraft, VectorCraft, LightCraft and the other reviewed apps produce files over the host's direct MCP connections. Apps exchange files, never internal ids. |
| **Generative MCP** | MCP-first: host-connected generative servers are used when the user's constraints admit them. Local models (diffusers, ComfyUI, Piper, …) are the fallback when constraints such as *local only*, *fully offline* or *no paid services* rule a server out, or none is connected. |
| **FilmCraft** | The single authoritative timeline: assembly, edit, titles, captions, audio and the final export. |
| **Deliverables** | Native, editable FilmCraft projects plus final exports, each verified from evidence (the export is inspected and the saved project reopened) before it is reported done. |

## Native apps

The catalog of reviewed native apps, their launch rules and binary identities is adopted from
[Storytold](https://github.com/devsolux/storytold) v1.6.13 ([`docs/NATIVE_CATALOG.md`](docs/NATIVE_CATALOG.md)).
An installed CLI is identified by its SHA-256. Registrations must be direct (`<app>-cli`, catalog
arguments, roots that exist). storytold-video reports what is missing and the exact command that would
fix it. It never registers, installs, upgrades or replaces a connection on its own.

```bash
python -c "from storytold_video.tools.tool_registry import registry; import json; registry.discover(); print(json.dumps(registry.discovery_summary(), indent=2))"
```

## Quick start

Requires Python 3.11 or newer (`make ci-matrix` checks 3.11 through 3.15). `make` creates `.venv` with
Python 3.11 when `uv` is available; pass `PYTHON_VERSION=3.13` (or any supported version) to choose
another, or activate an existing environment first.

```bash
git clone https://github.com/devsolux/storytold-video-studio.git && cd storytold-video-studio
make setup            # editable install of the package (pyproject.toml), .env from .env.example (every value optional)
make test             # the test suite (no network, no native apps, no model downloads)
```

Then open the folder in your AI host and ask for a video. The agent reads [`docs/AGENT_GUIDE.md`](docs/AGENT_GUIDE.md)
first. Install the native apps you want from their reviewed releases and register them directly in
your host; `native_app_status` tells you what each one needs.

The checkout is the **workspace**: `.env`, `projects/`, `music_library/` and custom playbooks
(`styles/custom/`) live here, outside the Python package. `make install-dev` adds the test
and build tools; `make verify-package` builds the wheel and checks it in a clean environment.
`make clean` removes caches and build output (`__pycache__`, `.pytest_cache`, `.ruff_cache`, `build/`,
`dist/`, `*.egg-info`); `make clean-all` also removes `.venv`, `.ci/` and `node_modules/`, then runs
`make setup` again. Neither touches `.env` or the workspace directories.
CI and security checks run locally (`make ci`, `make lint`, `make format`, `make security`, `make audit`, git hooks via
`make hooks`); see [CONTRIBUTING.md](CONTRIBUTING.md#local-checks).

### Optional extras

Every dependency and its range is declared once, in `pyproject.toml`.

**GPU (`[gpu]`)**: the matched PyTorch set (torch 2.15, torchvision 0.29, torchaudio 2.11) with
Diffusers, Transformers and Accelerate, for the local generation and analysis tools. Run these in
the project's environment:

| Hardware | Install |
|----------|---------|
| Apple Silicon (MPS) | `make install-gpu` — MPS needs macOS 15 or newer ([Apple Silicon setup](docs/APPLE_SILICON_MPS.md)) |
| Linux, NVIDIA (CUDA 13.2) | `make install-gpu` — PyPI's Linux wheels use CUDA 13.2: NVIDIA driver 580+, Turing (`sm_75`) or newer GPU |
| Windows, NVIDIA (CUDA 13.2) | `pip install -e ".[gpu]" --extra-index-url https://download.pytorch.org/whl/cu132` (PyPI's Windows wheel is CPU-only) |
| Linux or Windows, CUDA 13.4 | `pip install -e ".[gpu]" --extra-index-url https://download.pytorch.org/whl/cu134` |
| CPU only (Linux, Windows) | `pip install -e ".[gpu]" --extra-index-url https://download.pytorch.org/whl/cpu` (skips the CUDA runtime download) |

PyTorch 2.15 has no wheels for Intel Macs or Windows on Arm, so the GPU extra does not install there.
Hosts with a CUDA 12 driver or a pre-Turing GPU need PyTorch 2.14, which this extra does not cover.

**Piper TTS (`[tts]`)**: `make setup` installs it, or `pip install -e ".[tts]"`. It does not install on
Python 3.15 yet (its onnxruntime dependency has no CPython 3.15 wheels,
[microsoft/onnxruntime#33271](https://github.com/microsoft/onnxruntime/issues/33271)), on Intel Macs
with Python 3.14 or newer (onnxruntime 1.23.2 is the last release with macOS x86_64 wheels), or on
Windows on Arm (no piper-tts wheel). There `tts_selector` returns the `host_mcp` route instead.

### Installed use (outside a checkout)

The wheel carries the code and every runtime resource (pipeline manifests, schemas, default
config, the reviewed native catalog, built-in playbooks, ComfyUI workflows, the Backlot UI). Writable
data goes in a `storytold` folder in your home folder: the workspace (`.env`, `music_library/`,
`styles/custom/`) in `storytold/video`, and your projects beside it in `storytold/projects`:

| OS | Default workspace | Default projects folder |
|---|---|---|
| macOS, Linux | `~/storytold/video` | `~/storytold/projects` |
| Windows | `%USERPROFILE%\storytold\video` | `%USERPROFILE%\storytold\projects` |

Each folder is created when something is first written there. To use another workspace, set
`STORYTOLD_VIDEO_WORKSPACE` (a leading `~` is expanded on every OS); its projects then go in its own
`projects/` folder. `STORYTOLD_VIDEO_PROJECTS_DIR` moves only the projects. For example:

```bash
pip install dist/storytold_video-1.0.0-py3-none-any.whl
export STORYTOLD_VIDEO_WORKSPACE=~/films/storytold     # optional: another workspace (macOS, Linux)
storytold-backlot open                                 # same CLI as `python -m storytold_video.backlot`
```

```powershell
$env:STORYTOLD_VIDEO_WORKSPACE = "$HOME\films\storytold"  # optional: another workspace (Windows)
storytold-backlot open
```

Only when no home folder can be found do writes stop with an error that says what to set.

### Environment

All optional (see `.env.example`). Provider keys are listed under
[Providers and models](#providers-and-models).

| Variable | Purpose |
|---|---|
| `STORYTOLD_VIDEO_WORKSPACE` | the writable workspace (`.env`, `projects/`, `music_library/`, `styles/custom/`, optional `config.yaml` override); default: the checkout, and for an installed copy `~/storytold/video` (`%USERPROFILE%\storytold\video` on Windows) |
| `STORYTOLD_VIDEO_PROJECTS_DIR` | where projects live (default `projects/` in a checkout or an explicit workspace, and `~/storytold/projects` for an installed copy using the default workspace) |
| `STORYTOLD_VIDEO_ASSET_CACHE`, `STORYTOLD_VIDEO_ASSET_CACHE_DIR`, `STORYTOLD_VIDEO_ASSET_CACHE_MAX_GB` | opt-in asset cache, its folder and size (default `~/.storytold-video/asset_cache`) |
| `STORYTOLD_VIDEO_CACHE_DIR`, `STORYTOLD_VIDEO_CACHE_MAX_GB` | downloaded-clip cache folder and size (default `~/.storytold-video/clips_cache`) |
| `STORYTOLD_VIDEO_ALLOW_NETWORK` | tests only: lifts the test network guard for live tests |
| `STORYTOLD_LOCAL_ENABLED`, `STORYTOLD_LOCAL_MODEL` | enable local video generation and pick the model variant |

## Providers and models

storytold-video works with three kinds of providers. Setup, model variants and
per-provider notes are in [`docs/PROVIDERS.md`](docs/PROVIDERS.md); every
variable is listed with a short description and a link in
[`.env.example`](.env.example).

### Hosted AI models: through your AI host

Remote generation (video, image, 3D, speech, music, sound effects, avatars,
voice conversion and upscaling) runs through MCP servers that your AI host
connects. The host discovers them and records them in the capability
inventory, and their credentials stay with the host. storytold-video has no
direct wrappers or API keys for hosted generation services, so there is nothing
to configure here for them.

Providers that publish their own MCP server include:

| Kind | Providers |
|---|---|
| Multi-model platforms | fal.ai, muapi.ai, Replicate, Atlas Cloud, Runway, Comfy Cloud |
| Video, image, avatars and 3D | Kling AI, MiniMax, Pika, Higgsfield, HeyGen, Black Forest Labs, Ideogram, Bria AI, Meshy, Google Cloud Vertex AI, Alibaba Cloud Model Studio, Tencent Hunyuan |
| Speech and music | ElevenLabs, Fish Audio, Cartesia, Inworld AI, Azure AI Speech, Suno |

Each provider's server endpoint, capabilities, sign-in and billing are in
[Hosted providers and their MCP servers](docs/PROVIDERS.md#hosted-providers-and-their-mcp-servers),
along with the providers that have no generation server yet (OpenAI, xAI, LTX,
Mistral AI, Microsoft Foundry, Modal and Volcengine). Every generation call is
billed by the provider and needs your approval.

### Cloud services called directly

These keys are optional; a source without its key is skipped.

| Service | Used for | Tool | Variables |
|---|---|---|---|
| Azure AI Speech | Fast transcription with word timestamps and diarization | `azure_stt` | `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` |
| Alibaba Cloud Model Studio (DashScope) | Qwen ASR with word timestamps | `dashscope_asr` | `DASHSCOPE_API_KEY` |
| Mistral AI | Voxtral speech-to-text | `mistral_stt` | `MISTRAL_API_KEY` |

Stock and archive media (search and download of existing material; used by the
stock tools, `corpus_builder` and `direct_clip_search`):

| Source | Media | Variables |
|---|---|---|
| Pexels | Images, video | `PEXELS_API_KEY` |
| Pixabay | Images, video, music | `PIXABAY_API_KEY` |
| Unsplash | Images | `UNSPLASH_ACCESS_KEY` |
| Freesound | Music, sound clips | `FREESOUND_API_KEY` |
| Coverr | Video | `COVERR_API_KEY` (optional; raises the rate limit) |
| Videvo | Video | `VIDEVO_API_KEY` |
| Pond5 Public Domain | Archival images and video | `POND5_API_KEY` |
| U.S. National Archives (NARA) | Public-domain images and video | `NARA_API_KEY` |
| Openverse | Openly licensed images | `OPENVERSE_CLIENT_ID`, `OPENVERSE_CLIENT_SECRET` (optional) |
| Wikimedia Commons, Library of Congress, NASA, ESA, JAXA, NOAA | Open-licensed and public-domain images and video | none |
| Internet Archive, Mixkit, Dareful | Open-licensed and public-domain video | none |

### Local models

These run on your machine with no API key. Most need the `gpu` extra
(`make install-gpu`); see [Optional extras](#optional-extras).

| Model | Capability | Tool |
|---|---|---|
| Wan 2.1 / 2.2 | Text- and image-to-video | `wan_video` |
| HunyuanVideo 1.5 | Text- and image-to-video | `hunyuan_video` |
| LTX-2 | Text- and image-to-video | `ltx_video_local` |
| CogVideoX (2B, 5B) | Text-to-video; image-to-video with 5B | `cogvideo_video` |
| Wan 2.2, LTX-2.5, MiniMax H3 (open weights) | Video through ComfyUI workflows | `comfyui_video` |
| FLUX.2 Dev | Images through ComfyUI | `comfyui_image` |
| ACE-Step | Music through ComfyUI | `comfyui_music` |
| Stable Diffusion | Images (default SD 2.1 base; any Diffusers model) | `local_diffusion` |
| Qwen Image 2.1 | Images from local weights | `qwen_image_21` |
| Piper | Offline text-to-speech | `piper_tts` |
| faster-whisper, WhisperX | Speech recognition, speaker diarization | `transcriber` |
| SadTalker, MuseTalk | Talking-head animation | `talking_head` |
| Wav2Lip | Lip synchronization | `lip_sync` |
| Real-ESRGAN | Image and video upscaling | `upscale` |
| GFPGAN, CodeFormer | Face restoration | `face_restore` |
| rembg (U2Net) | Background removal | `bg_remove` |
| CLIP, BLIP-2, LLaVA | Visual analysis | `video_understand` |
| MediaPipe | Face tracking | `face_tracker` |

To turn on local video generation, set for example:

```bash
STORYTOLD_LOCAL_ENABLED=true
STORYTOLD_LOCAL_MODEL=wan2.2-ti2v-5b   # the default; variants in docs/PROVIDERS.md
```

## Pipelines

Animated explainer, animation, avatar spokesperson, character animation, cinematic, clip factory,
documentary, hybrid, localization & dub, podcast repurpose, screen demo, talking head. Each is a
manifest in `src/storytold_video/resources/pipelines/` with director skills in `skills/pipelines/`:

```
research -> proposal -> script -> scene_plan -> assets -> edit -> compose (native) -> publish
```

Every stage checkpoints canonical JSON artifacts (`src/storytold_video/schemas/artifacts/`), logs decisions with the
options considered, tracks cost reservations, and stops for human approval at creative decisions.
Tasks, attempts, approvals and asset revisions are persisted in `projects/<id>/state/production_state.json`.
The **Backlot** board (`python -m backlot`) shows them live.

## Repository map

| Path | What |
|---|---|
| `docs/AGENT_GUIDE.md` | operating contract for the agent |
| `pyproject.toml` | package metadata and every Python dependency (extras: `dev`, `gpu`, `tts`) |
| `src/storytold_video/` | the Python package; `paths.py` resolves every location (package resources vs workspace) |
| `src/storytold_video/resources/` | pipeline manifests, default config, native catalog, ComfyUI workflows |
| `src/storytold_video/state/` | checkpoints and decision log, production state, model download gate |
| `src/storytold_video/backlot/` | the read-only board (`backlot/` at the root only keeps `python -m backlot` working) |
| `src/storytold_video/native/` | catalog, registration, eligibility, inventory, FilmCraft planner/verifier, runtime policy, workspace staging |
| `src/storytold_video/tools/video/video_compose.py` | native composition: `preflight`, `plan`, `verify` |
| `src/storytold_video/tools/native/native_app_status.py` | passive native status for the agent |
| `skills/native/` | adopted app cards + FilmCraft composition skill |
| `docs/CAPABILITY_MATRIX.md` | production capabilities, their owners and verification level |
| `docs/RESPONSIBILITY_MAP.md` | who owns what |
| `docs/ENGINEERING_REPORT.md` | architecture, native status, tests, acceptance scenarios, open decisions |

## License

storytold-video is available under the [MIT License](LICENSE). See
[NOTICE.md](NOTICE.md) for third-party attribution and license notices.
