# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.6.0] - 2026-12-20

### Added

- The hosted video comparison treats the brief's explicit constraints as pass/fail checks on
  the chosen evaluation: required criteria (`required_criteria`), a speed limit per job
  (`max_job_seconds`, met by 9 in 10 cases, from per-case `seconds`) and a reliability limit
  (`max_generation_failure_rate`). A model without the measurement is not ranked, and the
  reply states speed or reliability only when the brief sets the limit.
- `accept_reply` returns the confirmation the host shows after a pick (`confirmation`): the
  model, its server and the estimated price of the whole work.

### Changed

- `selection_blockers` compares the route with `route_changes`, so every material field
  (controls and account included) needs fresh approval, and refuses a quote stating no expiry
  unless it was read again after the list was shown and after the last submission
  (`record_choice_submission(..., quote_checked_at=...)`).

## [1.5.0] - 2026-12-20

### Added

- Hosted video requests (text-to-video, image/reference-to-video, video extension) open with
  three verified model choices: 1 Lowest cost, 2 Balanced, 3 Best measured quality, each
  quoted for the whole requested work, with one recommended and an explicit pick required.
  `storytold_video.native.hosted_video_choice` validates the host's catalog, quote, account and
  evaluation evidence (case-by-case results; a typed-in score proves nothing), selects one
  versioned evaluation protocol before prices are compared, prices every job exactly
  (minimums, rounding, fees, credit conversions), assigns the numbers by a documented
  frontier and gain rule, and renders the reply the host shows unchanged. It is the one
  exception to the platform-first order; the generic router and the local selectors are
  unchanged.
- `ProductionState` saves each displayed choice list with a digest (`offer_choices`,
  `choice_list`, `answer_choices`, `cancel_choices`, `record_choice_submission`), so a reply
  after a restart binds to what was shown, a replay changes nothing and a tampered list is
  refused. Existing project files stay readable.
- `selection_blockers` checks a sample, batch or retry of the chosen model against the saved
  choice: the same route and settings, a fresh quote at the approved price, the approvals, and
  no earlier submission of the same scope. `provider_selection_entry` logs the pick.
- `Requirement` can bind a server and tool, so `plan_routes` keeps a route the user chose.

## [1.4.0] - 2026-12-19

### Added

- Remake a reference with original content (cinematic and animated-explainer, opt-in via
  `reference_input.remake`): the reference stays evidence of structure and timing, and
  every deliverable file is original or the user's own. See `docs/REFERENCE_REMAKE.md`.
- `video_analyzer` `structured_observations` (with `selected_range`) records the
  analysed file's SHA-256, the timebase as ffprobe reports it (verified, variable or
  unknown, never a default), shots, transcribed speech as its own layer, focus frames on
  the opening and at every cut, and what stayed unknown. The brief schema now also
  covers the `motion_type` (`unknown` included) and `flow_variance` the analyzer already
  wrote, `style_profile.audio_energy_profile` and `_analysis_meta`. Earlier briefs stay
  valid.
- A versioned `remake_plan` artifact: each observed moment is preserved, adapted or
  omitted with a reason, then linked to script sections, scenes, assets and cuts as each
  stage creates them, with timing anchors and ordering rules. The checkpoint writer checks
  the links due at each stage and refuses unexplained gaps, unknown ids, collapsed or
  reordered moments and reuse of the reference.
- The FilmCraft composition plan carries a `timeline` block (cuts, overlays and sound
  effects at their output frames). `video_compose plan` refuses a timeline that breaks a
  promised moment, and `verify` adds remake findings to the final review: an inspection
  plan, coverage, separate technical and creative results, precise repairs, and findings
  bound to the reference, observations, plan, timeline and export, kept as history when
  any of them changes.

## [1.3.1] - 2026-12-18

### Fixed

- The Backlot board no longer fails with a server error when a project file is valid JSON
  of an unexpected shape (a `null` scene-plan `metadata`, scene times written as strings,
  `script.sections` as an object, a checkpoint's `artifacts` as a list, a non-string asset
  `path`, or an `events.jsonl` line that is not an object): the affected card or field is
  left empty and the rest of the board renders, as `load_board_state` promises.
- A relative `STORYTOLD_VIDEO_PROJECTS_DIR` is resolved (and stripped) once, like the
  workspace, so a later change of folder no longer moves where projects are written.
- `export_bundle` exports a deliverable at the project root (`projects/<id>/final.mp4`)
  into `projects/<id>/exports/`. It used to name the project `projects` and write to
  `exports/projects/` under the current folder, where every such project overwrote the
  last one's video.
- A re-export with `export_bundle` into the same folder removes the tool's own files that
  the new run does not write (an old thumbnail, tags, chapters or subtitles), so the bundle
  holds only the current deliverable. The `publish_log` is validated before anything is
  written, and a chapter whose start time is not a number is an error, not a crash.
