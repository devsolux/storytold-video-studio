# storytold-video 1.0.0: engineering report (2026-12-16)

storytold-video is an MCP-first video production system built on Discover → Enhance → Execute.
FilmCraft owns the editable timeline and export. This report describes the system as it stands at
1.0.0: architecture, native app status, adopted Storytold logic, components, safety, tests,
acceptance scenarios with their evidence, and the open decisions.

Writing this report involved no commit, push, publication, installation, registration or model
download, and no change to host configuration.

## 1. Provenance and licenses

| Component | Revision | License |
|---|---|---|
| storytold-video | Current source checkout | [MIT](../LICENSE) |
| devsolux/storytold (native catalog, launch rules, binary identities, app cards, workspace staging) | **v1.6.13**, commit `45a02ec38d2bbe64009db8aa262b6a2efebb07c6` (2026-12-16). A published release; `main` was the same commit on the review date, so no unreleased commits are included. | MIT (text in `NOTICE.md`) |

Release tags are recorded in `config/storytold_release_tags.txt`. The reviewed binaries are only those
listed in `config/signatures.json` at released tags that are ancestors of v1.6.13. Nothing is fetched
or synced at runtime. The update procedure is in `docs/NATIVE_CATALOG.md`
(`scripts/adopt_storytold_catalog.py`, with `--check` for drift).

## 2. Architecture and responsibility boundaries

- The system is agent-first. YAML pipeline manifests and director skills drive the work; Python
  provides tools, deterministic planning, verification and persistence. There is no Python
  orchestrator, gateway, bridge or second planner.
- The AI host owns every MCP connection, and a standalone Python process cannot call host tools.
  Python therefore:
  - plans deterministically, with exact frame and tick math and ordered native calls that use
    `$media`/`$clip` placeholders;
  - validates the inventory the host reports;
  - verifies results.

  The host executes the plan and is the only invocation owner per connection. storytold-video
  never opens a second native session.
- `render_runtime` has one value, `native`, in every artifact schema. `src/storytold_video/native/runtime_policy.require_native`
  enforces it on checkpoint writes: `src/storytold_video/state/checkpoint.write_checkpoint` raises
  `CheckpointValidationError` for any other value. The planner enforces it too: `unsupported_runtime`
  or `runtime_missing` blockers.
- `video_compose` has exactly three operations: `preflight`, `plan` and `verify`. Any other operation
  name is answered with `Unknown operation`.
- The registry API is `discovery_summary()`.
- The ownership table is in `docs/RESPONSIBILITY_MAP.md`.

## 3. Capability coverage

The full table, with evidence, is in `docs/CAPABILITY_MATRIX.md` (34 composition capabilities plus
generation, sources and analysis).

| Status | Rows |
|---|---|
| live-verified (id present in the live `command_list` of FilmCraft 0.20.1) | 13. Rows 1, 12 and 14 were exercised end to end. |
| card-documented, needs live confirmation (SoundCraft, EffectCraft, VectorCraft, LightCraft, AniCraft, colour and keyframe effects) | 14 |
| not available natively (animated word captions, landmark eye retouch, automatic beat sync, synthetic terminal animation, equation animation, 3D fly-through, photoreal 3D render) | 7. Each states an alternative (supplied plates, capture or analysis tools). There is no hidden fallback engine. |

FFmpeg and ffprobe are used only for inspection and verification (`src/storytold_video/review/final_review.py`,
`src/storytold_video/native/filmcraft.ffprobe`).

Generation is either local or goes through host-connected MCP servers:

- `video_selector`, `image_selector` and `tts_selector` rank local tools only. When nothing local
  fits, they return `{"route": "host_mcp", ...}`.
- `comfyui_video` accepts only the local families `wan2.2`, `minimax_h3_local` and `ltx_2.5_local`.
  It refuses any other family and never substitutes another model.
- The transcription tools `azure_stt`, `dashscope_asr` and `mistral_stt` call remote APIs directly,
  but only when explicitly configured (§13).

## 4. Native applications

The catalog (11 apps) lists filmcraft, soundcraft, effectcraft, photocraft, vectorcraft, lightcraft,
anicraft, gridcraft, designcraft, materialcraft and texturecraft.

