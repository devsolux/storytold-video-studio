---
name: storytold-release-sync
description: Use when asked whether storytold-video is up to date with devsolux/storytold, to check for a new Storytold release, or to adopt one. Compares the pinned release with the latest published one, reviews the upstream diff, moves the pin with scripts/adopt_storytold_catalog.py and updates every provenance record. Maintainer work, never a runtime step.
---

# Keep storytold-video up to date with Storytold releases

storytold-video adopts its native app catalog, launch rules, binary identities, app cards and
workspace staging from [Storytold](https://github.com/devsolux/storytold) (MIT). The adopted
release is pinned; nothing syncs at runtime. This skill moves the pin to a newer **published
release** after a review. [`docs/NATIVE_CATALOG.md`](../../../docs/NATIVE_CATALOG.md) holds the
pinned values and the short procedure; this skill is the full checklist.

## Rules

- Adopt only a published release tag. Never adopt `main`, a branch, a draft or a pre-release, and
  never take an unreleased commit, even when `main` is ahead of the latest tag.
- Review before adopting: the newest release is not approved because it is newest.
- Read upstream files; never import, execute or install anything from the Storytold checkout, and
  never download or run a Craft binary.
- Work in a fresh clone in the session's scratch folder. Leave the user's own Storytold checkout
  (`../storytold`, which the drift test reads) where it is unless the user asks you to move it.
- Follow the Git rules in `AGENTS.md`: one logical commit on `main`, `make ci` passing, hooks on.
  Push only when the user asks.

## 1. Check whether a newer release exists

```bash
python3 -c "import json; s=json.load(open('src/storytold_video/resources/native/native_apps.json'))['source']; print(s['release_tag'], s['commit'])"
```

```bash
gh release list -R devsolux/storytold --exclude-drafts --exclude-pre-releases --limit 10
```

Without `gh`, `git ls-remote --tags https://github.com/devsolux/storytold.git` lists the tags.
If the latest published release is the pinned one, report that storytold-video is up to date
and stop. Otherwise every release between the pin and the latest one is part of the review.

## 2. Clone the release

```bash
git clone https://github.com/devsolux/storytold.git <scratch>/storytold
```

```bash
git -C <scratch>/storytold checkout --detach vX.Y.Z
```

Record `git -C <scratch>/storytold rev-parse HEAD`: it is the new pinned commit. Read
`CHANGELOG.md` for every release since the pin.

## 3. Review the upstream diff

List the changes with `git -C <scratch>/storytold diff --stat <pinned commit> vX.Y.Z`, then read
each file below that changed. The apps storytold-video adopts are the keys of `VIDEO_ROLES` in
`scripts/adopt_storytold_catalog.py`.

| Upstream path | Reaches storytold-video through | What to decide |
|---|---|---|
| `config/apps.json`, `config/releases.json`, `config/signatures.json` | The adopt script, into `native_apps.json` | Moved pins, new reviewed binaries, a new or removed app |
| `storytold_tools/catalog.py` (`ROOTED`, `ROOTS_SINCE`, `HEADLESS`, `HEADLESS_SINCE`, `WINDOWLESS_THROUGH`) | The adopt script, parsed with `ast` | Launch rules may only stay or tighten; question any relaxation |
| `skills/craft/references/apps/<app>.md`, `references/safety.md`, `references/workflows/single-app.md`, `references/workflows/cross-app-handoff.md` | The adopt script, into `skills/native/` | Whether storytold-video's own skills or command lists now disagree with a card |
| `storytold_tools/workspace.py`, `storytold_tools/common.py` | Ported by hand into `src/storytold_video/native/workspace.py` | Port each change with provenance; keep the differences that module's docstring lists |
| `storytold_tools/setup.py` and `docs/operations.md` | Not ported; affects users who install the apps with Storytold | Defaults the docs mention, such as the work root (Storytold v1.6.14 moved it to `~/storytold`; storytold-video's default workspace, `~/storytold-video`, must stay outside every app work root) |

Other changes (Storytold's own CI, packaging, plugin manifests, READMEs) do not reach
storytold-video; note them as reviewed and skip them.

## 4. Move the pin

1. Add the new tags to `config/storytold_release_tags.txt` (`vX.Y.Z=<commit>`, one per line, in
   release order) from `git ls-remote --tags https://github.com/devsolux/storytold.git`. Use the
   peeled `^{}` commit for an annotated tag.
2. Regenerate the catalog and the cards:

   ```bash
   python scripts/adopt_storytold_catalog.py --source <scratch>/storytold --release-tag vX.Y.Z --tags-file config/storytold_release_tags.txt
   ```

3. Read the diff of `src/storytold_video/resources/native/native_apps.json` and `skills/native/`.
   Every change must trace to a reviewed upstream change.
4. Run the command again with `--check`; it exits with status 1 if the files differ from the
   release.

## 5. Update the provenance

Replace the old tag and commit wherever they describe the current pin:

- `NOTICE.md`, the README's native-app section and `docs/NATIVE_CATALOG.md` (the pinned table
  and the date on which `main` was compared with the release);
- `tests/native/test_catalog_and_registration.py`: the expected tag and commit and the drift
  test's commit;
- `src/storytold_video/native/workspace.py` when ported code changed;
- docs that repeat a changed upstream default, such as the work root;
- `CHANGELOG.md`, under Unreleased, naming the release and what changed for storytold-video.

`git grep` for the old tag and the first 12 characters of the old commit to find the rest. Leave
dated records as they were: `docs/ENGINEERING_REPORT.md` (the 1.0.0 snapshot), `docs/evidence/`
and recorded run evidence such as the command evidence in `src/storytold_video/native/filmcraft.py`.

## 6. Verify and commit

Run `make ci`. Commit on `main` with a subject such as `Adopt Storytold vX.Y.Z` and a body listing
the moved pins, the card and rule changes adopted, and anything reviewed but not adopted. Report
the old and new pin, what changed for storytold-video, and anything left for the user, such as
the apps whose pinned version moved (binaries from earlier reviewed releases still match, so an
upgrade is the user's choice).