- A failed production task can be retried again: a second definition of the terminal task
  states in `production_state.py` had made `failed` final, although `ready()` listed the
  task as runnable.
- `ProductionState.reconcile` settles an unknown attempt as succeeded only when the evidence
  covers every output the task declared in `expected_outputs`, and it reads relative
  evidence paths against the project folder, as `expected_outputs` are.
- `ProductionState.register_asset` records a revert to earlier bytes (`supersedes` set) as a
  new revision, which marks the tasks that used the replaced asset stale, and gives the same
  bytes at a second path their own asset instead of overwriting the first one's row.
- Approval gates can no longer be skipped through `pipeline_type`: `write_checkpoint` reads
  the project marker on every write and refuses a `pipeline_type` that contradicts it
  (`"unknown"` included), refuses to write when `project.json` is unreadable, and
  `load_pipeline` accepts only manifest names, so a path such as `../config` is an unknown
  pipeline and fails closed. `checkpoint_policy="manual_all"` now gates every stage, as
  documented.
- `init_project` and the checkpoint functions accept only a `project_id` that names one
  folder inside the projects root; `../x` or an absolute path used to write outside it.
- `project.json` and `decision_log.json` are written atomically, and decision-log merges
  are serialized under a lock, so concurrent checkpoint writes no longer drop decisions or
  leave a truncated file.
- `CostTracker` enforces the budget it is given: an explicit `budget_total_usd` (the approved
  budget) now wins over the one saved in `cost_log.json`, which used to replace it, so a
  lowered budget was never applied. Without one, the ledger's budget applies as before.
  Negative, NaN and infinite amounts are refused (a negative reservation used to enlarge the
  usable budget), and a reservation that exactly fits is no longer refused for float
  rounding.
