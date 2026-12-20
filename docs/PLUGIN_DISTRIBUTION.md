# Host plugin distribution: contracts, package and evidence

storytold-video ships one host plugin built from this checkout: a skills-only,
explicitly invoked [Agent Plugins](https://agent-plugins.org/specification) 1.0.0 package
that also carries `.claude-plugin/plugin.json` for Claude Code. It exports two workflows:
**Reel**, which makes or continues a production, and **Backlot**. Install steps per host are in the README
([Installation](../README.md#installation)); this page records the contracts they rest on,
what the package contains and how far each host has been verified.

Evidence was gathered on 2026-12-17 on macOS 27.2.1 (arm64). Each host is claimed only
to the level its evidence reaches (see [Evidence](#evidence)).

## Baseline

| | Value | Source |
|---|---|---|
| Name | `storytold-video` | `pyproject.toml` `[project] name` |
| Version | `1.0.0` | `src/storytold_video/__init__.py` `__version__` |
| License | `MIT` (SPDX), with `LICENSE` and `NOTICE.md` shipped | `pyproject.toml` `[project] license` |
| Repository | `https://github.com/devsolux/storytold-video-studio` | `git remote get-url origin` of this checkout |
| Publisher | Devsolux | `LICENSE` copyright holder, owner of the repository |

The upstream Storytold repository named in `NOTICE.md` is attribution for adopted
catalog code, not the distribution URL. Package metadata that is not identity (description,
keywords, author, homepage) lives in `plugin/plugin.toml`.

### Workspace entry points (kept)

`AGENTS.md` is the shared entry point; every file below points at `docs/AGENT_GUIDE.md` and
keeps working from a checkout. None is retired: the plugin route has not been demonstrated
in an installed host yet.

| Host | Entry point | Canonical source | Invocation | Needs |
|---|---|---|---|---|
| Claude Code | `CLAUDE.md`, `.claude/commands/backlot.md`, `reel.md`, `animated-drawing.md`; `.claude/skills/` (Layer 3 copies) | `docs/AGENT_GUIDE.md`; `.agents/skills/` | `/backlot [project-id]`, `/reel <request>`, `/animated-drawing [drawing] [motion]` | the checkout (repo-relative paths) |
| Codex CLI | `AGENTS.md`; `.codex/prompts/backlot.md`, `animated-drawing.md` | same | `/backlot`, `/animated-drawing` after copying the prompts to `~/.codex/prompts/` by hand (`.codex/prompts/README.md`) | the checkout |
| GitHub Copilot CLI, VS Code with Copilot | `AGENTS.md` | same | automatic project instructions | the checkout |
| Cursor | `.cursor/rules/storytold-video.mdc` (`alwaysApply`), `.cursor/commands/backlot.md`, `animated-drawing.md` | same | `/backlot`, `/animated-drawing` | the checkout |
| Windsurf | `.windsurfrules` | same | automatic | the checkout |

The Backlot commands run `python -m backlot open [project-id]`: the checkout shim, which
works only from the checkout. The packaged skill uses the installed entry points instead
(`storytold-backlot`, or `python -m storytold_video.backlot`).

### Workflows

| Workflow | Status in the plugin | Why |
|---|---|---|
| Reel | **Shipped** (`skills/reel`) | The skill runs `storytold-video paths` and follows the agent guide, the skills and the Layer 3 packs that the wheel carries ([The instruction library](#the-instruction-library-in-the-wheel)), with projects in the workspace. It needs no checkout. What a production can use still depends on the host: native composition needs the host's own FilmCraft registration (below), so it runs only on Claude Code and Codex; hosted and local tools run wherever the package runs. |
| Backlot | **Shipped** (`skills/backlot`) | A Python CLI with no native app, model or network: verifiable end to end from an installed package. |
| Animated drawing | Not claimed | `skills/creative/animated-drawing.md` depends on the checkout's Layer 2 library (`skills/creative/animation-pipeline.md`, `skills/native/filmcraft-composition.md`), on `image_selector` and production-state approvals, and on Meta AnimatedDrawings plus Docker and about 670 MB of models. Its resource closure and approval gates have not been proven from a plugin cache. |

### Native registration

`src/storytold_video/native/registration.py` reads Claude Code JSON and Codex TOML
registrations only, and `src/storytold_video/native/eligibility.py` combines them with the
reviewed binary hash and the live host inventory. Native composition is therefore possible
only on Claude Code and Codex, and only from a checkout or installed package with the
workspace. The plugin adds no registration, MCP declaration or launcher, so it changes
nothing here, and no other host's native route is claimed. Adding one needs a passive
parser for that host's documented configuration, tested with synthetic files, and a live
`command_list` from a directly launched, reviewed FilmCraft.

### Skill sources

`.agents/skills/` is the canonical Layer 3 location (`skills/INDEX.md`). `.claude/skills/`
holds copies of 16 of its packs for Claude Code's project-skill discovery. The copies were
identical except `d3-viz/SKILL.md`, whose `.claude` copy named `chart-template.js` and
`interactive-template.js` while both folders ship only `.jsx` templates. The `.claude` copy
now matches `.agents/skills/d3-viz` and `tests/contracts/test_skill_pack_mirrors.py`
keeps every same-named pack identical. No Layer 3 pack is exported in this release.

## Contract register

Retrieved 2026-12-17 from first-party documentation and release pages. "Summary" marks
facts read from a summarized part of a long page rather than verbatim text.

### Agent Plugins and Agent Skills

| Item | Contract |
|---|---|
| Spec | [agent-plugins.org/specification](https://agent-plugins.org/specification) publishes 1.1.0. Schemas: [1.0.0](https://agent-plugins.org/schemas/1.0.0/plugin.schema.json) (SHA-256 `0a4aad95…3ab883`, vendored), [1.1.0](https://agent-plugins.org/schemas/1.1.0/plugin.schema.json) (`58edf739…70968e3`). |
| Manifest | Root `plugin.json`. Required: `$schema` (exact canonical id) and `name` (1-64 of `a-z 0-9 . -`, alphanumeric ends, no `--` or `..`). 1.0.0 fields: `version`, `description`, `author`, `homepage`, `repository`, `license`, `keywords`, `extensions` (reverse-DNS keys). 1.1.0 adds `displayName`, `privacyPolicyUrl`, `termsOfServiceUrl` and portable `hooks.json`. |
| Components | `skills/<name>/SKILL.md`, root `mcp.json`, `hooks.json` (1.1.0), per-host `com.example.client/` namespace folders, `assets/` for icons. |
| Skills | [agentskills.io/specification](https://agentskills.io/specification): `name` (lowercase, matches the folder), `description` (1-1024), optional `license`, `compatibility` (≤500), `metadata` (string map), `allowed-tools` (experimental). Resources by relative path from the skill root; `SKILL.md` under 500 lines. |
| Choice | **1.0.0.** It is the newest version every portable target documents: Codex's examples use it, VS Code documents only 1.0.0, Antigravity states a CLI minimum (1.5.9) only for 1.0.0, and Copilot CLI accepts 1.0.0 and 1.1.0. The package needs nothing 1.1.0 adds. |

### Per host

| | Claude Code | Codex CLI | GitHub Copilot CLI | Antigravity CLI | VS Code with GitHub Copilot |
|---|---|---|---|---|---|
| Target release | 2.1.282, installed here | rust-v0.178.0 (latest stable, 2026-12-15, commit `1009efd5`); not installed | 1.0.128 (latest, 2026-12-16, adds Agent Plugins 1.1); not installed | Agent Plugins 1.0.0 from CLI 1.5.9 (summary); not installed | VS Code 1.151.0 with built-in Copilot Chat 0.79.0, installed here |
| Manifest and precedence | `.claude-plugin/plugin.json` only (root `plugin.json` is not read); `name` required; unknown keys stripped; manifest version pins the cached copy | root `plugin.json` with the 1.0.0 `$schema`; `extensions.com.openai` replaces the `.codex-plugin/plugin.json` overlay | root Agent Plugins manifest wins over `.plugin/` and `.claude-plugin/`; 1.0.0 or 1.1.0; unsupported versions rejected | `.antigravity-plugin/plugin.json` wins over root `plugin.json`; native names are kebab-case only | root `plugin.json` with the canonical `$schema` uses Agent Plugins semantics; precedence against `.claude-plugin/` not stated |
| Skills | `skills/<name>/SKILL.md`, invoked as `/storytold-video:backlot`; `disable-model-invocation`, `argument-hint`; unplaced arguments appended as `ARGUMENTS: <value>` | `skills/<name>/SKILL.md`; explicit `$skill` mention; `agents/openai.yaml` `policy.allow_implicit_invocation: false` (summary); plugin namespacing not documented | `skills/<name>/SKILL.md`, first found wins by name; project skills beat plugin skills; slash naming not documented | `skills/<name>/SKILL.md`, `/<skill-name>`; `disable-model-invocation` listed | `/<skill-name>`; `disable-model-invocation`, `user-invocable`; resources by relative path |
| Install source | `--plugin-dir <folder or .zip>` (session only, repeatable); marketplace `.claude-plugin/marketplace.json` with relative, git, url, npm or HTTPS-zip sources | marketplace `.agents/plugins/marketplace.json`; `codex plugin marketplace add <owner/repo, git URL or local root>`; entries need `policy.installation`, `policy.authentication`, `category` | `copilot plugin install NAME@MARKETPLACE` or a path (direct installs deprecated); `copilot --plugin-dir` for development | `agy plugin install <folder, name@marketplace or GitHub URL>` | Chat: Install Plugin from Source (Git URL or local folder); `chat.plugins.enabled` |
| Cache | `~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/` (copied); `--plugin-dir` and local-path marketplaces load in place | `~/.codex/plugins/cache/...` (stated for the desktop app); enablement in `~/.codex/config.toml` `[plugins."<plugin>@<marketplace>"]` | `~/.copilot/installed-plugins/<marketplace>/<plugin>` | `~/.gemini/config/plugins/<plugin>/` | reads `~/.copilot/installed-plugins/`; own cache not documented |
| Validator | `claude plugin validate [--strict] [--json] <path>`, exit 0/1/2 | none documented | none documented (`plugin list` does not validate) | `agy plugin validate [--strict] [--json] <path>` | none documented |
| Update and removal | `claude plugin update`, `uninstall` (`--keep-data`), `marketplace update/remove` | `codex plugin marketplace upgrade/remove`; `codex plugin remove`; enable in the TUI `/plugins` | `copilot plugin update/uninstall/enable/disable` | `agy plugin enable/disable/uninstall` | Chat: Update Plugins; Plugins view |
| Sources | [manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference), [marketplaces](https://code.claude.com/docs/en/plugins/create-marketplace), [skills](https://code.claude.com/docs/en/skills), [CLI reference](https://code.claude.com/docs/en/plugins/cli-reference) | [packaging](https://developers.openai.com/plugins/build/plugins), [skills](https://developers.openai.com/plugins/build/skills), [CLI commands](https://learn.chatgpt.com/docs/developer-commands?surface=cli), [releases](https://github.com/openai/codex/releases) | [plugin reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference), [MCP setup](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers), [releases](https://github.com/github/copilot-cli/releases) | [build plugins](https://antigravity.google/docs/build-plugins/), [install](https://antigravity.google/docs/plugins/?tab=cli) | [plugin reference](https://code.visualstudio.com/docs/agents/reference/agent-plugin-reference), [agent plugins](https://code.visualstudio.com/docs/agent-customization/agent-plugins), [MCP](https://code.visualstudio.com/docs/agent-customization/mcp-servers) |

**Cursor and Windsurf.** The documentation entries used so far now redirect to other
products: `https://cursor.com/docs/context/rules` answers 308 to
`https://docs.grok.com/build/agents-window/rules`, and
`https://docs.windsurf.com/windsurf/cascade/agents-md` answers 308 to
`https://docs.devin.ai/desktop/cascade/agents-md`. Neither product is installed here, so
no release could be checked for which of `.cursor/rules/*.mdc`, `.cursor/commands/*.md`,
`.windsurfrules` or `AGENTS.md` it reads. The files stay as checkout entry points and no
plugin or replacement format is offered.

## The package

`make dist` builds `dist/storytold-video-<version>-plugin.zip` with the plugin root at the
archive root (Claude Code accepts the root at the top or one folder down):

| Package path | Source | Notes |
|---|---|---|
| `plugin.json` | generated | Agent Plugins 1.0.0; checked against the vendored schema |
| `.claude-plugin/plugin.json` | generated | the same fields without `$schema` |
| `skills/reel/SKILL.md` | `plugin/skills/reel/SKILL.md` | locate the installed copy, read its guide, translate checkout paths and commands |
| `skills/reel/agents/openai.yaml` | `plugin/skills/reel/agents/openai.yaml` | Codex: explicit invocation only |
| `skills/backlot/SKILL.md` | `plugin/skills/backlot/SKILL.md` | frontmatter, argument, approval rules |
| `skills/backlot/agents/openai.yaml` | `plugin/skills/backlot/agents/openai.yaml` | Codex: explicit invocation only |
| `LICENSE`, `NOTICE.md` | the checkout root | |

`plugin/plugin.toml` is the allowlist; nothing else enters the package. The build refuses:
paths outside the allowlisted layout, traversal, absolute paths, symlinks, files that
differ only in case, credentials (file names and common key formats), a skill resource or
checkout path that does not ship, frontmatter beyond the allowed fields (including
`allowed-tools`), a skill that is not explicit-only, any manifest field beyond identity
and description (no `extensions`, MCP servers, hooks or component paths), duplicate JSON
keys, a changed vendored schema, and every host auto-load location: `mcp.json`,
`.mcp.json`, `hooks.json`, `hooks/`, `commands/`, root `agents/`, `bin/`, settings files,
`AGENTS.md`, `CLAUDE.md`, `.codex-plugin/`, `.antigravity-plugin/`, `.plugin/`, `.github/`
and any reverse-DNS namespace folder. The host keeps sole ownership of MCP connections,
authentication, permissions, native registration and lifecycle.

The ZIP is reproducible: sorted entries, timestamps fixed at 1980-01-01, mode 0644, no
folder entries, deflate level 9. It is verified from a fresh extraction before it replaces
an earlier build. `make dist` also writes `dist/marketplace/`: the extracted package under
`plugins/storytold-video/` with a Claude Code catalog (`.claude-plugin/marketplace.json`)
and a Codex catalog (`.agents/plugins/marketplace.json`), both named
`storytold-video-local` and checked to resolve to that exact plugin. Claude Code loads a
local-path marketplace in place, so keep `dist/marketplace/` while a plugin installed from
it is in use (`make clean` removes it).

The skills need the storytold-video Python package (Python 3.11 or newer) installed
separately: `uv tool install` from a release tag, a wheel from `make build`, or `make setup`
in a checkout. Reel needs a package that provides the `storytold-video` command (1.3.0 or
later); 1.2.0 and earlier provide only `storytold-backlot`. The wheel and the plugin are separate artifacts.
Projects live in the workspace (`STORYTOLD_VIDEO_WORKSPACE`, the checkout, or
`~/storytold-video` with projects in `~/storytold-video/projects`;
`STORYTOLD_VIDEO_PROJECTS_DIR` overrides the projects folder).

### The instruction library in the wheel

A production follows `docs/AGENT_GUIDE.md`, the docs it cites, the skill library
(`skills/`) and the Layer 3 packs (`.agents/skills/`). They name one another by checkout
path, so they ship together, in the Python package rather than the plugin: the plugin build
refuses a skill that cites a checkout path it does not carry, and the package is what
already ships the pipeline manifests, schemas and tools those files describe, at the same
version.

`setup.py` adds one build step to the otherwise declarative `pyproject.toml`: `build_py`
copies the files `[tool.storytold-video.library]` selects into the wheel under
`storytold_video/library/`, at their checkout paths. The selection is the guide, the docs
it cites (`ARCHITECTURE.md`, `CAPABILITY_MATRIX.md`, `NATIVE_CATALOG.md`,
`PROJECT_CONTEXT.md`, `PROVIDERS.md`, `RESPONSIBILITY_MAP.md`), all of `skills/` and
`.agents/skills/` except `storytold-release-sync` (maintenance of this repository);
dotfiles, caches and bytecode are skipped and a symbolic link is refused. Only repository
content ships: in a git checkout, files git ignores (local notes, logs, keys) are left out,
and a file whose name or content looks like a credential stops the build, by the plugin
build's rules. The sdist lists the same files, so a wheel built from it, or by
`uv tool install` from a git tag, is complete. An editable install copies nothing: the
checkout is its own library. `make verify-package` builds the wheel as a release does,
installs it in a clean virtualenv and checks that `storytold-video paths` finds every
library file, byte for byte, and that `storytold-video python` runs that virtualenv.

`storytold-video paths` prints, as JSON, the library and guide, the package, workspace and
projects folders, the interpreter, and `guide_paths`: where each checkout path the guide
names (`docs/`, `skills/`, `.agents/skills/`, `src/storytold_video/`, `projects/`,
`music_library/`, `styles/custom/`) is in this copy. `storytold-video python ...` runs the
guide's `python` commands with that interpreter, so `python -c "from storytold_video..."`
works from any folder with a uv tool install. Inside a checkout every path maps to the
checkout. The guide's "Running From an Installed Copy" section says the same for agents.

### Release

`make release-bundle [TAG=v<version>]` refuses an unclean git revision or a tag that does
not match the version (or that points elsewhere), runs `make lint`, `make format-check` and
`make test`, runs `make dist`, checks that the dist ZIP is byte-identical to a fresh build
of `HEAD`, checks that the committed Claude Code catalog installs exactly that ZIP (below),
then stages and moves `dist/release/<version>/` into place:

- `storytold-video-<version>-plugin.zip`
- `storytold-video-<version>-marketplace.zip`: the folder `make dist` writes to
  `dist/marketplace/` (both catalogs and the extracted plugin), built just as reproducibly and
  verified from a fresh extraction, which refuses any entry outside that layout and any
  catalog other than the one `make dist` writes; Codex installs a release from it
- `release.json`: name, version, source repository, revision and commit time, both ZIPs'
  SHA-256, size and file inventory (path, SHA-256, size, mode), and the routes below
- `SHA256SUMS` for both ZIPs and `release.json`

A repeat with identical bytes succeeds and changes nothing; a bundle with different bytes
for the same version is never overwritten; a failed run leaves no partial bundle.
`make clean` and `make clean-all` keep `dist/release/`. To check a bundle and tie it to its
source:

```bash
cd dist/release/1.0.0 && shasum -a 256 -c SHA256SUMS
git log -1 --oneline "$(python3 -c 'import json; print(json.load(open("release.json"))["source"]["revision"])')"
```

**The Claude Code catalog of releases** is `.claude-plugin/marketplace.json` at the checkout
root, named `storytold-video-releases`, so `claude plugin marketplace add
devsolux/storytold-video-studio` finds it. Its one entry installs
`https://github.com/devsolux/storytold-video-studio/releases/download/v<version>/storytold-video-<version>-plugin.zip`
through an `archive` source with that ZIP's `sha256`. `make release-catalog` runs `make dist`
and writes it; it is committed with each version bump, because the ZIP does not contain it and
so does not change with it. Between pushing that commit and publishing the release, the
catalog on `main` points at a ZIP GitHub does not serve yet, so `make release` follows the
push. The catalog is not a release asset: Claude Code treats every `github.com` URL given to
`claude plugin marketplace add` as a git repository and tries to clone it, so a catalog
uploaded to a release could not be added by URL. Codex documents neither URL catalogs nor
archive sources, so it installs a release from the marketplace ZIP.

`make release [TAG=v<version>]` runs `make release-bundle` and then publishes that bundle
as the GitHub release `v<version>` of the repository `plugin/plugin.toml` names, with the
GitHub CLI (`gh`, signed in). It refuses a bundle built from another revision, a `HEAD` that
is not on `origin/main` yet, an `origin` that is not that repository, a `CHANGELOG.md`
without a dated `## [<version>] - YYYY-MM-DD` section, and a `v<version>` tag that points
elsewhere locally or on `origin`. It then creates the annotated tag at `HEAD` if needed,
pushes it (the pre-push hooks run), creates the release with `--verify-tag`, titled
`storytold-video <version>`, with the changelog section as notes and the bundle's files as
assets, and downloads the assets again to compare them with the bundle. A repeat finds the
same files and changes nothing; a published release with other files, or a draft, is refused
and left alone. A fix ships as a new version: published tags and assets are never replaced.
No GitHub Actions workflow publishes; the release runs on this machine.

## Evidence

Results on macOS 27.2.1 arm64, 2026-12-17. *not run* = needs authorization or a host that
is not installed here; *blocked* = no documented way to check.

| Host | Release and platform | Route and package source | Workflows | Contract checked | Artifact validated | Host validator run | Installed | Loaded | Behavior verified |
|---|---|---|---|---|---|---|---|---|---|
| Claude Code | 2.1.282, macOS arm64 | `.claude-plugin/plugin.json`; `--plugin-dir` on the ZIP or `dist/marketplace`; installed through the release catalog (`devsolux/storytold-video-studio`) | backlot, reel | yes | yes | **yes**: `claude plugin validate --strict` passed for the plugin and the marketplace (isolated `HOME` and plugin cache) | **yes**: 1.6.0 through the release catalog (`claude plugin update`), user scope, replacing 1.5.0, 1.4.0, 1.3.1, 1.3.0, 1.2.0 and 1.1.0 from the same catalog, which replaced 1.0.0 installed from the `v1.0.0` release ZIP through a local marketplace; `claude plugin list` shows it enabled, and its plugin cache matches the published ZIP | **yes**: a new session's init lists the plugin (1.6.0, from Claude Code's plugin cache), `/storytold-video:reel` and `/storytold-video:backlot`; `claude plugin details` lists the `backlot` and `reel` skills | not run in the host: the headless check reads a new session's init and stops before the model; the skills' commands verified from an extracted plugin cache (below), and `storytold-video` and `storytold-backlot` 1.6.0 installed as a uv tool from the `v1.6.0` tag, where `storytold-video paths` found the guide and, with no setting, the projects in `~/storytold-video/projects` |
| Codex CLI | rust-v0.178.0 (not installed) | root `plugin.json`; `dist/marketplace/.agents/plugins/marketplace.json` | backlot, reel | yes | yes | blocked: no validator documented | not run | not run | not run |
| GitHub Copilot CLI | 1.0.128 (not installed) | root `plugin.json`; `copilot --plugin-dir` on the extracted folder | backlot, reel | yes | yes | blocked: no validator documented | not run | not run | not run |
| Antigravity CLI | not installed (1.0.0 needs 1.5.9+) | root `plugin.json`; `agy plugin install` on the extracted folder | backlot, reel | yes (partly summary) | yes | not run: `agy` is not installed | not run | not run | not run |
| VS Code with GitHub Copilot | 1.151.0 + Copilot Chat 0.79.0, macOS arm64 | root `plugin.json`; Install Plugin from Source (extracted folder) | backlot, reel | yes | yes | blocked: no validator documented | not run | not run | not run |
| Cursor and Windsurf | not installed | workspace only: `.cursor/`, `.windsurfrules`, `AGENTS.md` | backlot, animated-drawing (workspace) | blocked: documentation redirects to other products | n/a | blocked | blocked: no plugin offered | not run | not run |

Installing a release (Claude Code 2.1.282, each in a scratch `HOME` and Claude
configuration):

- Once the catalog was on `main`: `claude plugin marketplace add
  devsolux/storytold-video-studio` (a `github` source), then
  `claude plugin install storytold-video@storytold-video-releases`, installed 1.0.0 from the
  published ZIP, enabled with no errors and the `backlot` skill;
  `claude plugin marketplace update storytold-video-releases` succeeded.
- Release 1.1.0, the first whose tag holds the catalog: the same two commands installed 1.1.0,
  and so did `devsolux/storytold-video-studio@v1.1.0` (a `github` source with `ref` `v1.1.0`),
  each enabled with no errors. The README's Codex steps downloaded
  `storytold-video-1.1.0-marketplace.zip`, passed `shasum -a 256 -c --ignore-missing
  SHA256SUMS` and extracted a folder that passed `claude plugin validate --strict`, with the
  Codex catalog listing `storytold-video` as `AVAILABLE`; `codex plugin marketplace add` itself
  is not run (Codex is not installed). `uv tool install` from `@v1.1.0` installed 1.1.0.
- Release 1.2.0: `claude plugin marketplace update storytold-video-releases`, then
  `claude plugin update storytold-video@storytold-video-releases`, moved the installed plugin
  from 1.1.0 to 1.2.0, and a new session's init listed 1.2.0 and `/storytold-video:backlot`.
  `uv tool install --force` from `@v1.2.0` installed 1.2.0.
- Release 1.3.0: the same two commands moved the plugin from 1.2.0 to 1.3.0; its plugin cache
  matched the published ZIP, `claude plugin details` listed the `backlot` and `reel` skills,
  and a new session's init listed 1.3.0, `/storytold-video:reel` and
  `/storytold-video:backlot`. `uv tool install --force` from `@v1.3.0` installed
  `storytold-video` and `storytold-backlot` 1.3.0; `storytold-video paths`, run from an
  unrelated folder with no workspace setting, found the guide in the tool's environment and the
  existing projects in `~/storytold-video/projects`.
- Release 1.3.1: the same two commands moved the plugin from 1.3.0 to 1.3.1; its plugin cache
  matched the published ZIP, `claude plugin details` listed the `backlot` and `reel` skills,
  and a new session's init listed 1.3.1, `/storytold-video:reel` and
  `/storytold-video:backlot` (the session was stopped after its init, before the model).
  `uv tool install --force` from `@v1.3.1` installed `storytold-video` and
  `storytold-backlot` 1.3.1; `storytold-video paths`, run from an unrelated folder with no
  workspace setting, reported 1.3.1, found the guide in the tool's environment and the
  projects in `~/storytold-video/projects`.
- Release 1.4.0: the same two commands moved the plugin from 1.3.1 to 1.4.0; its plugin cache
  matched the published ZIP (the same eight files; the release's asset digest equals the
  catalog's SHA-256), `claude plugin details` listed the `backlot` and `reel` skills, and a new
  session's init listed 1.4.0, `/storytold-video:reel` and `/storytold-video:backlot` (the
  session was stopped after its init, before the model). `uv tool install --force` from
  `@v1.4.0` installed `storytold-video` and `storytold-backlot` 1.4.0, with the remake guide
  in its library; `storytold-video paths`, run from an unrelated folder with no workspace
  setting, reported 1.4.0, found the guide in the tool's environment and the projects in
  `~/storytold-video/projects`.
- Release 1.5.0: the same two commands moved the plugin from 1.4.0 to 1.5.0; its plugin cache
  matched the published ZIP (the same eight files beside Claude Code's `.in_use` session
  markers; the release's asset digest equals the catalog's SHA-256), `claude plugin details`
  listed the `backlot` and `reel` skills, and a new session's init listed 1.5.0,
  `/storytold-video:reel` and `/storytold-video:backlot` (the session was stopped after its
  init, before the model). `uv tool install --force` from `@v1.5.0` installed
  `storytold-video` and `storytold-backlot` 1.5.0, with the three-choice hosted video rules in
  its library's guide and route-selection skill and `hosted_video_choice` importable;
  `storytold-video paths`, run from an unrelated folder with no workspace setting, reported
  1.5.0, found the guide in the tool's environment and the projects in
  `~/storytold-video/projects`.
- Release 1.6.0: the same two commands moved the plugin from 1.5.0 to 1.6.0; its plugin cache
  matched the published ZIP (the same eight files beside Claude Code's `.in_use` session
  markers; the release's asset digest equals the catalog's SHA-256), `claude plugin details`
  listed the `backlot` and `reel` skills, and a new session's init listed 1.6.0,
  `/storytold-video:reel` and `/storytold-video:backlot` (the session was stopped after its
  init, before the model). `uv tool install --force` from `@v1.6.0` installed
  `storytold-video` and `storytold-backlot` 1.6.0, with the measured requirements in its
  library's guide and route-selection skill and `confirmation` in `hosted_video_choice`;
  `storytold-video paths`, run from an unrelated folder with no workspace setting, reported
  1.6.0, found the guide in the tool's environment and the projects in
  `~/storytold-video/projects`.
- An `archive` catalog for 1.0.0, served from `127.0.0.1` and added by URL, passed
  `claude plugin validate --strict`; `claude plugin install` downloaded the published
  `v1.0.0` ZIP from GitHub, and the plugin listed as enabled with the `backlot` skill.
- The same catalog with a wrong `sha256` was refused ("Plugin archive integrity check
  failed"), and nothing was installed.
- `storytold-video-1.0.0-marketplace.zip`, built from the same revision as the published ZIP,
  extracted and added as a directory, passed `claude plugin validate --strict` and installed
  enabled. Codex is not installed here, so its route from the marketplace ZIP is not run.
- `claude plugin marketplace add` with the `releases/download/v1.0.0/release.json` and
  `releases/latest/download/release.json` URLs tried `git clone` on both and failed: the
  reason the catalog lives in the repository.
- A catalog added as a single `.json` file outside a `.claude-plugin/` folder installed the
  plugin, which then failed to load ("cache-miss"): add a catalog by URL, repository or
  folder.
- `uv tool install "git+https://github.com/devsolux/storytold-video-studio@v1.0.0"` installed
  `storytold-backlot` 1.0.0.

Host-independent behavior: `tests/packaging/test_plugin_installed_backlot.py` extracts
the ZIP into a scratch plugin cache, copies the Python package to a separate folder and
runs the skill's `open` command from the plugin cache against a writable workspace, with
spaces in every path, for both `STORYTOLD_VIDEO_WORKSPACE` and
`STORYTOLD_VIDEO_PROJECTS_DIR`. The board served the seeded project and `open` printed its
URL.

Reel joined the package in 1.3.0: installed and loaded in Claude Code as above, not yet run
in a host. `claude plugin validate --strict` passed on the extracted 1.3.0 package and its
marketplace (Claude Code 2.1.282). `tests/packaging/test_plugin_installed_reel.py`
extracts the ZIP into a scratch plugin cache, puts the package and its instruction library
in a separate site folder, and from the plugin cache runs `storytold-video paths`, then the
guide's own commands through `storytold-video python`: a project starts in the default
workspace of a scratch home folder, and the tool registry loads. It also checks that the
skill translates every path and command `paths` reports, and that every skill the guide
names is in the library. No production has been run through the plugin in a host yet.

To clear the gaps: an authorized run per host, in a disposable profile with no real
credentials, that installs the same ZIP users receive, lists the effective components,
invokes the skill with a harmless project, then updates and removes it alongside the
workspace entry points. For Codex, Copilot CLI and Antigravity, also install the
documented CLI release; for Cursor and Windsurf, first find current first-party
documentation for the installed release.

## Decisions without explicit guidance

- **Plugin source lives in `plugin/`**, outside every host's project-skill folder, so a
  checkout never registers the packaged skill twice. The existing workspace commands stay
  as they are.
- **One package for every host.** `.claude-plugin/plugin.json` sits beside the root
  manifest, since Claude Code reads no root `plugin.json` and Copilot CLI gives the root
  Agent Plugins manifest precedence. No host-suffixed variant is needed.
- **No `extensions`.** None of `com.openai`, `com.github.copilot` or
  `com.google.antigravity` adds required metadata for a skills-only plugin.
- **Explicit invocation everywhere it is documented:** `disable-model-invocation: true`
  (Claude Code, VS Code, Antigravity) and `agents/openai.yaml` (Codex). Copilot CLI documents
  no equivalent.
- **The skills name installed entry points** (`storytold-video`, `storytold-backlot`, then
  `python -m storytold_video.backlot`), mention the checkout shim last, and cite no checkout
  file, so they work from a plugin cache.
- **The production instructions ship in the wheel, not the plugin.** They cite one another
  and the package's own files by checkout path, and they describe the pipelines and tools of
  one package version; in the wheel they keep their paths and always match the code they
  describe. The Reel skill only locates them and translates paths, so a guide change needs
  no plugin change.
- **`storytold-video python` instead of `python`.** A uv tool install puts no `python` with
  the package on `PATH`; the command runs the interpreter the package is installed in.
- **Codex catalog values:** `AVAILABLE` (users install it themselves), `ON_INSTALL` (the
  only documented value; the plugin needs no authentication) and `Productivity` (the only
  documented category).
- **ZIP layout:** the plugin root at the archive root, which Claude Code's archive source
  accepts and which extracts straight into a host's plugin folder.
- **`release.json` has no build time.** It records the commit time, so a repeated release
  of the same revision is byte-identical.
- **`make clean` keeps `dist/release/`**, so a cleanup never deletes an accepted bundle.
