"""The host plugin package (scripts/plugin_package.py, `make dist`, `make release`).

Builds run against a minimal copy of the checkout in a temporary folder, so failing
fixtures can change the sources freely. Nothing here installs a plugin into a host,
uses the network or touches the real dist/ folder.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import stat
import subprocess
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


def make_checkout(root: Path) -> Path:
    """The files a plugin build reads, copied from this checkout."""
    for rel in ("pyproject.toml", "LICENSE", "NOTICE.md", "src/storytold_video/__init__.py"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, root / rel)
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
    make_checkout(root)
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
    assert (
        root["version"]
        == src.version
        == pp._read_version(REPO_ROOT / "src" / "storytold_video" / "__init__.py")
    )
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


def test_release_writes_a_checked_bundle_and_repeats(repo, capsys):
    build(repo)
    final = release(repo)

    names = sorted(p.name for p in final.iterdir())
    assert names == ["SHA256SUMS", "release.json", "storytold-video-1.0.0-plugin.zip"]
    for line in (final / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((final / name).read_bytes()).hexdigest() == digest
    manifest = json.loads((final / "release.json").read_text())
    assert manifest["source"]["revision"] == git(repo, "rev-parse", "HEAD")
    assert manifest["version"] == "1.0.0"
    artifact = manifest["artifacts"][0]
    assert artifact["sha256"] == pp.sha256_file(final / artifact["name"])
    assert [f["path"] for f in artifact["files"]] == EXPECTED_FILES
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
    git(repo, "commit", "-q", "-am", "Change the skill without a version bump")
    build(repo)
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
    order = ["release-check --tag", " lint", " format-check", " test", " dist", "release --tag"]
    positions = [next(i for i, s in enumerate(steps) if marker in s) for marker in order]
    assert positions == sorted(positions), steps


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
