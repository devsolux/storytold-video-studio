# Responsibility map

Who owns what in storytold-video. One owner per responsibility; no gateway, bridge, second planner,
second registry or second dashboard.

| Responsibility | Owner | Not owned by |
|---|---|---|
| MCP connections, tool invocation, user conversation and approvals | **AI host** (single invocation owner per connection) | Python (cannot call host MCP tools) |
| Creative decisions, stage order, review | agent following `docs/AGENT_GUIDE.md`, `src/storytold_video/resources/pipelines/`, `skills/` | Python |
| Editable timeline, cuts, transitions, titles, captions, audio placement/gain/ducking, export | **FilmCraft** (native, direct connection; `render_runtime` is always `native`) | Python (plans and verifies only); FFmpeg (inspection and verification only) |
| Audio mix when the plan says so (multitrack, loudness, cleanup) | **SoundCraft** → hands a mix file to FilmCraft | FilmCraft (then only places the file) |
| Motion graphics / VFX plates, 2D animation, vector graphics and diagrams, stills and colour | **EffectCraft**, **AniCraft**, **VectorCraft**, **PhotoCraft**, **LightCraft** (cards in `skills/native/apps/`) → files | FilmCraft (places the files) |
| Remote generation (video, image, voice, music, sfx, avatar, upscale, 3D) | host-connected **MCP servers** admitted by policy | Python tools (local only; selectors return `route: host_mcp`) |
| Choosing a hosted route (platform priority, eligibility from plan, quote, capacity and budget evidence) | **AI host** following `skills/meta/hosted-route-selection.md`; labels and order from `src/storytold_video/native/hosted_routing.py` | local selectors (they never rank vendors); the `host_mcp` route (it never names a server) |
| Hosted video model choice (three numbered options, whole-job prices, measured quality, the user's pick) | **AI host** gathers evidence and talks to the user; `src/storytold_video/native/hosted_video_choice.py` validates, prices, numbers and renders; the list and pick persist in `production_state.py` | the host's own ranking or prices; `decide(...).order` |
| Local inference, source acquisition, analysis | local `src/storytold_video/tools/` | — |
| Native catalog, launch rules, binary identity | `src/storytold_video/resources/native/native_apps.json` + `src/storytold_video/native/catalog.py` (adopted from Storytold v1.6.14) | runtime fetches, other catalogs or launchers |
| Native eligibility (registration → identity → launch rules → roots → connection → commands) | `src/storytold_video/native/eligibility.py`, `native_app_status` | — |
| Exact timing and native call plan; export verification gates | `src/storytold_video/native/filmcraft.py` via `video_compose` | the host's judgment of quality (stays with host/user) |
| Durable tasks, attempts, unknown-outcome reconciliation, approvals, assets/revisions | `src/storytold_video/state/production_state.py` | — |
| Money ledger (estimates, reservations, reconciliation) | `src/storytold_video/tools/cost_tracker.py` (`cost_log.json`) | production state only references entry ids |
| Checkpoints, decision log | `src/storytold_video/state/checkpoint.py` | — |
| Model download authorization | `src/storytold_video/state/model_downloads.py` gate in every tool `execute()` | discovery, preflight, planning, tests (never download) |
| Live view | Backlot (`src/storytold_video/backlot/state.py` reads the files above) | — |

## Capability matrix

The [capability matrix](CAPABILITY_MATRIX.md) records each production capability,
its owner and its verification level. See the [provider guide](PROVIDERS.md)
for hosted generation and local tool discovery.

The [FilmCraft 0.20.1 evidence from 2026-12-16](evidence/native-e2e-20261216/README.md)
records these live-verified operations:
`media_import`, `file.newSequence`, `sequence_inspect`, `timeline.place` (video-only and audio-only
placement, sourceIn, duration in ticks), `sequence.applyVideoTransition` (`cross_dissolve`, centred,
12 frames), `file.saveAs`, `media.findMissing`, `file.exportMedia` (`wait: true`, h264/aac,
`offlineMedia: []`), `file.open`, `doc_inspect`, `render_frame`.
