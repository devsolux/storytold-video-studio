"""The host plugin package (scripts/plugin_package.py, `make dist`, `make release`).

Builds run against a minimal copy of the checkout in a temporary folder, so failing
fixtures can change the sources freely. Nothing here installs a plugin into a host,
uses the network or touches the real dist/ folder.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pytest
from packaging_helpers import REPO_ROOT, load_plugin_package

pp = load_plugin_package()

EXPECTED_FILES = [
    ".claude-plugin/plugin.json",
    "LICENSE",
    "NOTICE.md",
    "plugin.json",
    "skills/backlot/SKILL.md",
    "skills/backlot/agents/openai.yaml",
    "skills/reel/SKILL.md",
    "skills/reel/agents/openai.yaml",
]
GIT = [
    "git",
    "-c",
    "user.name=Test",
    "-c",
    "user.email=test@example.invalid",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "tag.gpgsign=false",
    "-c",
    "core.hooksPath=/dev/null",
]


# Test checkouts build this version whatever this checkout's version is, so a release
# changes no test.
TEST_VERSION = "1.0.0"


def make_checkout(root: Path) -> Path:
    """The files a plugin build reads, copied from this checkout, at ``TEST_VERSION``."""
    for rel in ("pyproject.toml", "LICENSE", "NOTICE.md", "src/storytold_video/__init__.py"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, root / rel)
    init = root / "src" / "storytold_video" / "__init__.py"
    pinned, count = re.subn(
        r'^__version__ = "[^"]*"$',
        f'__version__ = "{TEST_VERSION}"',
        init.read_text(),
        flags=re.MULTILINE,
    )
    assert count == 1, "src/storytold_video/__init__.py has no __version__ line"
    init.write_text(pinned)
    shutil.copytree(REPO_ROOT / "plugin", root / "plugin")
    return root


def add_files(root: Path, mapping: dict[str, str], contents: dict[str, bytes] | None = None):
    """Append entries to [files] in plugin.toml and write their sources."""
    toml = root / "plugin" / "plugin.toml"
    anchor = '"plugin/skills/backlot/agents/openai.yaml" = "skills/backlot/agents/openai.yaml"\n'
    lines = "".join(f'"{src}" = "{dest}"\n' for src, dest in mapping.items())
    toml.write_text(toml.read_text().replace(anchor, anchor + lines))
    for rel, data in (contents or {}).items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(data)


def skill_md(root: Path) -> Path:
    return root / "plugin" / "skills" / "backlot" / "SKILL.md"


def git(root: Path, *args: str) -> str:
    result = subprocess.run([*GIT, *args], cwd=root, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def git_checkout(root: Path) -> Path:
    """A committed checkout whose Claude Code catalog installs the ZIP it builds."""
    make_checkout(root)
    src = pp.load_source(root)
    with tempfile.TemporaryDirectory(prefix="storytold-catalog-") as tmp:
        zip_path = Path(tmp) / src.zip_name
        pp.build_zip(src, zip_path)
        pp.write_release_catalog(src, zip_path)
    (root / ".gitignore").write_text("dist/\n")
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "Initial commit")
    return root


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    return make_checkout(tmp_path / "checkout with spaces")


def build(root: Path, out: Path | None = None) -> tuple[Path, list[dict]]:
    src = pp.load_source(root)
    zip_path = (out or root / "dist") / src.zip_name
    return zip_path, pp.build_zip(src, zip_path)


# ---- The package ----


def test_package_holds_exactly_the_allowlisted_files(checkout):
    zip_path, records = build(checkout)

    with zipfile.ZipFile(zip_path) as archive:
        infos = archive.infolist()
    assert [i.filename for i in infos] == EXPECTED_FILES
    assert [r["path"] for r in records] == EXPECTED_FILES
    for info in infos:
        assert info.date_time == (1980, 1, 1, 0, 0, 0)
        assert (info.external_attr >> 16) == stat.S_IFREG | 0o644
        assert not info.is_dir()


def test_manifests_carry_the_project_identity(checkout):
    zip_path, _ = build(checkout)
    with zipfile.ZipFile(zip_path) as archive:
        root = json.loads(archive.read("plugin.json"))
        claude = json.loads(archive.read(".claude-plugin/plugin.json"))
    src = pp.load_source(checkout)

    assert root["$schema"] == "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    assert (root["name"], root["license"]) == ("storytold-video", "MIT")
    # The version is the checkout's __version__, which make_checkout set to TEST_VERSION.
    assert root["version"] == src.version == TEST_VERSION
    assert claude == {k: v for k, v in root.items() if k != "$schema"}
    # Distribution is this repository, not the upstream Storytold attribution in NOTICE.md.
    assert root["repository"] == "https://github.com/devsolux/storytold-video-studio"
    assert set(root) <= {"$schema", *pp.MANIFEST_KEYS}


def test_vendored_schema_is_pinned_and_official(checkout):
    entry = pp.load_source(checkout).config["schemas"][pp.SCHEMA_KEY]
    data = (REPO_ROOT / entry["path"]).read_bytes()
    assert hashlib.sha256(data).hexdigest() == entry["sha256"]
    schema = json.loads(data)
    assert schema["$id"] == entry["id"] == pp.ROOT_SCHEMA_ID
    assert schema["required"] == ["$schema", "name"]


def test_builds_are_byte_for_byte_reproducible(checkout, tmp_path):
    first, records_a = build(checkout, tmp_path / "a")
    second, records_b = build(checkout, tmp_path / "b")
    assert first.read_bytes() == second.read_bytes()
    assert records_a == records_b


def test_dist_overwrites_previous_output_and_reports_path_and_digest(checkout, capsys):
    out = checkout / "dist"
    (out / "marketplace" / "stale").mkdir(parents=True)
    (out / pp.load_source(checkout).zip_name).write_bytes(b"stale")

    assert pp.main(["--root", str(checkout), "dist"]) == 0
    assert pp.main(["--root", str(checkout), "dist"]) == 0

    zip_path = out / pp.load_source(checkout).zip_name
    printed = capsys.readouterr().out
    assert zip_path.name in printed
    assert pp.sha256_file(zip_path) in printed
    assert not (out / "marketplace" / "stale").exists()
    assert not list(out.glob(".*.partial"))


def test_local_marketplace_resolves_to_the_same_plugin(checkout):
    assert pp.main(["--root", str(checkout), "dist"]) == 0
    market = checkout / "dist" / "marketplace"
    claude = json.loads((market / ".claude-plugin" / "marketplace.json").read_text())
    codex = json.loads((market / ".agents" / "plugins" / "marketplace.json").read_text())

    assert claude["plugins"][0]["source"] == "./plugins/storytold-video"
    assert claude["owner"]["name"]
    entry = codex["plugins"][0]
    assert entry["source"] == {"source": "local", "path": "./plugins/storytold-video"}
    assert set(entry["policy"]) == {"installation", "authentication"}
    assert entry["policy"]["installation"] == "AVAILABLE"
    assert entry["category"]
    pp.check_marketplace(market, pp.load_source(checkout))


def test_catalog_entry_must_agree_with_its_plugin(checkout):
    assert pp.main(["--root", str(checkout), "dist"]) == 0
    market = checkout / "dist" / "marketplace"
    catalog = market / ".claude-plugin" / "marketplace.json"
    data = json.loads(catalog.read_text())
    data["plugins"][0]["version"] = "9.9.9"
    catalog.write_text(json.dumps(data))
    with pytest.raises(pp.PackageError, match="disagrees"):
        pp.check_marketplace(market, pp.load_source(checkout))


def test_verify_resolves_skill_resources_from_the_extracted_package_only(checkout, tmp_path):
    """A resource that exists in the checkout but not in the package must fail."""
    zip_path, _ = build(checkout)
    with zipfile.ZipFile(zip_path) as archive:
        entries = {name: archive.read(name) for name in archive.namelist()}
    entries["skills/backlot/SKILL.md"] += b"\nSee [the guide](../../../docs/AGENT_GUIDE.md).\n"
    tampered = tmp_path / "tampered.zip"
    with zipfile.ZipFile(tampered, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    with pytest.raises(pp.PackageError, match="leaves the skill folder"):
        pp.verify_zip(tampered, pp.load_source(checkout))


# ---- Failing fixtures ----


def test_missing_skill_resource_fails(checkout):
    skill_md(checkout).write_text(skill_md(checkout).read_text() + "\n[Guide](references/x.md)\n")
    with pytest.raises(pp.PackageError, match="missing from the package"):
        build(checkout)


def test_checkout_path_cited_by_a_skill_must_ship(checkout):
    skill_md(checkout).write_text(
        skill_md(checkout).read_text() + "\nRead `docs/AGENT_GUIDE.md`.\n"
    )
    with pytest.raises(pp.PackageError, match="checkout path"):
        build(checkout)


def test_shipped_resource_is_accepted(checkout):
    add_files(
        checkout,
        {"plugin/skills/backlot/references/x.md": "skills/backlot/references/x.md"},
        {"plugin/skills/backlot/references/x.md": b"# notes\n"},
    )
    skill_md(checkout).write_text(skill_md(checkout).read_text() + "\n[Notes](references/x.md)\n")
    _, records = build(checkout)
    assert "skills/backlot/references/x.md" in [r["path"] for r in records]


def test_case_colliding_destinations_fail(checkout):
    add_files(
        checkout,
        {"plugin/other/SKILL.md": "skills/Backlot/SKILL.md"},
        {"plugin/other/SKILL.md": skill_md(checkout).read_bytes()},
    )
    with pytest.raises(pp.PackageError, match="two sources"):
        build(checkout)


def test_case_colliding_zip_entries_fail(checkout, tmp_path):
    crafted = tmp_path / "collide.zip"
    with zipfile.ZipFile(crafted, "w") as archive:
        archive.writestr("skills/backlot/SKILL.md", "a")
        archive.writestr("skills/BACKLOT/SKILL.md", "b")
    with pytest.raises(pp.PackageError, match="case-colliding"):
        pp.verify_zip(crafted, pp.load_source(checkout))


def test_duplicate_skill_name_fails(checkout):
    copy = "plugin/skills/backlot-copy"
    policy = checkout / "plugin" / "skills" / "backlot" / "agents" / "openai.yaml"
    add_files(
        checkout,
        {
            f"{copy}/SKILL.md": "skills/backlot-copy/SKILL.md",
            f"{copy}/agents/openai.yaml": "skills/backlot-copy/agents/openai.yaml",
        },
        {
            f"{copy}/SKILL.md": skill_md(checkout).read_bytes(),
            f"{copy}/agents/openai.yaml": policy.read_bytes(),
        },
    )
    with pytest.raises(pp.PackageError, match="must equal its folder"):
        build(checkout)


@pytest.mark.parametrize(
    "rel",
    ["../escape.md", "/etc/passwd", "skills/backlot/../../x", "C:/x", "skills\\backlot\\x.md"],
)
def test_traversal_and_absolute_package_paths_fail(rel):
    with pytest.raises(pp.PackageError, match="unsafe package path"):
        pp.check_package_path(rel)


def test_traversal_in_a_zip_fails(checkout, tmp_path):
    crafted = tmp_path / "traversal.zip"
    with zipfile.ZipFile(crafted, "w") as archive:
        archive.writestr("../outside.txt", "x")
    with pytest.raises(pp.PackageError, match="unsafe package path"):
        pp.verify_zip(crafted, pp.load_source(checkout))
    assert not (tmp_path.parent / "outside.txt").exists()


def test_source_outside_the_checkout_fails(checkout):
    add_files(checkout, {"../outside.md": "skills/backlot/references/outside.md"})
    with pytest.raises(pp.PackageError, match="inside"):
        build(checkout)


def test_absolute_link_in_a_skill_fails(checkout):
    skill_md(checkout).write_text(skill_md(checkout).read_text() + "\n[x](/etc/hosts)\n")
    with pytest.raises(pp.PackageError, match="absolute path"):
        build(checkout)


def test_symlinked_source_fails(checkout, tmp_path):
    outside = tmp_path / "secret.md"
    outside.write_text("outside the checkout")
    link = checkout / "plugin" / "skills" / "backlot" / "references" / "linked.md"
    link.parent.mkdir(parents=True)
    link.symlink_to(outside)
    add_files(
        checkout,
        {"plugin/skills/backlot/references/linked.md": "skills/backlot/references/linked.md"},
    )
    with pytest.raises(pp.PackageError, match="outside|regular file"):
        build(checkout)


def test_symlink_entry_in_a_zip_fails(checkout, tmp_path):
    crafted = tmp_path / "link.zip"
    with zipfile.ZipFile(crafted, "w") as archive:
        info = zipfile.ZipInfo("skills/backlot/references/link.md")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(info, "/etc/passwd")
    with pytest.raises(pp.PackageError, match="not a regular file"):
        pp.verify_zip(crafted, pp.load_source(checkout))


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("notes.md", b"key: " + b"AKIA" + b"Z" * 16 + b"\n"),
        ("notes.md", b"-----BEGIN " + b"RSA PRIVATE KEY-----\nabc\n"),
        ("notes.md", b"token " + b"ghp_" + b"a" * 36 + b"\n"),
        ("notes.md", b"OPENAI=" + b"sk-" + b"b" * 30 + b"\n"),
    ],
)
def test_credentials_in_content_fail(checkout, name, content):
    rel = f"plugin/skills/backlot/references/{name}"
    add_files(checkout, {rel: f"skills/backlot/references/{name}"}, {rel: content})
    with pytest.raises(pp.PackageError, match="looks like"):
        build(checkout)


@pytest.mark.parametrize("name", [".env", "id_rsa", "service-account.json", "server.pem"])
def test_credential_files_fail(name):
    with pytest.raises(pp.PackageError, match="credentials file"):
        pp.check_package_path(f"skills/backlot/references/{name}")


@pytest.mark.parametrize(
    "rel",
    [
        "mcp.json",
        ".mcp.json",
        "hooks.json",
        "hooks/hooks.json",
        ".lsp.json",
        "settings.json",
        "AGENTS.md",
        "CLAUDE.md",
        "commands/backlot.md",
        "agents/reviewer.md",
        "bin/storytold",
        "monitors/monitors.json",
        "output-styles/x.md",
        ".codex-plugin/plugin.json",
        ".antigravity-plugin/plugin.json",
        ".plugin/plugin.json",
        ".github/plugin/plugin.json",
        ".claude-plugin/marketplace.json",
        "com.github.copilot/agents/x.md",
        "com.google.antigravity/mcp_config.json",
        "com.openai/x.json",
        "skills/backlot/hooks.json",
        "skills/backlot/scripts/run.sh",
        "skills/backlot/agents/other.yaml",
        "skills/backlot/references/mcp.json",
    ],
)
def test_host_auto_loaded_configuration_fails(rel):
    with pytest.raises(pp.PackageError):
        pp.check_package_path(rel)


@pytest.mark.parametrize(
    "extra",
    [
        {"mcpServers": {"x": {"command": "x"}}},
        {"hooks": "./hooks.json"},
        {"skills": "./other"},
        {"extensions": {"com.openai": {"hooks": "./hooks.json"}}},
        {"extensions": {"com.github.copilot": {}}},
    ],
)
def test_component_declarations_in_the_manifest_fail(checkout, monkeypatch, extra):
    original = pp.root_manifest
    monkeypatch.setattr(pp, "root_manifest", lambda src: {**original(src), **extra})
    with pytest.raises(pp.PackageError, match="unexpected field|Additional properties"):
        build(checkout)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("disable-model-invocation: true\n", "", "explicitly invoked"),
        ("license: MIT\n", "license: MIT\nallowed-tools: Bash\n", "not allowed"),
        ("name: backlot\n", "name: Backlot\n", "must equal its folder"),
    ],
)
def test_skill_frontmatter_rules(checkout, old, new, message):
    skill_md(checkout).write_text(skill_md(checkout).read_text().replace(old, new, 1))
    with pytest.raises(pp.PackageError, match=message):
        build(checkout)


def test_codex_policy_must_stay_explicit_only(checkout):
    policy = checkout / "plugin" / "skills" / "backlot" / "agents" / "openai.yaml"
    policy.write_text("policy:\n  allow_implicit_invocation: true\n")
    with pytest.raises(pp.PackageError, match="allow_implicit_invocation"):
        build(checkout)


def test_changed_vendored_schema_fails(checkout):
    schema = checkout / "plugin" / "schemas" / "agent-plugins" / "1.0.0" / "plugin.schema.json"
    schema.write_text(schema.read_text().replace('"maxLength": 64', '"maxLength": 65'))
    with pytest.raises(pp.PackageError, match="pinned"):
        build(checkout)


def test_duplicate_json_keys_fail(tmp_path):
    path = tmp_path / "plugin.json"
    path.write_text('{"name": "a", "name": "b"}')
    with pytest.raises(pp.PackageError, match="duplicate JSON key"):
        pp.load_json_strict(path)


# ---- Release ----


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return git_checkout(tmp_path / "release checkout")


def release(repo: Path, tag: str | None = None) -> Path:
    src = pp.load_source(repo)
    return pp.release(src, repo / "dist", tag)


def commit_with_catalog(repo: Path, message: str) -> None:
    """Commit the working tree with the catalog of the ZIP it builds, as a release would."""
    zip_path, _ = build(repo)
    pp.write_release_catalog(pp.load_source(repo), zip_path)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


BUNDLE = [
    "SHA256SUMS",
    "release.json",
    "storytold-video-1.0.0-marketplace.zip",
    "storytold-video-1.0.0-plugin.zip",
]
MARKETPLACE_FILES = sorted(
    [
        ".agents/plugins/marketplace.json",
        ".claude-plugin/marketplace.json",
        *(f"plugins/storytold-video/{path}" for path in EXPECTED_FILES),
    ]
)
RELEASE_ZIP_URL = (
    "https://github.com/devsolux/storytold-video-studio/releases/download/v1.0.0/"
    "storytold-video-1.0.0-plugin.zip"
)


def test_release_catalog_installs_the_zip_of_the_same_release(repo):
    build(repo)
    final = release(repo)
    catalog = json.loads((repo / ".claude-plugin" / "marketplace.json").read_text())
    assert catalog["name"] == "storytold-video-releases"
    [entry] = catalog["plugins"]
    assert entry["name"] == "storytold-video"
    assert entry["version"] == "1.0.0"
    assert entry["source"] == {
        "source": "archive",
        "url": RELEASE_ZIP_URL,
        "sha256": pp.sha256_file(final / "storytold-video-1.0.0-plugin.zip"),
    }


def test_release_marketplace_zip_is_the_local_marketplace(repo):
    build(repo)
    final = release(repo)
    src = pp.load_source(repo)
    with zipfile.ZipFile(final / "storytold-video-1.0.0-marketplace.zip") as archive:
        infos = archive.infolist()
        assert [i.filename for i in infos] == MARKETPLACE_FILES
        assert all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in infos)
        with zipfile.ZipFile(final / "storytold-video-1.0.0-plugin.zip") as plugin:
            for path in EXPECTED_FILES:
                assert archive.read(f"plugins/storytold-video/{path}") == plugin.read(path)
        for rel, data in pp.marketplace_catalogs(src).items():
            assert json.loads(archive.read(rel)) == data
    assert [
        r["path"]
        for r in pp.verify_marketplace_zip(final / "storytold-video-1.0.0-marketplace.zip", src)
    ] == MARKETPLACE_FILES


@pytest.mark.parametrize(
    "entry, message",
    [
        ("plugins/storytold-video/hooks/hooks.json", "hooks"),
        ("plugins/other/plugin.json", "not part of the marketplace layout"),
        ("README.md", "not part of the marketplace layout"),
        ("plugins/storytold-video/../../escape.txt", "unsafe package path"),
    ],
)
def test_marketplace_zip_refuses_entries_outside_its_layout(repo, tmp_path, entry, message):
    build(repo)
    final = release(repo)
    src = pp.load_source(repo)
    bad = tmp_path / "bad-marketplace.zip"
    with zipfile.ZipFile(final / "storytold-video-1.0.0-marketplace.zip") as good:
        with zipfile.ZipFile(bad, "w") as archive:
            for info in good.infolist():
                archive.writestr(info, good.read(info))
            archive.writestr(entry, b"{}")
    with pytest.raises(pp.PackageError, match=re.escape(message)):
        pp.verify_marketplace_zip(bad, src)


def test_marketplace_zip_refuses_a_changed_catalog(repo, tmp_path):
    build(repo)
    final = release(repo)
    bad = tmp_path / "changed-catalog.zip"
    with zipfile.ZipFile(final / "storytold-video-1.0.0-marketplace.zip") as good:
        with zipfile.ZipFile(bad, "w") as archive:
            for info in good.infolist():
                data = good.read(info)
                if info.filename == ".claude-plugin/marketplace.json":
                    data = data.replace(b"storytold-video-local", b"someone-else")
                archive.writestr(info, data)
    with pytest.raises(pp.PackageError, match="is not the catalog make dist writes"):
        pp.verify_marketplace_zip(bad, pp.load_source(repo))


@pytest.mark.parametrize(
    "change",
    [
        lambda entry: entry["source"].update(sha256="0" * 64),
        lambda entry: entry["source"].update(url=entry["source"]["url"].replace("v1.0.0", "v0.9")),
        lambda entry: entry.update(version="0.9.0"),
    ],
)
def test_release_refuses_a_catalog_for_another_zip(repo, change):
    catalog = repo / ".claude-plugin" / "marketplace.json"
    data = json.loads(catalog.read_text())
    change(data["plugins"][0])
    catalog.write_text(json.dumps(data, indent=2) + "\n")
    git(repo, "commit", "-q", "-am", "Stale catalog")
    build(repo)
    with pytest.raises(pp.PackageError, match="run make release-catalog and commit it"):
        release(repo)
    releases = repo / "dist" / "release"
    assert not releases.exists() or not any(releases.iterdir())


def test_release_refuses_a_missing_catalog(repo):
    git(repo, "rm", "-q", ".claude-plugin/marketplace.json")
    git(repo, "commit", "-q", "-m", "No catalog")
    build(repo)
    with pytest.raises(pp.PackageError, match="does not install"):
        release(repo)


def test_catalog_command_writes_the_catalog_of_the_dist_zip(checkout, capsys):
    zip_path, _ = build(checkout)
    assert pp.main(["--root", str(checkout), "catalog"]) == 0
    written = json.loads((checkout / ".claude-plugin" / "marketplace.json").read_text())
    assert written == pp.release_catalog(pp.load_source(checkout), zip_path)
    assert RELEASE_ZIP_URL in capsys.readouterr().out


def test_catalog_command_needs_the_dist_zip(checkout, capsys):
    assert pp.main(["--root", str(checkout), "catalog"]) == 1
    assert "run make dist first" in capsys.readouterr().err


def test_committed_catalog_installs_a_release_of_this_repository():
    """The checkout's catalog points at a published version: its ZIP URL and SHA-256."""
    src = pp.load_source(REPO_ROOT)
    catalog = pp.load_json_strict(REPO_ROOT / ".claude-plugin" / "marketplace.json")
    assert catalog["name"] == src.config["release"]["catalog_name"]
    [entry] = catalog["plugins"]
    assert entry["name"] == src.name
    # The description is the published release's, which may predate edits to plugin.toml;
    # make release refuses a catalog that does not match the plugin it installs.
    assert isinstance(entry["description"], str) and entry["description"]
    url = re.fullmatch(
        r"https://github\.com/devsolux/storytold-video-studio/releases/download/"
        r"v(\d+\.\d+\.\d+)/storytold-video-(\d+\.\d+\.\d+)-plugin\.zip",
        entry["source"]["url"],
    )
    assert url and url[1] == url[2] == entry["version"], entry
    assert entry["source"]["source"] == "archive"
    assert re.fullmatch(r"[0-9a-f]{64}", entry["source"]["sha256"])