- **Required:** FilmCraft (timeline, captions, audio placement/gain/ducking, export).
- **Optional, by plan:**
  - SoundCraft: mix delivered as a file.
  - EffectCraft: motion and VFX plates, keying.
  - VectorCraft: diagrams, data cards.
  - PhotoCraft and LightCraft: stills, colour.
  - AniCraft: 2D animation.

  MaterialCraft, TextureCraft, DesignCraft and GridCraft are catalogued with narrow video roles.

Status of this machine on 2026-12-16 from a passive check. No process was launched; connection state
comes from this session.

| App | Installed (by hash) | Reviewed pin | Routable | Blockers |
|---|---|---|---|---|
| FilmCraft | 0.20.1 | 0.21.1 | **yes** | none (older than the pin, but a reviewed release) |
| GridCraft | 0.19.1 | 0.20.0 | yes | none |
| LightCraft | 0.21.1 | 0.23.0 | no | registration lacks `--headless --compact` |
| SoundCraft, EffectCraft, VectorCraft, DesignCraft | reviewed releases | newer pins | no | the root folders `~/craft-work-storytold[/outputs]` do not exist, so the apps refuse to start (CONNECTION_CLOSED) |
| PhotoCraft 0.23.1, MaterialCraft 0.4.1, TextureCraft 0.6.1 | older releases | newer pins | no | the installed version predates the required `--headless`/roots; registration args also missing |
| AniCraft | not registered | — | no | not registered |

The proposed fixes are listed in §13. None was applied.

## 5. Storytold logic adopted (with provenance headers)

| Storytold v1.6.13 | storytold-video | Notes |
|---|---|---|
| `config/apps.json`, `releases.json`, `signatures.json` (hashes only) | `src/storytold_video/resources/native/native_apps.json` | generated, 11 apps, video roles added |
| `storytold_tools/catalog.py` launch rules (ROOTED, ROOTS_SINCE, HEADLESS, HEADLESS_SINCE, WINDOWLESS_THROUGH, version parsing) | `src/storytold_video/native/catalog.py` | ported; version parsing fails closed |
| `doctor.py`/`configuration.py` registration reading | `src/storytold_video/native/registration.py`, `eligibility.py` | ported, passive only (never `claude mcp list`, which can start servers) |
| `workspace.py`, `common.py` staging helpers | `src/storytold_video/native/workspace.py` | ported (read-only staged copies with receipts, no-clobber, symlink refusal) |
| `skills/craft/references/*` | `skills/native/` | generated copies with a provenance header |

Not adopted: the installer, release download, Sigstore verification, plugin/CLI/skill packaging and
private state. storytold-video identifies installed binaries by SHA-256 and never installs.

## 6. Components

**Production system**
- 12 production pipeline manifests (animated explainer, animation, avatar spokesperson, character
  animation, cinematic, clip factory, documentary, hybrid, localization & dub, podcast repurpose,
  screen demo, talking head), plus `framework-smoke`.
- Compose stages require `video_compose`. Each stage declares `native_apps` and
  `host_mcp_capabilities`, which the manifest schema and `src/storytold_video/pipeline_loader.py` validate against
  the catalog and the inventory categories.
- Director skills in `skills/pipelines/`; `skills/INDEX.md` grouped into Production, Generation and
  Post-production; the `native-filmcraft` Layer 3 pack. The ffmpeg packs cover inspection and
  verification only.
- Supporting machinery: checkpoints, decision log, artifact schemas, cost tracker, Backlot.

**Native layer** (`src/storytold_video/native/`): catalog, registration, eligibility, inventory, timeline math,
FilmCraft planner and verifier (`filmcraft.py`), runtime policy, workspace staging. Plus
`src/storytold_video/tools/native/native_app_status.py` and `src/storytold_video/schemas/artifacts/capability_inventory.schema.json`.

**`video_compose`**
- `preflight`: passive status of FilmCraft (and SoundCraft when it owns the mix). Also checks a
  plan's binding to the app identity and command set.