- The model-download gate no longer treats a partly downloaded Hugging Face model as cached:
  a snapshot counts only when it holds weight files that are all on disk (and every shard a
  sharded checkpoint's index lists). An interrupted first run used to let the next run
  download the weights without approval.
- Local CogVideoX, LTX and HunyuanVideo `image_to_video` fails at once with a clear error,
  and the download gate asks for nothing, instead of loading the text-to-video model and
  failing after it.
- DashScope transcription stops at once on a canceled or unknown task instead of polling
  until the timeout.
- Native status blocks an app (`registration_ambiguous`) when one server name is registered
  to launch different things in different host scopes, Claude's local scope
  (`~/.claude.json` → `projects[<cwd>].mcpServers`) now included: the host connects only one
  of them, so the live server could not be tied to the binary that was checked. A reviewed
  binary of another app saved under an app's executable name is blocked
  (`binary_wrong_app`), the binary-identity cache notices permission changes and new hard
  links, and a NUL byte in a registered command blocks that app instead of crashing Discover.
- FilmCraft export verification is stricter where it used to pass on bad evidence: a
  missing-media receipt in an unrecognised shape, an export whose job failed, was cancelled
  or did not finish, reopened per-track clip counts that differ from the plan (when the
  receipt has them), and fewer spot-frame receipts than the plan's `spot_frames` no longer
  verify. `video_compose verify` returns `success: false` and writes no render report until
  every gate has passed. `skills/native/filmcraft-composition.md` says to record a receipt for
  every planned spot frame.
- Composition plans block video overlays longer than their media, narration that ends at or
  before its start, negative source in-points and unreadable frame rates; digests are
  compared without regard to case or surrounding spaces.
- A capability inventory whose `captured_at` has no timezone is rejected by the schema and
  read as invalid, instead of crashing native status and `video_compose`, which now validate
  the inventory first. Hosted platforms given by display name or in another case (`MuAPI`)
  keep their place in the route priority.
- `direct_clip_search` downloads to a `.part` file and moves it into place only when
  complete, so a failed or timed-out download is no longer reused as a finished clip, and it
  skips provider clip ids that would write outside the output folder; Mixkit and JAXA ids
  are now stable and unique.
- Pixabay errors no longer show the API key; Pixabay video search applies the duration
  limits (the API ignores them) and falls back to a lower quality when 4K is missing; Pexels
  video downloads no longer fail on renditions without a width; Pond5 hits are labelled
  video or image correctly; archive.org file names with `#` or `?` download.
- The asset cache keys of the Pixabay and Pexels tools include every option that changes
  the result (safe search, durations, quality, size).
- A damaged asset-cache manifest can no longer make the cache copy or delete files outside
  its folder, and the asset and clip caches clear a lock left by a crashed process instead
  of waiting out the timeout on every call.
- The final review no longer passes a video that breaks its delivery promise (or whose
  promise could not be validated), lacks the audio the edit placed, misses its target length
  by more than 25%, or could not be sampled: the status used to depend on keywords in the
  issue text. It no longer counts frames left over from an earlier review either.
- ComfyUI configured with a server on another machine no longer counts as local generation,
  so `local_only`, `fully_offline` and `no_external_asset_transfer` rule it out; stock search
  tools no longer count as video or image generation coverage at preflight.
- Failed or timed-out screen recordings are reported as failures, and macOS recording
  captures the screen (not the camera) and the microphone, reporting audio as captured.
- `video_downloader` gives each download its own file names, so a second URL into the same
  folder no longer returns the first video or its subtitles, and an unknown duration (a live
  stream) no longer bypasses `max_duration_seconds` (`0` disables the limit).
  `video_analyzer` fails when no step succeeded and passes on model-download approval
  requests from the steps it runs.
- Unreadable source files are flagged in `source_media_review` instead of being listed as
  reviewed.
- Building a corpus fails, with the search errors, when every stock source search fails;
  it used to report success with no clips added.
- Blank lines in a retrieval corpus index no longer mix up clips, and embeddings are saved
  atomically.
- Upscaling and face restoration fail when the result cannot be written.
- Subtitles stay well-formed with blank lines inside text, empty or out-of-order words, and
  karaoke cues of more than 100 words; transcript text that would read as an SRT tag (such as
  `<i>`) stays literal.
- Changing Piper's `sentence_silence`, ComfyUI music's sampling or workflow settings, or face
  restoration's `bg_upsampler` produces a new file instead of a cached one.

## [1.3.0] - 2026-12-17

### Added

- The plugin's **Reel** skill (`/storytold-video:reel <what to make>`, `$reel` in Codex)
  makes or continues a production from an installed copy, with no checkout: projects go in
  the default workspace, `~/storytold-video/projects`, with no setting. It runs
  `storytold-video paths` and follows the agent guide, translating its checkout paths and
  its `python` commands.
- The wheel carries the production instructions: the agent guide, the docs it cites,
  `skills/` and the Layer 3 packs (`.agents/skills/`, without the repository-maintenance
  `storytold-release-sync`), in `storytold_video/library/` at their checkout paths.
  `pyproject.toml` `[tool.storytold-video.library]` selects them and a `setup.py` build step
  copies them; an editable install reads them from the checkout. Files git ignores are left
  out, and a file named like a credential or containing a key or token stops the build.
  `make verify-package` checks the library and the `storytold-video` command from a clean
  virtualenv.
- The `storytold-video` command: `storytold-video paths` prints, as JSON, where this copy's
  guide, skills, package, workspace, projects and Python are, and where each checkout path
  the guide names is; `storytold-video python ...` runs that Python, so the guide's
  `python -c` commands work from a uv tool install. `paths.LIBRARY_DIR` and
  `paths.library_root()` give the library folder.
- `docs/AGENT_GUIDE.md`: "Running From an Installed Copy".

### Fixed

- `make ci` no longer fails after a wheel is built inside the checkout (`pip install .`):
  the test that allows only one native catalog skips the `build/` and `dist/` output.

## [1.2.0] - 2026-12-17

### Changed

- `docs/PROVIDERS.md`, MuAPI: no MCP tool quotes a media job, so quote it with muapi's
  public pricing API (`GET https://api.muapi.ai/api/v1/models`, and
  `POST .../models/<model>/estimate-cost` for dynamically priced models) using the inputs
  the server actually sends. The MCP server sends `resolution: 1080p` for Veo 3.1 Lite, which
  bills the 1080p price ($0.39 for an 8-second shot) while delivering 720×1280. Results expire
  30 days after creation; reconcile with the `cost.amount_usd` the responses report. Neither
  muapi MCP server has a speech tool, and separate text-to-video shots do not keep a person's
  look: edit a still from an approved shot's frame and animate it with image-to-video.
  `docs/CAPABILITY_MATRIX.md`: FilmCraft's narration voices are en-US only.

### Fixed

- A cut whose `source` names an asset id (such as `video-scene-1`) is judged by its asset
  manifest entry, so `video_compose` no longer blocks a motion-led edit of video shots as 0%
  motion. `DeliveryPromise.validate_cuts` takes the manifest's `assets`, and `video_compose`
  passes them when planning, verifying and in the final review.
- FilmCraft composition plans keep kept footage audio on A1 and place the mix, narration,
  music and sound effects on A2 and below. Before, the added audio went on A1 as well and
  overwrote the footage's own sound, such as speech generated with the picture.
- The final review finds a caption file named relative to the project
  (`assets/subtitles.srt`) and no longer reports burned-in captions as missing.
- The final review's silent-downgrade check (a motion-led promise delivered with under 50%
  motion) never fired: it read a `type` field that delivery promises do not have. It now reads
  `promise_type`.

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

[Unreleased]: https://github.com/devsolux/storytold-video-studio/compare/v1.6.0...HEAD
[1.6.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.6.0
[1.5.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.5.0
[1.4.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.4.0
[1.3.1]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.3.1
[1.3.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.3.0
[1.2.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.2.0
[1.1.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.1.0
[1.0.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.0.0