def test_release_writes_a_checked_bundle_and_repeats(repo, capsys):
    build(repo)
    final = release(repo)

    names = sorted(p.name for p in final.iterdir())
    assert names == BUNDLE
    sums = [line.split("  ") for line in (final / "SHA256SUMS").read_text().splitlines()]
    assert [name for _, name in sums] == [
        "storytold-video-1.0.0-plugin.zip",
        "storytold-video-1.0.0-marketplace.zip",
        "release.json",
    ]
    for digest, name in sums:
        assert hashlib.sha256((final / name).read_bytes()).hexdigest() == digest
    manifest = json.loads((final / "release.json").read_text())
    assert manifest["source"]["revision"] == git(repo, "rev-parse", "HEAD")
    assert manifest["version"] == "1.0.0"
    artifact = manifest["artifacts"][0]
    assert artifact["sha256"] == pp.sha256_file(final / artifact["name"])
    assert [f["path"] for f in artifact["files"]] == EXPECTED_FILES
    [market] = manifest["artifacts"][1:]
    assert market["name"] == "storytold-video-1.0.0-marketplace.zip"
    assert market["sha256"] == pp.sha256_file(final / market["name"])
    assert [f["path"] for f in market["files"]] == MARKETPLACE_FILES
    assert [r["host"] for r in manifest["routes"]] == [
        "Claude Code",
        "Codex CLI",
        "GitHub Copilot CLI",
        "Antigravity CLI",
        "VS Code with GitHub Copilot",
        "Cursor and Windsurf",
    ]

    before = {p.name: p.read_bytes() for p in final.iterdir()}
    assert release(repo) == final
    assert "nothing to do" in capsys.readouterr().out
    assert {p.name: p.read_bytes() for p in final.iterdir()} == before


