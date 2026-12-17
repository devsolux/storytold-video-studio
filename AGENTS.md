# storytold-video — start with [`docs/AGENT_GUIDE.md`](docs/AGENT_GUIDE.md)

**MANDATORY: Read `docs/AGENT_GUIDE.md` before responding to ANY user message.**

Do not act on the user's request until you have read docs/AGENT_GUIDE.md.
It contains routing rules that determine your first action based on what the user asked.
Skipping it WILL cause you to take the wrong action.

All production instructions are in docs/AGENT_GUIDE.md. This file adds only the
Git rules, the release rule and the Storytold release rule below.

## Git workflow

- **`main` only.** When you commit, commit to `main`. Do not create, check out
  or push any other branch, and do not open pull requests.
- **Logical commits.** Each commit is one self-contained change (a fix, a
  feature, a refactor, a dependency update or a docs change) together with the
  tests and docs that belong to it. Keep unrelated changes in separate commits,
  and never leave a commit in which `make ci` fails.
- **Messages.** A subject line in the imperative mood, at most 72 characters,
  saying what changed (for example `Report each colour-blind pair once`), and a
  body, when it helps, saying why.
- **Hooks.** The git hooks installed by `make hooks` must pass; never skip them
  with `--no-verify`.
- **History.** Do not rewrite pushed history on `main`: no force pushes, and no
  amending or rebasing of pushed commits.

## Releases

storytold-video is published as a GitHub release of
[devsolux/storytold-video-studio](https://github.com/devsolux/storytold-video-studio),
and only `make release` publishes one. Release only when the user asks. To release
version X.Y.Z:

1. Set `__version__` in `src/storytold_video/__init__.py` to X.Y.Z, move the
   `## [Unreleased]` entries of `CHANGELOG.md` under `## [X.Y.Z] - YYYY-MM-DD`
   (today's date) and run `make release-catalog`, which writes
   `.claude-plugin/marketplace.json` for X.Y.Z. Commit all three on `main` as
   `Release X.Y.Z`, with `make ci` passing, and push it.
2. Run `make release` right after the push, on that clean checkout: until the release
   exists, the pushed catalog points at a ZIP that GitHub does not serve yet. It checks
   the revision, runs lint, format-check and the tests, builds and verifies the bundle
   in `dist/release/X.Y.Z/`, refuses a catalog that does not install exactly that ZIP,
   tags `vX.Y.Z` at `HEAD`, pushes the tag (the pre-push hooks run) and creates the
   GitHub release with the plugin ZIP, the marketplace ZIP, `SHA256SUMS` and
   `release.json`, using the changelog section as release notes. It needs `gh`,
   signed in. A repeat with the same bytes changes nothing.
3. Report the release URL that `make release` prints.

`make release-bundle` builds and checks the bundle without tagging or publishing.
Never publish by hand (`gh release create`, `git tag`, `git push --tags`), and
never move, delete or re-push a published tag or replace a published release's
files: a fix ships as a new version.

## Storytold releases

The native app catalog, launch rules, app cards and workspace staging are adopted
from a pinned release of [devsolux/storytold](https://github.com/devsolux/storytold).
When asked whether storytold-video is up to date with Storytold, or to adopt a new
Storytold release, follow the `storytold-release-sync` skill
([`.agents/skills/storytold-release-sync/SKILL.md`](.agents/skills/storytold-release-sync/SKILL.md)).
Adopt only a reviewed, published release tag, never `main`, and commit the move
as one change on `main`.