- `plan`: an approved edit becomes `renders/native_composition_plan.json`.
- `verify`: runs the export gates, then writes `final_review` and `render_report`.

**FilmCraft planner.** Nothing in an edit is dropped silently:
- *Applied:* cuts with exact frames and speed; `cuts[].title` title cards; transitions resolved
  live; static `transform` scale/position/crop; animation keyframes; overlays on V2; narration;
  music (`start_seconds`, `source_in_seconds`, `end_seconds`, volume, fades, ducking); sfx; captions;
  `audio.source_audio` (`auto`/`keep`/`mute`), so music never mutes a speaker.
- *Reported in `unapplied`:* styling FilmCraft cannot take (caption styling, `backgroundColor` on
  picture cuts, ducking thresholds, a music bed shorter than the programme).
- *Refused with blockers:* non-primary layers, `music.loop`, source ranges longer than the media,
  missing media, any runtime other than `native`.

**edit_decisions contract**: `version`, `cuts`, `overlays`, `audio` (`narration`, `music`, `sfx`,
`source_audio`), `subtitles`, `transitions`, `renderer_family`, `render_runtime`, `composition_mode`,
`slideshow_risk_score`, `end_tag`, `metadata`. `final_review.checks` covers the technical probe,
visual and audio spot checks, promise preservation (including the runtime-swap check), subtitles and
the transcript comparison.

**Tools.** 54 tools are registered: local inference, source acquisition, analysis, character
planning, `video_compose` and `native_app_status`.
- `tool_registry.discovery_summary()` reports native apps, admitted MCP servers and local tools,
  including `local_setup_offers`.
- When `STORYTOLD_LOCAL_MODEL` is set, `video_selector` passes it as `model_variant`, but never a
  variant that cannot perform the requested operation.

**Persistence and safety**
- `src/storytold_video/state/production_state.py`, `src/storytold_video/state/model_downloads.py` (the gate in `BaseTool`).
- `src/storytold_video/tools/cost_tracker.py`: locked, reloaded, atomic ledger writes.
- Backlot Production panel.
- Test network guard covering sockets and DNS.

## 7. Independent installation and direct native MCP integration

- storytold-video starts and its tests run without the Storytold project, plugin, CLI, skills or
  installer, and without any native app installed. The tests use fake CLIs and fixtures.
- Native routing requires every step of this chain. Unknown at any step blocks:
  1. direct registration (absolute `<app>-cli`, catalog-exact args);
  2. the binary's SHA-256 matches a reviewed release;
  3. the launch policy for that version is met;
  4. the roots exist;
  5. the app is connected in a fresh host inventory;
  6. the required tools and native commands are present live.
- Connection preference is reporting only:
  1. reuse an eligible connection;
  2. otherwise show the exact registration command for approval;
  3. otherwise recommend installing the reviewed release.

  Indirect registrations are excluded from native routing and left untouched.
- Plans are bound to the FilmCraft identity and live command set they were made for. `preflight`
  refuses a plan after an app upgrade, binary change or command-set drift (`plan_binding_changed`),
  and invalidates only that plan.
- **Live end to end** (FilmCraft 0.20.1, 2026-12-16): import → sequence → 3 placements → cross
  dissolve → save → findMissing → export (`wait`) → reopen → inspect → findMissing → render_frame.
  `video_compose verify` returned **verified**. The evidence, and a separate negative case, are in
  `docs/evidence/native-e2e-20261216/`.
- Two FilmCraft behaviours seen live are handled by the planner:
  - FilmCraft does not create folders, so the planner creates them.
  - FilmCraft pads a placement that is longer than its media, so the planner blocks such a placement.

## 8. Intermediaries and enforcement limits

- No third-party launcher, forwarding server, gateway or alternate catalog is required, installed,
  recommended or used. `tests/native/test_no_intermediaries.py` audits manifests, setup and guidance.
- Registration reading parses the hosts' documented MCP config files: Claude Code `~/.claude.json`
  and `.mcp.json` (`mcpServers`), Codex `config.toml` (`mcp_servers`).
  - It keeps only transport, command and args; never env, headers or account data.
  - It never writes these files.
  - The live connection state comes only from the host's inventory.
