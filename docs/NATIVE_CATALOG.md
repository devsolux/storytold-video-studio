# Native app catalog: source, review and updates

The [native app catalog](../src/storytold_video/resources/native/native_apps.json)
defines the reviewed binaries and launch rules. `native_app_status` uses it to
evaluate registrations and propose setup commands. The app cards come from the
same upstream release. See [native eligibility](ARCHITECTURE.md#native-app-layer).

## What is pinned

| Field | Value |
|---|---|
| Upstream | https://github.com/devsolux/storytold |
| Reviewed release | v1.6.14 (published 2026-12-17) |
| Commit | `3a73a7edc8d0600cb13e11787c19030df4b023ed` |
| main vs release on review date | main one commit ahead (`ae04a53`, release bookkeeping), not adopted |
| Adopted apps | filmcraft, soundcraft, effectcraft, photocraft, vectorcraft, lightcraft, anicraft, gridcraft, designcraft, materialcraft, texturecraft |
| Reviewed binaries | SHA-256 of every CLI binary in `config/signatures.json` at each released tag that is an ancestor of the pinned release (unreleased signatures are never used) |

An installed CLI is identified **only** by hashing it and matching a reviewed binary; its version is
then known without executing it. An unmatched binary is `version_unverified` and is not routed to
(fail closed). storytold-video never downloads, installs or upgrades a binary, and never treats the
newest upstream release as approved.

Storytold's `setup` creates the apps' work root at `~/storytold` since v1.6.14
(`%USERPROFILE%\storytold` on Windows; earlier installs keep `~/craft-work-storytold`).
storytold-video reads the work root from each registration and never defaults it. Its own
default workspace, `~/storytold-video` with projects in `~/storytold-video/projects`, stays outside
that folder, because the two must not nest: the apps may read everything under their work root
(including `.env` and every project), Storytold's `setup` refuses an existing `~/storytold` that
is not its workspace, and staging refuses an original that lies inside the work root. Do not set
`STORYTOLD_VIDEO_WORKSPACE` or `STORYTOLD_VIDEO_PROJECTS_DIR` to a folder inside an app work root.

## Launch rules (ported, never relaxed)

- direct launch only: an absolute path to the app's own `<app>-cli`, arguments exactly as the catalog
  says (`mcp`, plus `--headless` for apps that need it, plus root flags for rooted apps);
- rooted apps: `<work root>` and exactly `<work root>/outputs`, both existing;
- version gates: roots since, headless since, windowless through (unparseable versions fail closed);
- anything behind a launcher, forwarder or remote transport is indirect and excluded (left untouched).

## Incorporating a newer Storytold release (maintainers)

Nothing syncs at runtime. The `storytold-release-sync` skill
([`.agents/skills/storytold-release-sync/SKILL.md`](../.agents/skills/storytold-release-sync/SKILL.md))
is the full checklist: checking for a release, what to review and every provenance record to
update. In short, to move the pin:

1. Clone or update a **clean** Storytold checkout and check out the new **release tag** (not main).
2. Record tag commits: `git ls-remote --tags https://github.com/devsolux/storytold.git` into
   `config/storytold_release_tags.txt` (format `vX.Y.Z=<commit>`).
3. Review the upstream diff since the pinned commit (catalog, launch-rule constants, card changes,
   workspace/verification logic). Decide what to adopt; port code changes by hand with provenance.
4. Regenerate: `python scripts/adopt_storytold_catalog.py --source <checkout> --release-tag vX.Y.Z --tags-file config/storytold_release_tags.txt`.
5. Review the generated diff of `src/storytold_video/resources/native/native_apps.json` and `skills/native/`, update `NOTICE.md`,
   this file and `tests/native/test_catalog_and_registration.py` (pinned tag/commit), run the tests.
6. Repeat the command from step 4 with `--check` to verify the generated files.
   It exits with status 1 if the files differ from the pinned release.

The script reads only the local checkout with `git show <commit>:<path>`; it never fetches code or
executes anything from the upstream repository.
