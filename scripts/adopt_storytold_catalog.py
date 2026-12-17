#!/usr/bin/env python3
"""Adopt the reviewed Storytold native-app catalog into storytold-video.

This is a maintainer step, never a runtime step. It reads a *local, clean*
checkout of https://github.com/devsolux/storytold whose HEAD is the reviewed
release commit, and writes one canonical file, ``src/storytold_video/resources/native/native_apps.json``,
plus provenance-stamped copies of the app cards that storytold-video uses.

Nothing from the companion checkout is imported or executed:

* ``config/apps.json``, ``config/releases.json`` and ``config/signatures.json``
  are read with ``git show <release-commit>:<path>`` so the adopted data is the
  released content, not uncommitted edits.
* The launch rules (``ROOTED``, ``ROOTS_SINCE``, ``HEADLESS``, ``HEADLESS_SINCE``,
  ``WINDOWLESS_THROUGH``) are literal constants in ``storytold_tools/catalog.py``;
  they are parsed with :mod:`ast` (``ast.literal_eval``), not imported.
* Historical reviewed binary hashes come only from ``config/signatures.json`` at
  *released* tags that are ancestors of the reviewed release. The tag list is a
  file recorded by the maintainer (``git ls-remote --tags``) at review time, so
  an unreleased branch commit can never contribute a "reviewed" binary.

Incorporating a newer reviewed upstream release:

1. Review the upstream release (changelog, catalog, cards, launch-rule changes).
2. Check out that release tag in a clean local clone; record its tag map with
   ``git ls-remote --tags https://github.com/devsolux/storytold.git``.
3. Run this script with ``--release-tag`` / ``--tags-file`` and review the diff
   of ``src/storytold_video/resources/native/native_apps.json`` and ``skills/native/apps/``.
4. Run ``pytest tests/native`` (catalog drift, launch-rule and version tests).

Storytold is MIT licensed. See NOTICE.md.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The packaged catalog (storytold_video.paths.NATIVE_CATALOG_PATH), relative to the checkout.
CATALOG_REL = "src/storytold_video/resources/native/native_apps.json"
UPSTREAM = "https://github.com/devsolux/storytold"

# Apps storytold-video adopts, with the production roles it routes to them.
# Roles are storytold-video data (not upstream); eligibility still comes from the
# adopted launch rules and runtime discovery.
VIDEO_ROLES: dict[str, list[str]] = {
    "filmcraft": [
        "final_timeline",
        "editing",
        "titles",
        "captions",
        "transitions",
        "audio_mix",
        "final_export",
    ],
    "soundcraft": [
        "audio_mix",
        "dialogue_edit",
        "music_arrangement",
        "mastering",
        "stems",
        "silence_strip",
    ],
    "effectcraft": [
        "motion_graphics",
        "animated_titles",
        "compositing",
        "keying",
        "visual_effects",
        "rendered_overlays",
    ],
    "photocraft": ["raster_assets", "layers_masks", "still_compositing", "thumbnails"],
    "vectorcraft": ["diagrams", "illustration", "vector_graphics", "chart_graphics"],
    "lightcraft": ["photo_color", "raw_development"],
    "anicraft": ["vector_animation", "character_animation"],
    "gridcraft": ["data_tables", "data_charts"],
    "designcraft": ["page_layout", "document_explainer"],
    "materialcraft": ["pbr_materials"],
    "texturecraft": ["texture_painting"],
}

LAUNCH_RULE_NAMES = (
    "APP_IDS",
    "ROOTED",
    "ROOTS_SINCE",
    "HEADLESS",
    "HEADLESS_SINCE",
    "WINDOWLESS_THROUGH",
)
SHARED_REFERENCES = {
    "safety.md": "references/safety.md",
    "cross-app-handoff.md": "references/workflows/cross-app-handoff.md",
    "single-app.md": "references/workflows/single-app.md",
}


def git(source: Path, *args: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(source), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if out.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {out.stderr.strip()[:300]}")
    return out.stdout


def show_json(source: Path, commit: str, path: str) -> object:
    return json.loads(git(source, "show", f"{commit}:{path}"))


def launch_rules(source: Path, commit: str) -> dict:
    tree = ast.parse(git(source, "show", f"{commit}:storytold_tools/catalog.py"))
    found: dict[str, object] = {}
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            name = node.targets[0].id
            if name not in LAUNCH_RULE_NAMES:
                continue
            value = node.value
            # frozenset({...}) is a call; accept exactly that shape, never evaluate code.
            if (
                isinstance(value, ast.Call)
                and isinstance(value.func, ast.Name)
                and value.func.id == "frozenset"
            ):
                if len(value.args) != 1:
                    raise SystemExit(f"{name}: unexpected frozenset form")
                value = value.args[0]
            found[name] = ast.literal_eval(value)
    missing = set(LAUNCH_RULE_NAMES) - set(found)
    if missing:
        raise SystemExit(f"launch rules missing from catalog.py: {sorted(missing)}")

    def versions(mapping: dict) -> dict:
        return {k: ".".join(map(str, v)) for k, v in sorted(mapping.items())}

    return {
        "app_ids": list(found["APP_IDS"]),
        "rooted": sorted(found["ROOTED"]),
        "roots_since": versions(found["ROOTS_SINCE"]),
        "headless": sorted(found["HEADLESS"]),
        "headless_since": versions(found["HEADLESS_SINCE"]),
        "windowless_through": versions(found["WINDOWLESS_THROUGH"]),
    }


VERSION_IN_ASSET = re.compile(r"-(\d+\.\d+\.\d+)-")


def reviewed_binaries(
    source: Path, release_commit: str, tags: dict[str, str], apps: set[str]
) -> dict:
    """binary sha256 -> first released Storytold tag that reviewed it (with app/version/asset)."""
    out: dict[str, dict] = {}

    def tag_key(tag: str) -> tuple[int, ...]:
        return tuple(int(x) for x in re.findall(r"\d+", tag))

    for tag in sorted(tags, key=tag_key):
        commit = tags[tag]
        is_ancestor = (
            subprocess.run(
                ["git", "-C", str(source), "merge-base", "--is-ancestor", commit, release_commit],
                capture_output=True,
                check=False,
            ).returncode
            == 0
        )
        if not is_ancestor:
            continue
        probe = subprocess.run(
            ["git", "-C", str(source), "cat-file", "-e", f"{commit}:config/signatures.json"],
            capture_output=True,
            check=False,
        )
        if probe.returncode != 0:
            continue
        store = show_json(source, commit, "config/signatures.json")
        for asset, entry in sorted(store.get("bundles", {}).items()):
            binary = entry.get("binary", "")
            app = binary[: -len("-cli")] if binary.endswith("-cli") else None
            if app not in apps:
                continue
            m = VERSION_IN_ASSET.search(asset)
            digest = entry.get("binary_sha256")
            if not (m and isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest)):
                continue
            row = out.setdefault(
                digest,
                {
                    "app": app,
                    "version": m.group(1),
                    "asset": asset,
                    "archive_sha256": entry.get("archive_sha256"),
                    "first_reviewed_in": tag,
                    "reviewed_in": [],
                },
            )
            if row["app"] != app or row["version"] != m.group(1):
                raise SystemExit(f"binary {digest[:12]} maps to two releases; refusing")
            row["reviewed_in"].append(tag)
    return dict(sorted(out.items()))


def adopt(
    source: Path, release_tag: str, tags_file: Path, app_ids: list[str]
) -> tuple[dict, dict[str, str]]:
    tags: dict[str, str] = {}
    for line in tags_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            tag, _, commit = line.partition("=")
            if not re.fullmatch("[0-9a-f]{40}", commit):
                raise SystemExit(f"bad tag line: {line}")
            tags[tag] = commit
    if release_tag not in tags:
        raise SystemExit(f"{release_tag} is not in the recorded tag list")
    release_commit = tags[release_tag]
    head = git(source, "rev-parse", "HEAD").strip()
    if head != release_commit:
        raise SystemExit(f"source HEAD {head[:12]} is not {release_tag} ({release_commit[:12]})")
    if git(source, "status", "--porcelain").strip():
        raise SystemExit(
            "source checkout has uncommitted changes; adopt from a clean release checkout"
        )

    catalog = show_json(source, release_commit, "config/apps.json")
    releases = show_json(source, release_commit, "config/releases.json")
    signatures = show_json(source, release_commit, "config/signatures.json")
    rules = launch_rules(source, release_commit)
    commit_date = git(source, "show", "-s", "--format=%cI", release_commit).strip()

    rows = {row["id"]: row for row in catalog["apps"]}
    unknown = [a for a in app_ids if a not in rows]
    if unknown:
        raise SystemExit(f"apps not in the reviewed catalog: {unknown}")

    apps = []
    for app in app_ids:
        row = dict(rows[app])
        rel = releases["apps"][app]
        assets = {}
        for plat, asset in sorted(rel["assets"].items()):
            sig = signatures["bundles"].get(asset["name"], {})
            assets[plat] = {
                "name": asset["name"],
                "archive_sha256": asset["sha256"],
                "bytes": asset["bytes"],
                "binary_sha256": sig.get("binary_sha256"),
            }
        row["release"] = {
            "tag": rel["tag"],
            "version": rel["version"],
            "commit": rel["commit"],
            "smoke_tool": rel["smoke_tool"],
            "assets": assets,
        }
        row["video_roles"] = VIDEO_ROLES.get(app, [])
        row["card"] = f"skills/native/apps/{app}.md"
        apps.append(row)

    document = {
        "schema_version": 1,
        "source": {
            "repository": UPSTREAM,
            "release_tag": release_tag,
            "commit": release_commit,
            "commit_date": commit_date,
            "adopted_on": date.today().isoformat(),
            "license": "MIT",
            "paths": [
                "config/apps.json",
                "config/releases.json",
                "config/signatures.json (binary SHA-256 only; Sigstore bundles not copied)",
                "storytold_tools/catalog.py (launch-rule constants, parsed with ast)",
                "skills/craft/references (app cards, safety, workflows)",
            ],
            "catalog_basis": catalog.get("basis"),
            "releases_basis": releases.get("basis"),
            "releases_reviewed": releases.get("reviewed"),
            "signers": releases.get("signers"),
            "local_divergence": [
                "Only the apps listed here are adopted; Storytold lists more.",
                "video_roles and card paths are storytold-video data, not upstream fields.",
                "Sigstore bundles are not copied: storytold-video never installs binaries itself; "
                "it identifies an installed CLI by SHA-256 against the binaries Storytold reviewed.",
            ],
        },
        "launch_rules": rules,
        "apps": apps,
        "reviewed_binaries": reviewed_binaries(source, release_commit, tags, set(app_ids)),
        "release_tags": {t: c for t, c in tags.items()},
    }

    cards: dict[str, str] = {}
    header = (
        "<!-- Adopted from {repo} {tag} ({commit}) {path}; MIT, see NOTICE.md.\n"
        "     Generated by scripts/adopt_storytold_catalog.py: edit upstream or the script, not this copy.\n"
        "     Mentions of `storytold.py setup`/`doctor` name the optional upstream installer; storytold-video\n"
        "     never runs it. Passive status: src/storytold_video/tools/native/native_app_status.py. -->\n\n"
    )
    rewrites = [
        ("../../../../config/apps.json", f"../../../{CATALOG_REL}"),
        ("../../../../config/releases.json", f"../../../{CATALOG_REL}"),
        ("`storytold_tools/catalog.py`", "`src/storytold_video/native/catalog.py`"),
        (
            "../../../../docs/verification.md",
            f"{UPSTREAM}/blob/{release_commit}/docs/verification.md",
        ),
        (
            "../../../docs/source-ledger.md",
            f"{UPSTREAM}/blob/{release_commit}/docs/source-ledger.md",
        ),
        ("`config/releases.json`", "`src/storytold_video/resources/native/native_apps.json`"),
    ]
    for app in app_ids:
        path = f"skills/craft/references/apps/{app}.md"
        text = git(source, "show", f"{release_commit}:{path}")
        for old, new in rewrites:
            text = text.replace(old, new)
        cards[f"apps/{app}.md"] = (
            header.format(repo=UPSTREAM, tag=release_tag, commit=release_commit[:12], path=path)
            + text
        )
    for name, rel_path in SHARED_REFERENCES.items():
        path = f"skills/craft/{rel_path}"
        text = git(source, "show", f"{release_commit}:{path}")
        for old, new in rewrites:
            text = text.replace(old, new)
        cards[name] = (
            header.format(repo=UPSTREAM, tag=release_tag, commit=release_commit[:12], path=path)
            + text
        )
    return document, cards


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="clean local Storytold checkout at the release tag",
    )
    parser.add_argument("--release-tag", required=True)
    parser.add_argument(
        "--tags-file", type=Path, required=True, help="tag=commit lines from git ls-remote --tags"
    )
    parser.add_argument(
        "--apps", default=",".join(VIDEO_ROLES), help="comma-separated app ids to adopt"
    )
    parser.add_argument(
        "--check", action="store_true", help="exit 1 if the adopted files differ; write nothing"
    )
    args = parser.parse_args(argv)

    document, cards = adopt(
        args.source.resolve(),
        args.release_tag,
        args.tags_file,
        [a.strip() for a in args.apps.split(",") if a.strip()],
    )
    target = ROOT / CATALOG_REL
    payload = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    outputs = {
        target: payload,
        **{ROOT / "skills" / "native" / rel: body for rel, body in cards.items()},
    }
    if args.check:
        stale = []
        for path, body in outputs.items():
            current = path.read_text(encoding="utf-8") if path.is_file() else None
            if path == target and current is not None:
                # adopted_on is the only field that legitimately changes between identical adoptions.
                a, b = json.loads(current), json.loads(body)
                a["source"].pop("adopted_on", None)
                b["source"].pop("adopted_on", None)
                if a != b:
                    stale.append(str(path.relative_to(ROOT)))
            elif current != body:
                stale.append(str(path.relative_to(ROOT)))
        if stale:
            print("stale adopted files:\n  " + "\n  ".join(stale))
            return 1
        print("adopted catalog and cards match the reviewed source")
        return 0
    for path, body in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    print(
        f"wrote {target.relative_to(ROOT)} ({len(document['apps'])} apps, "
        f"{len(document['reviewed_binaries'])} reviewed binaries) and {len(cards)} cards"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
