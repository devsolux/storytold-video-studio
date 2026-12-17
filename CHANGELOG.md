# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `storytold-release-sync` skill (`.agents/skills/`, mirrored in `.claude/skills/`): checks
  whether a newer devsolux/storytold release is out, lists what to review and moves the pinned
  native catalog, cards and provenance. `AGENTS.md` and `CLAUDE.md` point to it.
- Host plugin: a skills-only Agent Plugins 1.0.0 package (`plugin/`, built by
  `scripts/plugin_package.py`) with `.claude-plugin/plugin.json` for Claude Code. It ships the
  explicitly invoked `backlot` skill; per-host install steps are in the README's Installation section, and contracts
  and evidence in `docs/PLUGIN_DISTRIBUTION.md`.
- `make dist`: builds `dist/storytold-video-<version>-plugin.zip` reproducibly, verifies it
  from a fresh extraction and writes a local Claude Code and Codex marketplace in
  `dist/marketplace/`.
- `make release`: prepares `dist/release/<version>/` (ZIP, `SHA256SUMS`, `release.json`)
  from a clean git revision after lint, format-check and the tests.
- `make clean-all`: runs `make clean`, removes `.venv`, `.ci/` and `node_modules/`, then runs
  `make setup` again. `.env` and the workspace directories are kept.
- Hosted route selection: among admitted host MCP servers, hosted generation prefers
  MuAPI → fal → Runway → Atlas Cloud → Comfy Cloud → Replicate per operation, then eligible
  specialists. A route is eligible only when admission (including the user's affirmative
  authorization), the request, entitlement, a current quote, live capacity and the project
  budget check out; otherwise it is blocked or pending verification and gets no upload or
  generation call. The procedure is `skills/meta/hosted-route-selection.md`, the platform
  evidence and scenarios are in `docs/PROVIDERS.md` ("Choosing a hosted route"), and
  `storytold_video.native.hosted_routing` applies the checks offline to the host's evidence.
  Local selectors and the `host_mcp` route are unchanged.

### Changed

- `make clean` also removes tool caches (`.pytest_cache`, `.ruff_cache`, `.mypy_cache`,
  `.backlot`, `.npm-cache`), coverage output and packaging output (`build/`, `dist/`,
  `*.egg-info`), and no longer searches the environments or the workspace directories.
  Release bundles in `dist/release/` are kept.

### Fixed

- `.claude/skills/d3-viz/SKILL.md` named `.js` templates that ship only as `.jsx`; it now
  matches `.agents/skills/d3-viz`, and a test keeps same-named skill packs identical.
