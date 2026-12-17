# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `make clean-all`: runs `make clean`, removes `.venv`, `.ci/` and `node_modules/`, then runs
  `make setup` again. `.env` and the workspace directories are kept.

### Changed

- `make clean` also removes tool caches (`.pytest_cache`, `.ruff_cache`, `.mypy_cache`,
  `.backlot`, `.npm-cache`), coverage output and packaging output (`build/`, `dist/`,
  `*.egg-info`), and no longer searches the environments or the workspace directories.

### Fixed

- `.claude/skills/d3-viz/SKILL.md` named `.js` templates that ship only as `.jsx`; it now
  matches `.agents/skills/d3-viz`, and a test keeps same-named skill packs identical.