def test_release_needs_a_clean_revision(repo):
    build(repo)
    skill_md(repo).write_text(skill_md(repo).read_text() + "\nlocal edit\n")
    with pytest.raises(pp.PackageError, match="clean source revision"):
        release(repo)
    assert not (repo / "dist" / "release").exists()


def test_release_tag_must_match_version_and_head(repo):
    build(repo)
    with pytest.raises(pp.PackageError, match="does not match version"):
        release(repo, tag="v9.9.9")
    git(repo, "tag", "v1.0.0")
    (repo / "README.md").write_text("later\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Later commit")
    with pytest.raises(pp.PackageError, match="not HEAD"):
        release(repo, tag="v1.0.0")
    assert not (repo / "dist" / "release" / "1.0.0").exists()


def test_release_accepts_a_matching_tag(repo):
    git(repo, "tag", "v1.0.0")
    build(repo)
    assert release(repo, tag="v1.0.0").name == "1.0.0"


def test_release_refuses_a_stale_dist_zip(repo):
    build(repo)
    skill_md(repo).write_text(skill_md(repo).read_text() + "\nchanged after make dist\n")
    git(repo, "commit", "-q", "-am", "Change the skill")
    with pytest.raises(pp.PackageError, match="run make dist"):
        release(repo)
    assert not (repo / "dist" / "release").exists() or not any(
        (repo / "dist" / "release").iterdir()
    )