- **Prompt-level, not enforced in code:**
  - that the host executes plan steps exactly;
  - that it does not call `tts.downloadVoices`/`transcript.downloadModel` without a
    `native_download` approval;
  - that it records receipts verbatim.

  Python cannot intercept host MCP calls. It refuses to plan those download commands and verifies
  results from evidence (files, hashes, reopen, probe).
- Locks use POSIX `fcntl`. On Windows, writes stay atomic but are not serialized.

## 9. Local inference, downloads and configuration

- `STORYTOLD_LOCAL_ENABLED` enables local video generation and `STORYTOLD_LOCAL_MODEL` picks the
  model variant. There is no separate download setting.
- Every tool's `execute()` passes `src/storytold_video/state/model_downloads.gate` first.
  - If the required weights are not in the local cache, the tool returns
    `model_download_authorization_required` and downloads nothing.
  - The exception is a recorded user `model_download` approval covering the tool.
    `allow_model_download` works only outside a project.
  - Unavailable tools still report their own install instructions.
- SadTalker (`talking_head`) and Wav2Lip (`lip_sync`) run their own checkouts, whose face detectors
  fetch weights on first use. The gate checks those files too. `qwen_image_21` loads with
  `local_files_only` and cannot download.
- Discovery, preflight, planning and tests never download. Tests block sockets and DNS unless
  `STORYTOLD_VIDEO_ALLOW_NETWORK` is set for an explicitly marked live test.
- FilmCraft model downloads need a separate `native_download` approval, and plans never contain them.
- Other settings: `STORYTOLD_VIDEO_WORKSPACE` (the writable workspace: `.env`, `projects/`,
  `music_library/`, `styles/custom/`; defaults to the checkout, and for an installed wheel to
  `~/storytold/video` in the home folder on every OS),
  `STORYTOLD_VIDEO_PROJECTS_DIR` (project root; defaults to `projects/` in the workspace, or to
  `~/storytold/projects` with the default workspace), `STORYTOLD_VIDEO_ASSET_CACHE`,
  `STORYTOLD_VIDEO_ASSET_CACHE_DIR` and `STORYTOLD_VIDEO_ASSET_CACHE_MAX_GB` (opt-in asset cache),
  `STORYTOLD_VIDEO_CACHE_DIR` and `STORYTOLD_VIDEO_CACHE_MAX_GB` (downloaded-clip cache). Caches live
  under `~/.storytold-video/`. Stock-source requests identify themselves as `storytold-video/1.0`.

## 10. Persistent production state and Backlot

`src/storytold_video/state/production_state.py` keeps its state in `projects/<id>/state/production_state.json`, with locked,
atomic writes. It records:
- tasks with dependencies (acyclic) and single-owner attempts;
- `unknown` outcomes, which block retries until they are reconciled from evidence;
- crash recovery: `recover_interrupted` sets a task to `unknown` and holds its budget reservation;
- user-only approvals;
- asset revisions, which invalidate only the approvals scoped to that asset and the tasks downstream
  of it (`reapprove` re-links them);
- capability re-checks after inventory changes (`reconsider`, unfinished tasks only).

The cost ledger stays authoritative for money, and tasks reference its entries. Backlot's Production
panel shows tasks, blockers, approvals and the native verification; it was checked in a browser
against a scratch project.

## 11. Tests

Full suite on 2026-12-16 (Python 3.11, `python -m pytest -q`): **1501 passed, 8 skipped, 0 failed,
0 xfailed**. The skips: optional packages missing in the test environment (playwright 1, bs4 4), the live paid-API test (needs `STORYTOLD_VIDEO_ALLOW_NETWORK=1`), a missing golden scenario file, and framework-smoke having no compose stage. The catalog
drift check (`scripts/adopt_storytold_catalog.py --check`) passes against the reviewed Storytold
release.

