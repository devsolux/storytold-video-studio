# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.1.0] - 2026-12-17

### Added

- Installing from a GitHub release. Claude Code:
  `claude plugin marketplace add devsolux/storytold-video-studio` reads the committed catalog
  `.claude-plugin/marketplace.json` (`make release-catalog`), which installs the version's
  plugin ZIP from its release, pinned by SHA-256; `make release` refuses a catalog that does
  not match the ZIP it publishes. Codex: each release also carries
  `storytold-video-<version>-marketplace.zip`, the local marketplace to extract and add. The
  README shows both, and how to install the Python package from a release tag with
  `uv tool install`.

## [1.0.0] - 2026-12-17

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
- `make release-bundle`: prepares `dist/release/<version>/` (ZIP, `SHA256SUMS`,
  `release.json`) from a clean git revision after lint, format-check and the tests.
- `make release`: runs `make release-bundle`, then tags `v<version>` at a `HEAD` that is on
  `origin/main`, pushes the tag and publishes the bundle as the GitHub release, with the
  version's `CHANGELOG.md` section as notes; it needs `gh` and refuses to replace a published
  release. `AGENTS.md` and `CLAUDE.md` describe the release steps.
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

- Native catalog adopted from Storytold v1.6.14 (was v1.6.13): VectorCraft is pinned at 0.26.0
  (was 0.25.3), and AniCraft 0.3.0's macOS and Linux binaries are now reviewed, so an installed
  AniCraft 0.3.0 is identified by hash instead of staying `version_unverified`. The launch rules
  are unchanged. The VectorCraft card and the safety reference say when FigCraft (0.21.0) and
  VectorCraft (0.25.3, 0.26.0) let agents use an open window; the catalog still launches them
  headless. Storytold now creates the apps' work root at `~/storytold`.
- Default workspace for an installed copy: `~/storytold-video` (`%USERPROFILE%\storytold-video` on
  Windows), with projects in its `projects/` folder, instead of `~/storytold/video` and
  `~/storytold/projects`. Storytold v1.6.14 gives the native apps `~/storytold` as their work root;
  nested inside it, storytold-video's `.env` and projects would be readable by those apps, Storytold's
  `setup` would refuse the folder, and staging would refuse every project file. To keep data from
  the old folders, move `~/storytold/video` to `~/storytold-video` and `~/storytold/projects` into
  it as `projects`.
- `make clean` also removes tool caches (`.pytest_cache`, `.ruff_cache`, `.mypy_cache`,
  `.backlot`, `.npm-cache`), coverage output and packaging output (`build/`, `dist/`,
  `*.egg-info`), and no longer searches the environments or the workspace directories.
  Release bundles in `dist/release/` are kept.

### Fixed

- Hosted routing: a paid route with no usable balance left is blocked before any quote,
  instead of waiting as pending; only a server the inventory records as free is exempt.
- `.claude/skills/d3-viz/SKILL.md` named `.js` templates that ship only as `.jsx`; it now
  matches `.agents/skills/d3-viz`, and a test keeps same-named skill packs identical.

[Unreleased]: https://github.com/devsolux/storytold-video-studio/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.1.0
[1.0.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.0.0