def test_release_keeps_an_accepted_bundle_with_different_bytes(repo):
    build(repo)
    final = release(repo)
    accepted = {p.name: p.read_bytes() for p in final.iterdir()}

    skill_md(repo).write_text(skill_md(repo).read_text() + "\nsame version, new bytes\n")
    commit_with_catalog(repo, "Change the skill without a version bump")
    with pytest.raises(pp.PackageError, match="different bytes"):
        release(repo)
    assert {p.name: p.read_bytes() for p in final.iterdir()} == accepted
    assert not list((repo / "dist" / "release").glob(".staging-*"))


def test_failed_validation_leaves_no_partial_bundle(repo):
    zip_path, _ = build(repo)
    with zipfile.ZipFile(zip_path) as archive:
        kept = {n: archive.read(n) for n in archive.namelist() if n != "LICENSE"}
    with zipfile.ZipFile(zip_path, "w") as archive:
        for name, data in kept.items():
            archive.writestr(name, data)
    with pytest.raises(pp.PackageError, match="missing"):
        release(repo)
    releases = repo / "dist" / "release"
    assert not releases.exists() or not any(releases.iterdir())


@pytest.mark.skipif(shutil.which("make") is None, reason="make is not installed")
def test_make_release_checks_then_validates_then_builds():
    plan = subprocess.run(
        ["make", "-n", "release", "TAG=v1.0.0"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert plan.returncode == 0, plan.stderr
    steps = [
        line
        for line in plan.stdout.splitlines()
        if "plugin_package.py" in line or "--no-print-directory" in line
    ]
    order = [
        "release-check --tag",
        " lint",
        " format-check",
        " test",
        " dist",
        "release --tag",
        "publish --tag",
    ]
    positions = [next(i for i, s in enumerate(steps) if marker in s) for marker in order]
    assert positions == sorted(positions), steps


@pytest.mark.skipif(shutil.which("make") is None, reason="make is not installed")
def test_make_release_catalog_builds_then_writes_the_catalog():
    plan = subprocess.run(
        ["make", "-n", "release-catalog"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60
    )
    assert plan.returncode == 0, plan.stderr
    lines = [line for line in plan.stdout.splitlines() if "plugin_package.py" in line]
    assert [line.split("plugin_package.py ")[1] for line in lines] == ["dist", "catalog"]


@pytest.mark.skipif(shutil.which("make") is None, reason="make is not installed")
def test_make_release_bundle_stops_before_publishing():
    plan = subprocess.run(
        ["make", "-n", "release-bundle"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60
    )
    assert plan.returncode == 0, plan.stderr
    assert "plugin_package.py release" in plan.stdout
    assert "publish" not in plan.stdout


# ---- Publishing to GitHub ----

CHANGELOG = """# Changelog

## [Unreleased]

## [1.0.0] - 2026-12-17

### Added

- The first release.

[Unreleased]: https://github.com/devsolux/storytold-video-studio/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/devsolux/storytold-video-studio/releases/tag/v1.0.0
"""
NOTES = "### Added\n\n- The first release.\n"


class FakeGitHub:
    """Stands in for gh: release view, create and download against an in-memory store."""

    url = "https://github.com/devsolux/storytold-video-studio/releases/tag/v1.0.0"

    def __init__(self):
        self.releases: dict[str, dict] = {}
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, root: Path, *args: str) -> subprocess.CompletedProcess:
        self.calls.append(args)
        action, tag = args[1], args[2]
        found = self.releases.get(tag)
        if action == "view":
            if found is None:
                return subprocess.CompletedProcess(args, 1, "", "release not found\n")
            info = {"isDraft": found.get("draft", False), "url": self.url}
            return subprocess.CompletedProcess(args, 0, json.dumps(info), "")
        if action == "create":
            at = args.index("--notes-file")
            self.releases[tag] = {
                "title": args[args.index("--title") + 1],
                "notes": Path(args[at + 1]).read_text(),
                "assets": {Path(f).name: Path(f).read_bytes() for f in args[at + 2 :]},
            }
            return subprocess.CompletedProcess(args, 0, self.url + "\n", "")
        if action == "download":
            dest = Path(args[args.index("--dir") + 1])
            for name, data in found["assets"].items():
                (dest / name).write_bytes(data)
            return subprocess.CompletedProcess(args, 0, "", "")
        raise AssertionError(f"unexpected gh call: {args}")

    def creates(self) -> list[tuple[str, ...]]:
        return [c for c in self.calls if c[1] == "create"]


def remote_git(remote: Path, *args: str) -> str:
    return git(remote.parent, "--git-dir", str(remote), *args)


@pytest.fixture
def published(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    """A clean release checkout on origin/main with a 1.0.0 changelog and a bundle."""
    repo = git_checkout(tmp_path / "release checkout")
    (tmp_path / "no-hooks").mkdir()
    for key, value in (
        ("user.name", "Test"),
        ("user.email", "test@example.invalid"),
        ("tag.gpgSign", "false"),
        ("core.hooksPath", str(tmp_path / "no-hooks")),
    ):
        git(repo, "config", key, value)
    (repo / "CHANGELOG.md").write_text(CHANGELOG)
    git(repo, "add", "CHANGELOG.md")
    git(repo, "commit", "-q", "-m", "Release 1.0.0")
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "-q", "origin", "main")
    # The local bare remote stands in for github.com/devsolux/storytold-video-studio.
    monkeypatch.setattr(pp, "check_remote", lambda root, name, slug: None)
    build(repo)
    release(repo)
    return repo, remote


def publish(repo: Path, gh: FakeGitHub, tag: str | None = None) -> str:
    return pp.publish(pp.load_source(repo), repo / "dist", tag, gh=gh)


def test_changelog_notes_take_the_dated_version_section(tmp_path):
    path = tmp_path / "CHANGELOG.md"
    path.write_text(CHANGELOG.replace("## [Unreleased]", "## [1.1.0] - 2027-01-02\n\n- Later."))
    assert pp.changelog_notes(path, "1.0.0") == NOTES
    assert pp.changelog_notes(path, "1.1.0") == "- Later.\n"


@pytest.mark.parametrize(
    "text, message",
    [
        ("## [Unreleased]\n\n- Pending.\n", "no '## [1.0.0] - YYYY-MM-DD' section"),
        ("## [1.0.0]\n\n- Undated.\n", "no '## [1.0.0] - YYYY-MM-DD' section"),
        ("## [1.0.0] - 2026-12-17\n\n## [0.9.0] - 2026-01-01\n\n- Old.\n", "is empty"),
    ],
)
def test_changelog_notes_need_a_dated_section_with_entries(tmp_path, text, message):
    path = tmp_path / "CHANGELOG.md"
    path.write_text("# Changelog\n\n" + text)
    with pytest.raises(pp.PackageError, match=re.escape(message)):
        pp.changelog_notes(path, "1.0.0")


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/devsolux/storytold-video-studio",
        "https://github.com/devsolux/storytold-video-studio.git",
        "git@github.com:devsolux/storytold-video-studio.git",
        "ssh://git@github.com/devsolux/storytold-video-studio.git",
    ],
)
def test_github_slug_reads_https_and_ssh_urls(url):
    assert pp.github_slug(url) == "devsolux/storytold-video-studio"


def test_check_remote_needs_the_plugin_repository(repo):
    slug = pp.github_slug(pp.load_source(repo).config["plugin"]["repository"])
    git(repo, "remote", "add", "origin", "git@github.com:devsolux/storytold-video-studio.git")
    pp.check_remote(repo, "origin", slug)
    git(repo, "remote", "set-url", "origin", "https://gitlab.com/devsolux/storytold-video-studio")
    with pytest.raises(pp.PackageError, match="not a GitHub repository URL"):
        pp.check_remote(repo, "origin", slug)
    git(repo, "remote", "set-url", "origin", "https://github.com/someone/fork.git")
    with pytest.raises(pp.PackageError, match="not github.com/devsolux/storytold-video-studio"):
        pp.check_remote(repo, "origin", slug)


def test_publish_tags_pushes_and_uploads_the_bundle(published):
    repo, remote = published
    gh = FakeGitHub()
    assert publish(repo, gh) == FakeGitHub.url

    head = git(repo, "rev-parse", "HEAD")
    assert git(repo, "cat-file", "-t", "v1.0.0") == "tag"
    assert git(repo, "rev-parse", "v1.0.0^{commit}") == head
    assert remote_git(remote, "rev-parse", "v1.0.0^{commit}") == head
    [create] = gh.creates()
    assert create[2:6] == ("v1.0.0", "--repo", "devsolux/storytold-video-studio", "--verify-tag")
    made = gh.releases["v1.0.0"]
    assert made["title"] == "storytold-video 1.0.0"
    assert made["notes"] == NOTES
    bundle = repo / "dist" / "release" / "1.0.0"
    assert sorted(made["assets"]) == BUNDLE
    assert all(made["assets"][n] == (bundle / n).read_bytes() for n in BUNDLE)


def test_publish_again_changes_nothing(published, capsys):
    repo, _ = published
    gh = FakeGitHub()
    publish(repo, gh)
    assert publish(repo, gh) == FakeGitHub.url
    assert len(gh.creates()) == 1
    assert "nothing to do" in capsys.readouterr().out


def test_publish_refuses_a_published_release_with_other_files(published):
    repo, _ = published
    gh = FakeGitHub()
    gh.releases["v1.0.0"] = {"assets": {name: b"other" for name in BUNDLE}}
    with pytest.raises(pp.PackageError, match="differs from"):
        publish(repo, gh)
    assert gh.creates() == []


def test_publish_refuses_a_draft_release(published):
    repo, _ = published
    gh = FakeGitHub()
    gh.releases["v1.0.0"] = {"draft": True, "assets": {}}
    with pytest.raises(pp.PackageError, match="draft release"):
        publish(repo, gh)


def test_publish_refuses_a_bundle_from_another_revision(published):
    repo, _ = published
    (repo / "NOTICE.md").write_text((repo / "NOTICE.md").read_text() + "\nMore.\n")
    git(repo, "commit", "-q", "-am", "Change after the bundle")
    with pytest.raises(pp.PackageError, match="was built from"):
        publish(repo, FakeGitHub())
    assert git(repo, "tag", "--list") == ""


def test_publish_needs_head_on_the_remote_main(published):
    repo, remote = published
    (repo / "NOTICE.md").write_text((repo / "NOTICE.md").read_text() + "\nMore.\n")
    commit_with_catalog(repo, "Not pushed yet")
    shutil.rmtree(repo / "dist" / "release")
    release(repo)
    gh = FakeGitHub()
    with pytest.raises(pp.PackageError, match="push main first"):
        publish(repo, gh)
    assert git(repo, "tag", "--list") == ""
    assert remote_git(remote, "tag", "--list") == ""
    assert gh.calls == []


def test_publish_refuses_a_remote_tag_on_another_commit(published):
    repo, _ = published
    git(repo, "push", "-q", "origin", "HEAD~1:refs/tags/v1.0.0")
    gh = FakeGitHub()
    with pytest.raises(pp.PackageError, match="has v1.0.0 at"):
        publish(repo, gh)
    assert gh.calls == []


def test_publish_tag_is_v_and_the_version(published):
    repo, _ = published
    with pytest.raises(pp.PackageError, match="tagged v1.0.0, not 1.0.0"):
        publish(repo, FakeGitHub(), tag="1.0.0")


# ---- Workspace entry points stay ----


@pytest.mark.parametrize(
    "rel",
    [
        "AGENTS.md",
        "CLAUDE.md",
        ".claude/commands/backlot.md",
        ".claude/commands/reel.md",
        ".claude/commands/animated-drawing.md",
        ".codex/prompts/backlot.md",
        ".codex/prompts/animated-drawing.md",
        ".cursor/commands/backlot.md",
        ".cursor/commands/animated-drawing.md",
        ".cursor/rules/storytold-video.mdc",
        ".windsurfrules",
    ],
)
def test_workspace_entry_points_remain(rel):
    assert (REPO_ROOT / rel).is_file()
