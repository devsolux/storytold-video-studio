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
[Storytold](https://github.com/devsolux/storytold) v1.6.14 ([`docs/NATIVE_CATALOG.md`](docs/NATIVE_CATALOG.md)).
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
`dist/` except `dist/release/`, `*.egg-info`); `make clean-all` also removes `.venv`, `.ci/` and
`node_modules/`, then runs `make setup` again. Neither touches `.env` or the workspace directories.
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
config, the reviewed native catalog, built-in playbooks, ComfyUI workflows, the Backlot UI), and the
production instructions an agent follows: the agent guide, the docs it cites, `skills/` and the
Layer 3 packs, in `storytold_video/library/` at their checkout paths. `storytold-video paths` prints
where each of those is, and the workspace and projects folders, as JSON. Writable
data goes in a `storytold-video` folder in your home folder: the workspace (`.env`,
`music_library/`, `styles/custom/`), with your projects in its `projects/` folder:

| OS | Default workspace | Default projects folder |
|---|---|---|
| macOS, Linux | `~/storytold-video` | `~/storytold-video/projects` |
| Windows | `%USERPROFILE%\storytold-video` | `%USERPROFILE%\storytold-video\projects` |

It is not inside `~/storytold`, the folder Storytold's `setup` gives the native apps as their work
root: those apps may read everything in it ([Native apps](#native-apps)).

Each folder is created when something is first written there. To use another workspace, set
`STORYTOLD_VIDEO_WORKSPACE` (a leading `~` is expanded on every OS); its projects then go in its own
`projects/` folder. `STORYTOLD_VIDEO_PROJECTS_DIR` moves only the projects. For example:

```bash
pip install dist/storytold_video-1.3.1-py3-none-any.whl   # or: uv tool install <same wheel>
export STORYTOLD_VIDEO_WORKSPACE=~/films/storytold     # optional: another workspace (macOS, Linux)
storytold-video paths                                  # guide, library, workspace, projects, Python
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
| `STORYTOLD_VIDEO_WORKSPACE` | the writable workspace (`.env`, `projects/`, `music_library/`, `styles/custom/`, optional `config.yaml` override); default: the checkout, and for an installed copy `~/storytold-video` (`%USERPROFILE%\storytold-video` on Windows) |
| `STORYTOLD_VIDEO_PROJECTS_DIR` | where projects live (default: the workspace's `projects/` folder, `~/storytold-video/projects` for an installed copy) |
| `STORYTOLD_VIDEO_ASSET_CACHE`, `STORYTOLD_VIDEO_ASSET_CACHE_DIR`, `STORYTOLD_VIDEO_ASSET_CACHE_MAX_GB` | opt-in asset cache, its folder and size (default `~/.storytold-video/asset_cache`) |
| `STORYTOLD_VIDEO_CACHE_DIR`, `STORYTOLD_VIDEO_CACHE_MAX_GB` | downloaded-clip cache folder and size (default `~/.storytold-video/clips_cache`) |
| `STORYTOLD_VIDEO_ALLOW_NETWORK` | tests only: lifts the test network guard for live tests |
| `STORYTOLD_LOCAL_ENABLED`, `STORYTOLD_LOCAL_MODEL` | enable local video generation and pick the model variant |

## Installation

Using storytold-video from an AI host takes two parts: the **storytold-video Python package**,
which does the work, and an **entry point in your host**. Hosts with plugin support get the
storytold-video plugin: one skills-only, explicitly invoked
[Agent Plugins](https://agent-plugins.org/specification) 1.0.0 package (with
`.claude-plugin/plugin.json` for Claude Code). The plugin holds two skills: **Reel**
(`reel`), which makes or continues a video production from the installed package, with no
checkout, and **Backlot** (`backlot`), which opens a project's living storyboard. Reel is new
in 1.3.0; 1.2.0 and earlier ship Backlot only. Opening a checkout as a workspace still gives every
workflow (Backlot, `/reel`, animated drawing) through the files listed per host.

| Host | Plugin route | Skills from the plugin | Workspace entry point | Status (2026-12-17) |
|---|---|---|---|---|
| [Claude Code](#claude-code) | the release catalog in this repository, a local marketplace, or `--plugin-dir` for one session | `/storytold-video:reel`, `/storytold-video:backlot` | `CLAUDE.md`, `.claude/commands/` | validated by `claude plugin validate --strict`; 1.3.1 installed and loaded |
| [Codex CLI](#codex-cli) | local marketplace (`make dist`, or a release's marketplace ZIP) | `$reel`, `$backlot` | `AGENTS.md`, `.codex/prompts/` | contract checked, package validated |
| [GitHub Copilot CLI](#github-copilot-cli) | path install, or `--plugin-dir` for one session | the `reel` and `backlot` skills | `AGENTS.md` | contract checked, package validated |
| [Antigravity CLI](#antigravity-cli) | `agy plugin install` | `/reel`, `/backlot` | none | contract checked, package validated |
| [VS Code with GitHub Copilot](#vs-code-with-github-copilot) | Install Plugin from Source | `/reel`, `/backlot` | `AGENTS.md` | contract checked, package validated |
| [Cursor](#cursor) | none | none | `.cursor/rules/`, `.cursor/commands/` | workspace only |
| [Windsurf](#windsurf) | none | none | `.windsurfrules`, `AGENTS.md` | workspace only |

The plugin is installed only in Claude Code so far (1.3.1, from the release catalog); for the
other hosts the status says how far each route has been checked. Contracts, package rules and evidence are in
[`docs/PLUGIN_DISTRIBUTION.md`](docs/PLUGIN_DISTRIBUTION.md).

### 1. Install the package

The plugin carries no Python code. Install storytold-video once so that `storytold-video` and
`storytold-backlot` are on the `PATH` your host starts with. Without a checkout, install it as a
command from the tag of a [release](https://github.com/devsolux/storytold-video-studio/releases)
(here 1.3.1). Reel needs 1.3.0 or later, the first release with the `storytold-video` command;
1.2.0 and earlier have only `storytold-backlot`.

```bash
uv tool install "git+https://github.com/devsolux/storytold-video-studio@v1.3.1"
storytold-video paths             # check: the guide, the workspace (~/storytold-video) and its projects
```

That is all an installed copy needs: the package carries the agent guide and skills, and
projects go in `~/storytold-video/projects` with no setting. From a checkout instead:

```bash
git clone https://github.com/devsolux/storytold-video-studio.git
cd storytold-video-studio
make setup                        # .venv with the package, .env from .env.example
source .venv/bin/activate         # start your host from this shell, or install the wheel instead
storytold-backlot --help          # check
```

A checkout is its own workspace (projects in its `projects/` folder). To use a build of the
checkout outside it, build the wheel with `make build` and install it as described in
[Installed use](#installed-use-outside-a-checkout). Backlot needs no native apps; a Reel
production uses those your host has registered ([Native apps](#native-apps)).

### 2. Build the plugin

```bash
make dist
```

This writes `dist/storytold-video-<version>-plugin.zip`, verifies it from a fresh extraction and
prints its path and SHA-256. It also writes `dist/marketplace/`: the extracted plugin
(`dist/marketplace/plugins/storytold-video/`) with a Claude Code catalog and a Codex catalog,
both named `storytold-video-local`. The steps below install from there.

`make release-bundle` prepares `dist/release/<version>/` from a clean git revision: the plugin
ZIP, `storytold-video-<version>-marketplace.zip` (the same folder as `dist/marketplace/`),
`SHA256SUMS` and `release.json` with the source revision; check a bundle with
`cd dist/release/<version> && shasum -a 256 -c SHA256SUMS`. `make release` also tags
`v<version>` and publishes the bundle as a
[GitHub release](https://github.com/devsolux/storytold-video-studio/releases) with the same
files. Without a checkout, install the plugin from a release as described per host below.

### Claude Code

Status: **validated** on Claude Code 2.1.282 (macOS arm64), and **installed and loaded**
there on 2026-12-18: 1.3.1 from the release catalog
(`storytold-video@storytold-video-releases`), at user scope. A new session lists the plugin,
`/storytold-video:reel` and `/storytold-video:backlot`; neither skill has been run in the host
yet.

From a GitHub release, without a checkout:

```bash
claude plugin marketplace add devsolux/storytold-video-studio
claude plugin install storytold-video@storytold-video-releases
```

The repository's catalog (`.claude-plugin/marketplace.json`, named `storytold-video-releases`)
installs the plugin ZIP of the latest release from GitHub, pinned by its SHA-256: Claude Code
refuses a download that does not match. To stay on one release, add the marketplace at its
tag, `devsolux/storytold-video-studio@v<version>`, for releases after 1.0.0 (1.0.0 was tagged
before the catalog was added).

From a checkout, after `make dist`:

```bash
claude plugin marketplace add ./dist/marketplace
claude plugin install storytold-video@storytold-video-local
```

Claude Code loads a local-path marketplace in place, so keep `dist/marketplace/` while the
plugin is installed. To try it for one session without installing anything:
`claude --plugin-dir dist/storytold-video-1.3.1-plugin.zip`.

- **Use:** `/storytold-video:reel <what to make>` starts or continues a production;
  `/storytold-video:backlot [project-id]` opens the board. Claude never loads either skill on
  its own.
- **Check:** `claude plugin list` shows `storytold-video`.
- **Update:** from a release, `claude plugin marketplace update storytold-video-releases`,
  then `claude plugin update storytold-video@storytold-video-releases`; from a checkout,
  `make dist`, then `claude plugin marketplace update storytold-video-local` and
  `claude plugin update storytold-video@storytold-video-local`. The manifest pins the
  version, so an update takes effect when the version changes.
- **Remove:** see [Remove everything](#remove-everything-from-claude-code) below.
- **Workspace:** open the checkout; `CLAUDE.md` applies and `/backlot`, `/reel` and
  `/animated-drawing` come from `.claude/commands/`.

#### Remove everything from Claude Code

Uninstall the plugin first, then its marketplace, then the Python package unless another host
still uses it (`uv tool uninstall storytold-video` for a uv tool install,
`pip uninstall storytold-video` for a pip install; a checkout's `.venv` goes with the
checkout):

```bash
claude plugin uninstall storytold-video@storytold-video-releases
claude plugin marketplace remove storytold-video-releases
uv tool uninstall storytold-video
```

For a plugin installed from a checkout, use `storytold-video-local` in place of
`storytold-video-releases`. The workspace (`~/storytold-video`, with your `.env` and `projects/`) and the caches in
`~/.storytold-video/` stay; delete them yourself only once you no longer need them.

### Codex CLI

Status: **contract checked and package validated** against rust-v0.178.0; Codex is not
installed here and documents no plugin validator.

From a GitHub release: releases after 1.0.0 carry the marketplace as
`storytold-video-<version>-marketplace.zip`. Set `V` to that version, then download it, check
it and add it:

```bash
V=1.3.1
U=https://github.com/devsolux/storytold-video-studio/releases/download/v$V
mkdir -p ~/.storytold-video/releases/$V && cd ~/.storytold-video/releases/$V
curl -fL -O "$U/SHA256SUMS" -O "$U/storytold-video-$V-marketplace.zip"
shasum -a 256 -c --ignore-missing SHA256SUMS
unzip -q "storytold-video-$V-marketplace.zip" -d ~/.storytold-video/marketplace
codex plugin marketplace add ~/.storytold-video/marketplace
```

From a checkout, after `make dist`:

```bash
codex plugin marketplace add ./dist/marketplace
```

Then open `/plugins` in Codex, select `storytold-video` from `storytold-video-local`, enable it
and start a new session. Codex reads `.agents/plugins/marketplace.json`; the entry is
`AVAILABLE`, so nothing installs itself. Enablement is recorded in `~/.codex/config.toml`
under `[plugins."storytold-video@storytold-video-local"]`.

- **Use:** mention `$reel` with what to make, or `$backlot`. Neither runs implicitly
  (`agents/openai.yaml`).
- **Check:** `/plugins` lists `storytold-video` as enabled.
- **Update:** from a release, delete `~/.storytold-video/marketplace`, extract the new
  version's marketplace ZIP there as above, then
  `codex plugin marketplace upgrade storytold-video-local`; from a checkout, `make dist`, then
  `codex plugin marketplace upgrade storytold-video-local`.
- **Remove:** see [Remove everything](#remove-everything-from-codex-cli) below.
- **Workspace:** Codex reads `AGENTS.md`; for `/backlot` and `/animated-drawing`, copy
  `.codex/prompts/` to `~/.codex/prompts/` by hand (`.codex/prompts/README.md`).

#### Remove everything from Codex CLI

Remove the plugin first, then its marketplace, then the Python package unless another host
still uses it (`uv tool uninstall storytold-video` for a uv tool install,
`pip uninstall storytold-video` for a pip install; a checkout's `.venv` goes with the
checkout):

```bash
codex plugin remove storytold-video@storytold-video-local
codex plugin marketplace remove storytold-video-local
uv tool uninstall storytold-video
```

If you copied the prompts, also delete `~/.codex/prompts/backlot.md` and
`~/.codex/prompts/animated-drawing.md`; if you installed from a release, also delete
`~/.storytold-video/marketplace` and `~/.storytold-video/releases`. The workspace (`~/storytold-video`, with your `.env`
and `projects/`) and the caches in `~/.storytold-video/` stay; delete them yourself only once
you no longer need them.

### GitHub Copilot CLI

Status: **contract checked and package validated** against 1.0.128; Copilot CLI is not
installed here and documents no plugin validator.

```bash
copilot plugin install ./dist/marketplace/plugins/storytold-video
```

GitHub marks installs from a path as deprecated, and an organization allowlist can block them.
To try it for one session instead:
`copilot --plugin-dir dist/marketplace/plugins/storytold-video`. Copilot CLI reads the root
Agent Plugins `plugin.json` before `.claude-plugin/plugin.json`.

- **Use:** ask for the `reel` or `backlot` skill by name. A project or personal skill with
  the same name takes precedence over the plugin's.
- **Check:** `copilot plugin list` shows `storytold-video`.
- **Update:** `make dist`, then `copilot plugin update storytold-video`.
- **Remove:** `copilot plugin uninstall storytold-video`.
- **Workspace:** Copilot CLI reads `AGENTS.md` from the checkout.

### Antigravity CLI

Status: **contract checked and package validated**; Agent Plugins 1.0.0 needs CLI 1.5.9 or
newer. `agy` is not installed here, so its validator has not been run.

```bash
agy plugin validate --strict dist/marketplace/plugins/storytold-video
agy plugin install ./dist/marketplace/plugins/storytold-video
```

- **Use:** `/reel <what to make>`, `/backlot [project-id]`.
- **Check:** `agy plugin list --json` shows `storytold-video`.
- **Update:** `make dist`, then install again.
- **Remove:** `agy plugin uninstall storytold-video` (or `agy plugin disable storytold-video`).

### VS Code with GitHub Copilot

Status: **contract checked and package validated**; seen with VS Code 1.151.0 and built-in
Copilot Chat 0.79.0 (macOS arm64), not installed yet. VS Code documents no plugin validator.

1. Turn on the `chat.plugins.enabled` setting.
2. Run **Chat: Install Plugin from Source** from the Command Palette and choose the local
   folder `dist/marketplace/plugins/storytold-video`.

- **Use:** type `/reel` with what to make, or `/backlot`, in chat. Neither skill is loaded
  automatically.
- **Check:** **Chat: Open Customizations** > **Plugins** lists `storytold-video`.
- **Update:** `make dist`, then **Chat: Update Plugins**.
- **Remove:** from the same **Plugins** view.
- **Workspace:** Copilot in VS Code reads `AGENTS.md` as project instructions.

### Cursor

Status: **workspace only**. Open the checkout in Cursor: `.cursor/rules/storytold-video.mdc`
applies to every chat (`alwaysApply`), and `/backlot` and `/animated-drawing` come from
`.cursor/commands/`. No plugin is offered: Cursor's rules documentation now redirects to
docs.grok.com and no Cursor release was available to check.

### Windsurf

Status: **workspace only**. Open the checkout in Windsurf: `.windsurfrules` and `AGENTS.md`
apply. No plugin is offered: Windsurf's AGENTS.md documentation now redirects to
docs.devin.ai and no Windsurf release was available to check.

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
| `pyproject.toml` | package metadata and every Python dependency (extras: `dev`, `gpu`, `tts`); `[tool.storytold-video.library]` selects the instructions the wheel carries |
| `setup.py` | one build step: copies that selection into the wheel under `storytold_video/library/` |
| `src/storytold_video/` | the Python package; `paths.py` resolves every location (package resources vs workspace) |
| `src/storytold_video/resources/` | pipeline manifests, default config, native catalog, ComfyUI workflows |
| `src/storytold_video/state/` | checkpoints and decision log, production state, model download gate |
| `src/storytold_video/backlot/` | the read-only board (`backlot/` at the root only keeps `python -m backlot` working) |
| `src/storytold_video/native/` | catalog, registration, eligibility, inventory, FilmCraft planner/verifier, runtime policy, workspace staging |
| `src/storytold_video/tools/video/video_compose.py` | native composition: `preflight`, `plan`, `verify` |
| `src/storytold_video/tools/native/native_app_status.py` | passive native status for the agent |
| `skills/native/` | adopted app cards + FilmCraft composition skill |
| `plugin/` | host plugin source: `plugin.toml` (allowlist, metadata, routes), the packaged skills and the vendored Agent Plugins schema; built by `scripts/plugin_package.py` (`make dist`) |
| `docs/PLUGIN_DISTRIBUTION.md` | host plugin contracts, package rules and per-host evidence |
| `docs/CAPABILITY_MATRIX.md` | production capabilities, their owners and verification level |
| `docs/RESPONSIBILITY_MAP.md` | who owns what |
| `docs/ENGINEERING_REPORT.md` | architecture, native status, tests, acceptance scenarios, open decisions |

## License

storytold-video is available under the [MIT License](LICENSE). See
[NOTICE.md](NOTICE.md) for third-party attribution and license notices.
