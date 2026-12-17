---
name: backlot
description: Open the storytold-video Backlot board, a local browser storyboard that shows a production's pipeline stages, script, scene plan and generated assets as they change on disk. Use only when the user asks to open or show Backlot or the storyboard of a storytold-video project.
license: MIT
compatibility: Needs the storytold-video Python package (Python 3.11 or newer), installed separately, which provides the storytold-backlot command, and a local web browser. The board server listens on 127.0.0.1 only.
disable-model-invocation: true
argument-hint: "[project-id]"
metadata:
  package: storytold-video
  entry-point: storytold-backlot
---

# Backlot: open the living storyboard

Open the Backlot board of one storytold-video project, or the library of all projects when no
project id is given. The project id is this skill's only argument and is optional (for example
`/backlot my-trailer`). Hosts that append arguments show it as `ARGUMENTS: <project-id>`.

## Run

1. From any folder, run:

   ```bash
   storytold-backlot open <project-id>
   ```

   Leave out `<project-id>` to open the library view. If `storytold-backlot` is not on `PATH`, run
   the same command with the Python that has storytold-video installed:
   `python -m storytold_video.backlot open <project-id>`. Inside a storytold-video checkout,
   `python -m backlot open <project-id>` is the same command.
2. Report the URL the command prints (`backlot: http://127.0.0.1:<port>/...`). The command is
   idempotent: it starts the board server in the background when it is not running, waits for it,
   then opens the browser.

## What it reads and changes

- It reads projects from the storytold-video workspace: `STORYTOLD_VIDEO_PROJECTS_DIR` when set,
  otherwise the workspace's projects folder (`STORYTOLD_VIDEO_WORKSPACE`, the checkout, or
  `~/storytold-video` with projects in `~/storytold-video/projects`). It never writes project files.
- It starts one local server process on 127.0.0.1 (port 4750, or `BACKLOT_PORT`) and caches
  thumbnails in the workspace's `.backlot/` folder. Nothing is installed, downloaded or registered.

## Rules

- The board is an observer, never a blocker. If the command fails or prints "Continuing without the
  board", report its message and carry on with the user's request.
- If neither command exists, storytold-video is not installed for this host. Say so and stop:
  installing Python packages needs the user's approval. Setup instructions:
  <https://github.com/devsolux/storytold-video-studio#installation>.
- Never update the board by hand. It derives everything from the checkpoints, artifacts, assets and
  events in the project's folder, so it stays accurate as long as those do.