These are results from the reviewed snapshot. For the current interpreter and
extras matrix, see `make ci-matrix` and `make ci-extras` ([local checks](../CONTRIBUTING.md#local-checks)).

Kinds of evidence:
- Mocked/unit and contract tests: everything under `tests/` (fixtures, fake CLIs, fake transports).
- Native smoke and end to end: one live FilmCraft run (§7), executed by the host, not by the test
  suite.
- Full production test (real generation, long-form): **not run**.

## 12. Acceptance scenarios

| Scenario | Status | Evidence |
|---|---|---|
| Autonomous 45 s TikTok from an image | partially verified: planning pieces tested (sequence profiles, clip counts, plan/verify); no generation run | `tests/native/test_timeline_inventory.py`, `test_filmcraft_plan_verify.py` |
| Collaborative 30 min film | partially verified: state machinery tested (dependencies, uploads as assets, approvals, revisions, resume); clip count derived from limits, not fixed | `test_acceptance_state.py`, `test_clip_count_comes_from_limits_not_a_fixed_number` |
| Suitable generative MCP available | verified (contract): admitted by policy; no direct generation path in Python | `test_policy_*`, `test_no_remote_generation_tools_are_registered` |
| MCP missing, local enabled, model cached | verified (mock): cached weights need no approval | `test_uncached_weights_need_approval_cached_do_not` |
| Local video disabled/unset | verified: tool reports the enablement path, no download | `test_wan_video::test_unavailable_tool_reports_install_instructions` |
| Missing model, download not authorized | verified | `test_project_calls_need_a_recorded_user_approval`, `test_gate_runs_before_any_tool_executes` |
| Missing model, authorized download | gate verified; an actual download **not run** (no authorization for large downloads) | same |
| Other local modality | verified: image diffusion uses its own readiness, not the video flag | `tests/tools/test_local_diffusion*` |
| Unknown local model family | verified: refused, never substituted | `test_unknown_comfyui_families_are_refused_not_substituted` |
| no-paid / local-only / offline | verified (contract) | `test_policy_unknown_cost_is_not_free_and_constraints_are_distinct` |
| Missing ArtCraft operation | verified: `required_command_missing` blocker | `test_connected_native_app_with_live_commands_is_eligible` |
| Composition capability coverage | audited: 34-row matrix; 7 rows not available natively, each with an alternative | `docs/CAPABILITY_MATRIX.md` |
| Storytold provenance | verified, drift-checked | `test_catalog_records_reviewed_release_and_single_source`, `test_adopted_catalog_has_not_drifted_from_reviewed_release` |
| Native version/launch incompatibility | verified | `test_unreviewed_and_unsupported_versions_block`, `test_launch_rules_match_storytold` |
| Export with missing media | verified by a unit test and a synthetic offline-media placeholder added to the recorded receipts | `test_offline_media_placeholder_export_is_a_failure` and [archived verification](evidence/native-e2e-20261216/NEGATIVE_OFFLINE_MEDIA_VERIFICATION.json) |
| Native model asset download | verified for plans; host compliance is prompt-level | `test_plans_never_download_models_inside_filmcraft` |
| Existing direct connection | verified: reused, nothing re-registered | `test_discovery_is_passive_and_leaves_host_config_unchanged` |
| Existing indirect connection | verified: excluded, unchanged, direct registration proposed | `test_indirect_only_app_is_excluded_and_fix_is_a_proposal` |
| Independent startup | verified | the whole suite runs without the companion project |
| Revised character or voice | verified | `test_revised_voice_invalidates_only_dependent_approvals_and_tasks` |
| Ambiguous billable timeout | verified | `test_unknown_outcome_must_be_reconciled_from_evidence`, `test_crash_after_submission_*` |
| MCP connection changes | verified | `test_connection_changes_reconsider_only_unfinished_tasks` |
| Native schema/version/session changes | verified | `test_plan_binding_detects_app_and_command_changes`, `test_preflight_refuses_a_plan_made_against_another_filmcraft` |
| Crash after submission | verified | `test_crash_after_submission_becomes_unknown_and_keeps_the_reservation` |
| Unrelated desktop project open | design-level: headless/windowless launch rules and staged copies enforced; no live test with an open desktop project | `test_launch_rules_match_storytold`, `test_stage_copies_read_only_and_proves_originals_unchanged` |
| Concurrent tasks with budget | verified in `cap` mode; in the default `warn` mode the limit is advisory, as configured in `src/storytold_video/resources/config.yaml` | `test_concurrent_trackers_enforce_the_aggregate_limit` |
| Non-native runtime in an artifact | verified: refused on checkpoint write and at plan, nothing planned | `test_only_the_native_runtime_is_accepted`, `test_plan_operation_refuses_a_non_native_edit`, `test_non_native_or_missing_runtime_never_plans` |
| Host-side runtime enforcement | documented (§8); fails closed where checks exist | — |

## 13. Open issues and decisions (proposals only, not executed)

1. Create the native work roots `~/craft-work-storytold` and `~/craft-work-storytold/outputs` so the
   rooted apps (SoundCraft, EffectCraft, VectorCraft, DesignCraft, …) can start.
2. Re-register LightCraft (and PhotoCraft after upgrading) with the catalog launch command. The exact
   commands come from `native_app_status`.
3. Upgrade PhotoCraft, MaterialCraft and TextureCraft to their reviewed releases, because the current
   builds predate required flags. Optionally upgrade FilmCraft 0.20.1 → 0.21.1 (the reviewed pin).
4. Register AniCraft if 2D animation is wanted (capability matrix rows 4, 6, 7).
5. Decide on the direct-remote transcription tools (`azure_stt`, `dashscope_asr`, `mistral_stt`):
   keep them as explicitly configured remote analysis, or remove them in favour of the host MCP
   `transcription` category and the local `transcriber`.
6. `src/storytold_video/resources/config.yaml` budget `mode: warn` makes the aggregate limit advisory; `cap` enforces it.
7. Confirm the card-documented rows live (SoundCraft, EffectCraft, VectorCraft, LightCraft, AniCraft)
   once their connections work, and record each `command_list` in the inventory.
8. Confirmed bug, not fixed: for image-to-video, `generate_local_video` in `src/storytold_video/tools/video/_shared.py`
   picks `hf_i2v_id`, which no variant defines.
   - Effect: `cogvideo-5b`, `hunyuan-1.5` and `ltx2-local` image-to-video load the text-to-video
     checkpoint and pipeline class (e.g. `THUDM/CogVideoX-5b` with `CogVideoXPipeline`). The mocked
     tests cannot see this.
   - Fixing it needs the correct image-to-video repositories and pipeline classes confirmed against
     real weights, which is a model download.
   - Until then, treat those variants as text-to-video only.
9. Smaller items:
   - `src/storytold_video/resources/config.yaml` `checkpoint.storage_dir: pipeline` does not match where checkpoints are written.
   - Delivery-promise motion detection works by file extension.
   - `character_animation_reviewer` accepts `review_level: browser` / `browser_preview_checked`,
     which no current preview step produces.
10. Confirm the edit_decisions fields `cuts[].title`, `audio.source_audio` and
    `audio.music.start_seconds` / `source_in_seconds` / `end_seconds` / `loop` (`loop` is refused).

## 14. Self-check

- One pipeline and one production state; no extra planner, gateway or bridge: yes.
- Native capabilities verified from registration, hash, launch rules, roots and live inventory: yes.
- Eligible direct native connections and external generative MCP tools reused: yes (reporting).
- No third-party intermediary or alternate catalog, and the companion project is not required: yes
  (tested).
- Storytold logic adopted from the reviewed release with provenance and launch safety: yes.
- Every composition capability audited, with no hidden render path: yes. 34 rows; `render_runtime`
  is only `native`.
- FilmCraft owns the final timeline, and the audio owner is explicit per plan: yes.
- No direct remote generation bypass: yes, apart from the three explicitly configured remote
  transcription tools (§13.5).
- Local model configuration has no duplicate setting and no unauthorized download: yes.
- Constraints and revision approvals enforced where code can enforce them: yes; host-side limits are
  in §8.
- Exact timeline math and recoverable artifacts: yes.
- Documentation matches the implementation with no invented evidence. The stored verification in
  `docs/evidence/native-e2e-20261216/` was produced from the real export and receipts; the negative
  case is stored separately.
