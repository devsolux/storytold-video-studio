---
name: reel
description: Make or continue a storytold-video production from the installed package, with no checkout. It follows the storytold-video agent guide (pipelines, director skills, tool preflight, checkpoints and reviews) and keeps projects in the storytold-video workspace. Use only when the user asks to make, continue or review a video with storytold-video.
license: MIT
compatibility: Needs the storytold-video Python package (Python 3.11 or newer), installed separately, at a version that provides the storytold-video command; the package carries the agent guide and the skills this skill follows. What a production can generate depends on the providers and native apps available to the host, which the guide's preflight reports.
disable-model-invocation: true
argument-hint: "<what to make or work on>"
metadata:
  package: storytold-video
  entry-point: storytold-video
---

# Reel: produce a video with storytold-video

Treat this skill's argument as the production request (for example
`/reel a 30-second German explainer for TikTok`). Hosts that append arguments show it as
`ARGUMENTS: <request>`. With no request, ask the user what to make or which project to continue,
then go on.

## 1. Locate this copy

From any folder, run:

```bash
storytold-video paths
```

It prints one JSON object:

| Field | What it is |
|---|---|
| `guide` | the agent guide, the production contract |
| `guide_paths` | where each folder the guide names (docs/, skills/, .agents/skills/, src/storytold_video/, projects/, music_library/, styles/custom/) is in this copy |
| `commands` | the command to run in place of each one the guide names |
| `workspace`, `projects` | where productions are written: `~/storytold-video` and its projects folder unless `STORYTOLD_VIDEO_WORKSPACE` or `STORYTOLD_VIDEO_PROJECTS_DIR` says otherwise |
| `python` | the interpreter storytold-video is installed in |

- If `storytold-video` is not found, or it fails with "no agent guide", the installed package is
  missing or older than this skill. Say so and stop: installing or upgrading Python packages needs
  the user's approval. Setup: <https://github.com/devsolux/storytold-video-studio#installation>.
- `source` is `installed` for a package install and `checkout` inside a storytold-video checkout.
  Either way, use the paths it prints.

## 2. Read the guide, then follow it

Read the whole file at `guide` before any other action, and follow it as written: its routing for
the request, Rule Zero (every production goes through a pipeline), the preflight, the director
skills, the Layer 3 packs, decisions, checkpoints and reviews. This skill changes none of its
rules; it only says where its files are and how to run its commands.

## 3. Translate the guide's paths and commands

The guide and every skill it sends you to are written as if a checkout were the current folder.
Resolve them through the JSON from step 1:

| The guide or a skill says | Use |
|---|---|
| a file under docs/, skills/ or .agents/skills/ | the same relative path under that folder's entry in `guide_paths` |
| a file under src/storytold_video/ (pipeline manifests, schemas, tools) | the same relative path under `guide_paths["src/storytold_video/"]` |
| `projects/<id>/...`, also inside code such as `open('projects/<id>/...')` | the same path under `projects` |
| music_library/, styles/custom/ | their entries in `guide_paths` (in the workspace) |
| `python ...` (for example `python -c "from storytold_video..."`) | `storytold-video python ...`: the same arguments, run by the Python storytold-video is installed in |
| `python -m backlot open <id>` | `storytold-backlot open <id>` |

Once translated, no command depends on the current folder, so run them from any folder.

## 4. Rules

- Write only into the workspace (projects, music library, custom styles). The guide, the skills and
  the package are read-only: an upgrade replaces them.
- Everything that spends money, installs, downloads or registers something needs the user's
  approval first, as the guide says. That includes registering native apps in the host: native
  composition runs only when the host already lists the native app's MCP tools, which the guide's
  native preflight checks.
- The project folder is the record. Write checkpoints, decisions and reviews through the package's
  own functions, as the guide shows, and never mark a stage done that did not run.
- The Backlot board is an observer, never a blocker: if it fails to open, report its message and
  carry on.
