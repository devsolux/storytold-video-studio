#!/usr/bin/env python3
"""Build, verify and release the storytold-video host plugin (``make dist``, ``make release``).

    python scripts/plugin_package.py dist [--out dist]
    python scripts/plugin_package.py verify <zip>
    python scripts/plugin_package.py release-check [--tag v1.2.3]
    python scripts/plugin_package.py catalog [--out dist]
    python scripts/plugin_package.py release [--tag v1.2.3] [--out dist]
    python scripts/plugin_package.py publish [--tag v1.2.3] [--out dist]

The package is a skills-only Agent Plugins 1.0.0 plugin: a root ``plugin.json``, the
explicitly invoked skills under ``skills/<name>/``, ``LICENSE`` and ``NOTICE.md``, plus
``.claude-plugin/plugin.json`` because Claude Code reads only that manifest. Its name and
license come from ``pyproject.toml``, its version from ``src/storytold_video/__init__.py``,
and every other file from the allowlist in ``plugin/plugin.toml``.

``dist`` stages the allowlisted files in a clean temporary folder, writes a ZIP with fixed
timestamps, modes and entry order, verifies the ZIP from a fresh extraction, then writes
``dist/<name>-<version>-plugin.zip`` and a local marketplace in ``dist/marketplace/``.
``release`` needs a clean git revision, checks that the dist ZIP is exactly what that
revision builds, and moves a staged bundle (see ``release_files``) into
``dist/release/<version>/``: a repeat with identical bytes succeeds, different bytes fail,
and a failed run leaves no partial bundle. The bundle also holds the local marketplace as
``<name>-<version>-marketplace.zip`` (for Codex). ``catalog`` writes the committed Claude Code
catalog ``.claude-plugin/marketplace.json``, which installs the version's plugin ZIP from its
GitHub release by URL, pinned by SHA-256; ``release`` refuses a catalog that does not.
``publish`` takes that bundle, built from the clean ``HEAD`` that is already on the remote's
``main``, tags ``v<version>`` there, pushes the tag and creates the GitHub release with the
bundle's files and the version's CHANGELOG.md section as notes; a published release with the same bytes is left alone, one
with different bytes is refused. Contracts and evidence: docs/PLUGIN_DISTRIBUTION.md.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
ROOT_SCHEMA_ID = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
SCHEMA_KEY = "agent-plugins-1_0_0"

ZIP_DATE = (1980, 1, 1, 0, 0, 0)
FILE_MODE = 0o644

GENERATED = ("plugin.json", ".claude-plugin/plugin.json")
REQUIRED = (*GENERATED, "LICENSE", "NOTICE.md")
TOP_LEVEL = {"plugin.json", ".claude-plugin", "LICENSE", "NOTICE.md", "skills"}
SKILL_RESOURCE_DIRS = {"references", "assets"}
SKILL_ADAPTERS = {"agents/openai.yaml"}
MANIFEST_KEYS = (
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
)

# Names a host would load as configuration, hooks, MCP servers or instructions. None may
# appear anywhere in the package: the plugin is skills only and the host owns MCP,
# permissions and lifecycle. Reverse-DNS folders (com.github.copilot/, ...) are
# per-host component namespaces and are refused too.
AUTOLOAD_NAMES = {
    "mcp.json",
    ".mcp.json",
    "mcp_config.json",
    "hooks.json",
    "lsp.json",
    ".lsp.json",
    "settings.json",
    "settings.local.json",
    "auth.json",
    "marketplace.json",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
}
AUTOLOAD_DIRS = {
    "hooks",
    "commands",
    "bin",
    "monitors",
    "output-styles",
    "themes",
    "workflows",
    "automations",
    ".codex-plugin",
    ".antigravity-plugin",
    ".plugin",
    ".github",
}
NAMESPACE_DIR = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")

SECRET_NAME = re.compile(
    r"(^|/)(\.env(\.[^/]*)?|\.netrc|\.npmrc|\.pypirc|id_(rsa|dsa|ecdsa|ed25519)(\.pub)?"
    r"|credentials[^/]*\.json|[^/]*service[-_]account[^/]*\.json|gcp-[^/]*\.json"
    r"|[^/]*\.(pem|key|p12|pfx|keystore|jks))$",
    re.IGNORECASE,
)
SECRET_CONTENT = (
    ("a private key", re.compile(rb"-----BEGIN [A-Z ]*" + rb"PRIVATE KEY-----")),
    ("an AWS access key", re.compile(rb"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("a GitHub token", re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{40,})")),
    ("an API key (sk-...)", re.compile(rb"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}")),
    ("a Slack token", re.compile(rb"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("a Google API key", re.compile(rb"\bAIza[0-9A-Za-z_-]{35}\b")),
)

# Agent Skills frontmatter, plus the two host fields every exported skill uses:
# disable-model-invocation (Claude Code, VS Code, Antigravity) and argument-hint.
# allowed-tools is refused: it pre-approves tools, a permission override.
SKILL_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SKILL_KEYS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "disable-model-invocation",
    "argument-hint",
}
CODEX_POLICY = {"policy": {"allow_implicit_invocation": False}}

MD_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
PLUGIN_ROOT_REF = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\s`\"')]+)")
CHECKOUT_REF = re.compile(
    r"`((?:docs|skills|src|scripts|tests|backlot|plugin|\.agents|\.claude|\.codex|\.cursor)"
    r"/[^`\s]*[^`\s/])`"
)
URL_PREFIXES = ("http://", "https://", "mailto:")


class PackageError(Exception):
    """The package, its sources or a release step failed a check."""


# ---- Source identity ----


@dataclass(frozen=True)
class Source:
    root: Path
    name: str
    version: str
    license: str
    config: dict

    @property
    def zip_name(self) -> str:
        return f"{self.name}-{self.version}-plugin.zip"

    @property
    def marketplace_zip_name(self) -> str:
        return f"{self.name}-{self.version}-marketplace.zip"


def _read_version(init_py: Path) -> str:
    tree = ast.parse(init_py.read_text(encoding="utf-8"), filename=str(init_py))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets
        ):
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                return node.value.value
    raise PackageError(f"{init_py}: no __version__ = '...' assignment")


def load_source(root: Path = ROOT) -> Source:
    root = root.resolve()
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    license_ = project.get("license")
    if not isinstance(license_, str):
        raise PackageError("pyproject.toml: [project] license must be an SPDX string")
    config = tomllib.loads((root / "plugin" / "plugin.toml").read_text(encoding="utf-8"))
    version = _read_version(root / "src" / "storytold_video" / "__init__.py")
    return Source(root, project["name"], version, license_, config)


def root_manifest(src: Source) -> dict:
    meta = src.config["plugin"]
    return {
        "$schema": ROOT_SCHEMA_ID,
        "name": src.name,
        "version": src.version,
        "description": meta["description"],
        "author": dict(meta["author"]),
        "homepage": meta["homepage"],
        "repository": meta["repository"],
        "license": src.license,
        "keywords": list(meta["keywords"]),
    }


def claude_manifest(src: Source) -> dict:
    return {key: value for key, value in root_manifest(src).items() if key != "$schema"}


def _dump_json(data: dict) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def load_json_strict(path: Path) -> dict:
    """Parse JSON, refusing duplicate keys at any depth."""

    def pairs(items):
        keys = [key for key, _ in items]
        duplicates = sorted({key for key in keys if keys.count(key) > 1})
        if duplicates:
            raise PackageError(f"{path.name}: duplicate JSON key(s) {duplicates}")
        return dict(items)

    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)
    except json.JSONDecodeError as exc:
        raise PackageError(f"{path.name}: invalid JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise PackageError(f"{path.name}: expected a JSON object")
    return data


def _yaml():
    try:
        import yaml
    except ModuleNotFoundError as exc:  # pragma: no cover - the package depends on PyYAML
        raise PackageError("PyYAML is missing: run `make setup` first") from exc
    return yaml


def _schema(src: Source) -> dict:
    entry = src.config["schemas"][SCHEMA_KEY]
    path = _inside(src.root, entry["path"], "schema path")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != entry["sha256"]:
        raise PackageError(f"{entry['path']}: SHA-256 {digest} is not the pinned {entry['sha256']}")
    schema = json.loads(path.read_text(encoding="utf-8"))
    if schema.get("$id") != entry["id"] or entry["id"] != ROOT_SCHEMA_ID:
        raise PackageError(f"{entry['path']}: $id {schema.get('$id')!r} is not {ROOT_SCHEMA_ID}")
    return schema


def _inside(root: Path, rel: str, what: str) -> Path:
    if not rel or Path(rel).is_absolute() or "\\" in rel or ".." in PurePosixPath(rel).parts:
        raise PackageError(f"{what} {rel!r} must be a relative path inside {root}")
    path = root / rel
    if root not in path.resolve().parents:
        raise PackageError(f"{what} {rel!r} resolves outside {root}")
    return path


# ---- Package rules ----


def check_package_path(rel: str) -> None:
    """Refuse a package path that is unsafe, unexpected or a host auto-load location."""
    parts = rel.split("/")
    if (
        not rel
        or rel.startswith("/")
        or "\\" in rel
        or re.match(r"^[A-Za-z]:", rel)
        or any(part in ("", ".", "..") for part in parts)
        or any(ord(ch) < 32 for ch in rel)
    ):
        raise PackageError(f"unsafe package path {rel!r} (absolute, traversal or malformed)")
    for index, part in enumerate(parts):
        is_dir = index < len(parts) - 1
        if part in AUTOLOAD_NAMES or (
            is_dir and (part in AUTOLOAD_DIRS or NAMESPACE_DIR.match(part))
        ):
            raise PackageError(f"{rel}: {part!r} is host configuration a plugin may not ship")
    if SECRET_NAME.search(rel):
        raise PackageError(f"{rel}: looks like a credentials file")
    top = parts[0]
    if top not in TOP_LEVEL:
        raise PackageError(f"{rel}: {top!r} is not an allowed top-level entry")
    if top == ".claude-plugin" and rel != ".claude-plugin/plugin.json":
        raise PackageError(f"{rel}: .claude-plugin/ holds only plugin.json")
    if top in ("plugin.json", "LICENSE", "NOTICE.md") and len(parts) != 1:
        raise PackageError(f"{rel}: {top} must be a file at the package root")
    if top == "skills":
        inner = "/".join(parts[2:])
        allowed = (
            inner == "SKILL.md"
            or inner in SKILL_ADAPTERS
            or (len(parts) >= 4 and parts[2] in SKILL_RESOURCE_DIRS)
        )
        if len(parts) < 3 or not allowed:
            raise PackageError(
                f"{rel}: a skill holds SKILL.md, agents/openai.yaml, references/ and assets/ only"
            )


def _scan_secrets(rel: str, data: bytes) -> None:
    for label, pattern in SECRET_CONTENT:
        if pattern.search(data):
            raise PackageError(f"{rel}: contains what looks like {label}")


def _frontmatter(rel: str, text: str) -> dict:
    if not text.startswith("---\n"):
        raise PackageError(f"{rel}: SKILL.md must start with YAML frontmatter")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise PackageError(f"{rel}: unterminated frontmatter")
    data = _yaml().safe_load(text[4:end])
    if not isinstance(data, dict):
        raise PackageError(f"{rel}: frontmatter must be a mapping")
    return data


def _check_skill(pkg: Path, skill_dir: Path) -> None:
    name = skill_dir.name
    rel = f"skills/{name}/SKILL.md"
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise PackageError(f"skills/{name}: missing SKILL.md")
    text = skill_md.read_text(encoding="utf-8")
    meta = _frontmatter(rel, text)
    unknown = sorted(set(meta) - SKILL_KEYS)
    if unknown:
        raise PackageError(f"{rel}: frontmatter field(s) {unknown} are not allowed")
    if meta.get("name") != name:
        raise PackageError(f"{rel}: name {meta.get('name')!r} must equal its folder {name!r}")
    if not (SKILL_NAME.match(name) and len(name) <= 64):
        raise PackageError(f"{rel}: {name!r} is not a valid Agent Skills name")
    description = meta.get("description")
    if not isinstance(description, str) or not 1 <= len(description) <= 1024:
        raise PackageError(f"{rel}: description must be 1-1024 characters")
    compatibility = meta.get("compatibility", "")
    if not isinstance(compatibility, str) or len(compatibility) > 500:
        raise PackageError(f"{rel}: compatibility must be at most 500 characters")
    metadata = meta.get("metadata", {})
    if not isinstance(metadata, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in metadata.items()
    ):
        raise PackageError(f"{rel}: metadata must map strings to strings")
    if meta.get("disable-model-invocation") is not True:
        raise PackageError(f"{rel}: exported skills are explicitly invoked only")
    if len(text.splitlines()) > 500:
        raise PackageError(f"{rel}: SKILL.md must stay under 500 lines")

    policy = skill_dir / "agents" / "openai.yaml"
    if not policy.is_file():
        raise PackageError(f"skills/{name}: missing agents/openai.yaml (Codex invocation policy)")
    if _yaml().safe_load(policy.read_text(encoding="utf-8")) != CODEX_POLICY:
        raise PackageError(
            f"skills/{name}/agents/openai.yaml: must be exactly "
            "policy.allow_implicit_invocation: false"
        )

    for doc in sorted(skill_dir.rglob("*.md")):
        _check_references(pkg, skill_dir, doc)


def _check_references(pkg: Path, skill_dir: Path, doc: Path) -> None:
    """Every local file a skill document points at must ship in the package."""
    rel = doc.relative_to(pkg).as_posix()
    text = doc.read_text(encoding="utf-8")
    for target in MD_LINK.findall(text):
        target = target.split("#", 1)[0]
        if not target or target.startswith(URL_PREFIXES):
            continue
        if target.startswith("/") or "\\" in target or re.match(r"^[A-Za-z]:", target):
            raise PackageError(f"{rel}: link {target!r} is an absolute path")
        resolved = Path(os.path.normpath(doc.parent / target))
        if skill_dir not in resolved.parents:
            raise PackageError(f"{rel}: link {target!r} leaves the skill folder")
        if not resolved.is_file():
            raise PackageError(f"{rel}: link {target!r} is missing from the package")
    for target in PLUGIN_ROOT_REF.findall(text):
        if not (pkg / target).is_file() or ".." in PurePosixPath(target).parts:
            raise PackageError(f"{rel}: ${{CLAUDE_PLUGIN_ROOT}}/{target} is missing")
    for target in CHECKOUT_REF.findall(text):
        if not (pkg / target).exists():
            raise PackageError(
                f"{rel}: cites {target}, a checkout path that is missing from the package"
            )


def _check_manifests(pkg: Path, src: Source) -> None:
    root = load_json_strict(pkg / "plugin.json")
    claude = load_json_strict(pkg / ".claude-plugin" / "plugin.json")
    try:
        import jsonschema
    except ModuleNotFoundError as exc:  # pragma: no cover - the package depends on jsonschema
        raise PackageError("jsonschema is missing: run `make setup` first") from exc
    errors = sorted(
        jsonschema.Draft202012Validator(_schema(src)).iter_errors(root), key=lambda e: e.path
    )
    if errors:
        raise PackageError(f"plugin.json: {errors[0].message}")
    if root.get("$schema") != ROOT_SCHEMA_ID:
        raise PackageError(f"plugin.json: $schema must be exactly {ROOT_SCHEMA_ID}")
    # Skills only: no extensions, component paths, MCP servers, hooks or settings.
    extra = sorted(set(root) - {"$schema", *MANIFEST_KEYS})
    if extra:
        raise PackageError(f"plugin.json: unexpected field(s) {extra}")
    extra = sorted(set(claude) - set(MANIFEST_KEYS))
    if extra:
        raise PackageError(f".claude-plugin/plugin.json: unexpected field(s) {extra}")
    expected = {"name": src.name, "version": src.version, "license": src.license}
    for key, value in expected.items():
        if root.get(key) != value:
            raise PackageError(f"plugin.json: {key} {root.get(key)!r} is not {value!r}")
    if {k: v for k, v in root.items() if k != "$schema"} != claude:
        raise PackageError("plugin.json and .claude-plugin/plugin.json disagree")
    if re.search(r"[\s@:/\\]", claude["name"]):
        raise PackageError(".claude-plugin/plugin.json: name has a space, @, : or slash")


def file_record(rel: str, data: bytes) -> dict:
    return {
        "path": rel,
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
        "mode": f"{FILE_MODE:04o}",
    }


def validate_package(pkg: Path, src: Source) -> list[dict]:
    """Check a package folder completely and return its sorted file inventory."""
    pkg = pkg.resolve()
    records = []
    for dirpath, dirnames, filenames in os.walk(pkg):
        here = Path(dirpath)
        for name in dirnames:
            if (here / name).is_symlink():
                raise PackageError(f"{(here / name).relative_to(pkg).as_posix()}: symlink")
        for name in filenames:
            path = here / name
            rel = path.relative_to(pkg).as_posix()
            if not stat.S_ISREG(path.lstat().st_mode):
                raise PackageError(f"{rel}: not a regular file (symlinks are refused)")
            check_package_path(rel)
            data = path.read_bytes()
            _scan_secrets(rel, data)
            records.append(file_record(rel, data))
    records.sort(key=lambda r: r["path"])
    paths = [r["path"] for r in records]
    folded = [p.casefold() for p in paths]
    if len(set(folded)) != len(folded):
        clash = sorted({p for p in paths if folded.count(p.casefold()) > 1})
        raise PackageError(f"paths that differ only in case: {clash}")
    missing = [p for p in REQUIRED if p not in paths]
    if missing:
        raise PackageError(f"package is missing {missing}")
    _check_manifests(pkg, src)
    skills = sorted(p for p in (pkg / "skills").iterdir()) if (pkg / "skills").is_dir() else []
    if not skills:
        raise PackageError("package exports no skills")
    for skill_dir in skills:
        if not skill_dir.is_dir():
            raise PackageError(f"skills/{skill_dir.name}: skills/ holds skill folders only")
        _check_skill(pkg, skill_dir)
    return records


# ---- Build ----


def stage(src: Source, dest: Path) -> list[dict]:
    """Copy the allowlisted files and write the manifests into the empty folder ``dest``."""
    seen: dict[str, str] = {}
    for source_rel, package_rel in src.config["files"].items():
        check_package_path(package_rel)
        if package_rel in GENERATED:
            raise PackageError(f"{package_rel} is generated; remove it from [files]")
        if package_rel.casefold() in seen:
            raise PackageError(f"[files] maps two sources to {package_rel!r}")
        seen[package_rel.casefold()] = source_rel
        source = _inside(src.root, source_rel, "[files] source")
        mode = source.lstat().st_mode if source.exists() or source.is_symlink() else None
        if mode is None:
            raise PackageError(f"[files] source {source_rel} does not exist")
        if not stat.S_ISREG(mode):
            raise PackageError(f"[files] source {source_rel} is not a regular file (symlink?)")
        target = dest / package_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    for rel, data in (
        ("plugin.json", root_manifest(src)),
        (".claude-plugin/plugin.json", claude_manifest(src)),
    ):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(_dump_json(data))
    for path in dest.rglob("*"):
        path.chmod(0o755 if path.is_dir() else FILE_MODE)
    return validate_package(dest, src)


def write_zip(pkg: Path, records: list[dict], zip_path: Path) -> None:
    """A reproducible ZIP: sorted entries, fixed timestamps and modes, no folder entries."""
    with zipfile.ZipFile(zip_path, "w") as archive:
        for record in records:
            info = zipfile.ZipInfo(record["path"], date_time=ZIP_DATE)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | FILE_MODE) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, (pkg / record["path"]).read_bytes(), compresslevel=9)


def extract_zip(
    zip_path: Path, dest: Path, check: Callable[[str], None] = check_package_path
) -> None:
    """Extract after checking every entry; refuses links, folders-as-files and traversal."""
    with zipfile.ZipFile(zip_path) as archive:
        names = archive.namelist()
        # Case-folded, so entries that collide on a case-insensitive file system are refused
        # before one silently overwrites the other.
        if len({name.casefold() for name in names}) != len(names):
            raise PackageError(f"{zip_path.name}: duplicate or case-colliding entries")
        for info in archive.infolist():
            if info.is_dir():
                continue
            check(info.filename)
            kind = (info.external_attr >> 16) & 0o170000
            if kind and kind != stat.S_IFREG:
                raise PackageError(f"{zip_path.name}: {info.filename} is not a regular file")
            target = dest / info.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(info))


def verify_zip(zip_path: Path, src: Source) -> list[dict]:
    """Extract into a fresh temporary folder and check the result as a package."""
    with tempfile.TemporaryDirectory(prefix="storytold-plugin-verify-") as tmp:
        extract_zip(zip_path, Path(tmp))
        return validate_package(Path(tmp), src)


def build_zip(src: Source, zip_path: Path) -> list[dict]:
    """Stage, archive and verify; ``zip_path`` appears only once everything passed."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    partial = zip_path.with_name(f".{zip_path.name}.partial")
    try:
        with tempfile.TemporaryDirectory(prefix="storytold-plugin-stage-") as tmp:
            records = stage(src, Path(tmp))
            write_zip(Path(tmp), records, partial)
        if verify_zip(partial, src) != records:
            raise PackageError("the extracted ZIP does not match the staged package")
        os.replace(partial, zip_path)
        return records
    finally:
        partial.unlink(missing_ok=True)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---- Local marketplace ----


def marketplace_catalogs(src: Source) -> dict[str, dict]:
    market = src.config["marketplace"]
    plugin_path = f"./plugins/{src.name}"
    description = src.config["plugin"]["description"]
    return {
        ".claude-plugin/marketplace.json": {
            "name": market["name"],
            "owner": {"name": market["owner"]["name"]},
            "description": market["description"],
            "plugins": [
                {
                    "name": src.name,
                    "source": plugin_path,
                    "description": description,
                    "version": src.version,
                }
            ],
        },
        ".agents/plugins/marketplace.json": {
            "name": market["name"],
            "interface": {"displayName": market["description"]},
            "plugins": [
                {
                    "name": src.name,
                    "source": {"source": "local", "path": plugin_path},
                    "policy": {
                        "installation": market["codex_installation"],
                        "authentication": market["codex_authentication"],
                    },
                    "category": market["codex_category"],
                }
            ],
        },
    }


def check_marketplace(root: Path, src: Source) -> None:
    """Each catalog entry must resolve inside the marketplace to this exact plugin."""
    for rel in marketplace_catalogs(src):
        catalog = load_json_strict(root / rel)
        for entry in catalog.get("plugins", []):
            source = entry["source"]
            path = source if isinstance(source, str) else source.get("path", "")
            if not path.startswith("./") or ".." in PurePosixPath(path).parts:
                raise PackageError(f"{rel}: source {path!r} must start with ./ and stay inside")
            plugin_dir = (root / path).resolve()
            if root.resolve() not in plugin_dir.parents:
                raise PackageError(f"{rel}: source {path!r} resolves outside the marketplace")
            if not (plugin_dir / "plugin.json").is_file():
                raise PackageError(f"{rel}: source {path!r} holds no plugin.json")
            manifest = load_json_strict(plugin_dir / "plugin.json")
            if (
                entry["name"] != manifest["name"]
                or entry.get("version", src.version) != (manifest["version"])
            ):
                raise PackageError(f"{rel}: entry {entry['name']!r} disagrees with its plugin")
            validate_package(plugin_dir, src)


def write_marketplace(src: Source, zip_path: Path, dest: Path) -> None:
    partial = dest.with_name(f".{dest.name}.partial")
    shutil.rmtree(partial, ignore_errors=True)
    try:
        extract_zip(zip_path, partial / "plugins" / src.name)
        for rel, catalog in marketplace_catalogs(src).items():
            (partial / rel).parent.mkdir(parents=True, exist_ok=True)
            (partial / rel).write_bytes(_dump_json(catalog))
        check_marketplace(partial, src)
        shutil.rmtree(dest, ignore_errors=True)
        os.replace(partial, dest)
    finally:
        shutil.rmtree(partial, ignore_errors=True)


def _marketplace_path_check(src: Source) -> Callable[[str], None]:
    """Entries of a marketplace ZIP: the two catalogs, and the plugin under plugins/<name>/."""
    catalogs = set(marketplace_catalogs(src))
    prefix = f"plugins/{src.name}/"

    def check(rel: str) -> None:
        if rel in catalogs:
            return
        if not rel.startswith(prefix):
            raise PackageError(f"{rel}: not part of the marketplace layout")
        check_package_path(rel[len(prefix) :])

    return check


def _folder_records(root: Path) -> list[dict]:
    records = [
        file_record(p.relative_to(root).as_posix(), p.read_bytes())
        for p in root.rglob("*")
        if p.is_file()
    ]
    return sorted(records, key=lambda r: r["path"])


def verify_marketplace_zip(zip_path: Path, src: Source) -> list[dict]:
    """Extract into a fresh folder: exactly the catalogs ``make dist`` writes and the plugin."""
    with tempfile.TemporaryDirectory(prefix="storytold-marketplace-verify-") as tmp:
        root = Path(tmp)
        extract_zip(zip_path, root, _marketplace_path_check(src))
        for rel, catalog in marketplace_catalogs(src).items():
            if not (root / rel).is_file() or (root / rel).read_bytes() != _dump_json(catalog):
                raise PackageError(f"{zip_path.name}: {rel} is not the catalog make dist writes")
        check_marketplace(root, src)
        return _folder_records(root)


def build_marketplace_zip(src: Source, plugin_zip: Path, zip_path: Path) -> list[dict]:
    """The local marketplace of ``plugin_zip`` as a reproducible ZIP, verified once written."""
    with tempfile.TemporaryDirectory(prefix="storytold-marketplace-stage-") as tmp:
        root = Path(tmp) / "marketplace"
        write_marketplace(src, plugin_zip, root)
        records = _folder_records(root)
        write_zip(root, records, zip_path)
    if verify_marketplace_zip(zip_path, src) != records:
        raise PackageError(f"{zip_path.name}: the extracted ZIP does not match the marketplace")
    return records


# ---- Release ----


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if result.returncode != 0:
        raise PackageError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def release_preflight(src: Source, tag: str | None) -> str:
    """The source revision of a release: HEAD of a clean checkout, matching ``tag``."""
    if _git(src.root, "rev-parse", "--is-inside-work-tree") != "true":
        raise PackageError(f"{src.root} is not a git checkout")
    dirty = _git(src.root, "status", "--porcelain", "--untracked-files=normal")
    if dirty:
        raise PackageError(
            "a release needs a clean source revision; commit or stash first:\n" + dirty
        )
    revision = _git(src.root, "rev-parse", "HEAD")
    if tag:
        if tag not in (src.version, f"v{src.version}"):
            raise PackageError(f"tag {tag!r} does not match version {src.version}")
        tagged = subprocess.run(
            ["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}"],
            cwd=src.root,
            capture_output=True,
            text=True,
        ).stdout.strip()
        if tagged and tagged != revision:
            raise PackageError(f"tag {tag} points at {tagged[:12]}, not HEAD {revision[:12]}")
    return revision


# The Claude Code catalog of the released plugin, committed at the checkout root so that
# `claude plugin marketplace add <owner>/<repo>` finds it (Claude Code clones every
# github.com URL as a repository, so a catalog uploaded as a release asset can't be added).
REPO_CATALOG = ".claude-plugin/marketplace.json"


def release_files(src: Source) -> tuple[str, ...]:
    """Every file of a release bundle, in ``SHA256SUMS`` order (``SHA256SUMS`` last)."""
    return (src.zip_name, src.marketplace_zip_name, "release.json", "SHA256SUMS")


def release_url(src: Source, name: str) -> str:
    """Where the GitHub release ``v<version>`` serves the asset ``name``."""
    slug = github_slug(src.config["plugin"]["repository"])
    return f"https://github.com/{slug}/releases/download/v{src.version}/{name}"


def release_catalog(src: Source, zip_path: Path) -> dict:
    """The Claude Code catalog that installs ``zip_path`` from its release, pinned by SHA-256."""
    return {
        "name": src.config["release"]["catalog_name"],
        "owner": {"name": src.config["marketplace"]["owner"]["name"]},
        "description": src.config["release"]["catalog_description"],
        "plugins": [
            {
                "name": src.name,
                "source": {
                    "source": "archive",
                    "url": release_url(src, zip_path.name),
                    "sha256": sha256_file(zip_path),
                },
                "description": src.config["plugin"]["description"],
                "version": src.version,
            }
        ],
    }


def write_release_catalog(src: Source, zip_path: Path) -> Path:
    """Write the committed catalog for the release of ``zip_path``."""
    path = src.root / REPO_CATALOG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_dump_json(release_catalog(src, zip_path)))
    return path


def check_release_catalog(src: Source, zip_path: Path) -> None:
    """The committed catalog must install exactly ``zip_path`` from this version's release."""
    path = src.root / REPO_CATALOG
    expected = release_catalog(src, zip_path)
    if not path.is_file() or load_json_strict(path) != expected:
        raise PackageError(
            f"{REPO_CATALOG} does not install {zip_path.name} from "
            f"{release_url(src, zip_path.name)}: run make release-catalog and commit it"
        )


def release_manifest(
    src: Source, revision: str, bundle: Path, records: list[dict], market_records: list[dict]
) -> dict:
    zip_path = bundle / src.zip_name
    market_zip = bundle / src.marketplace_zip_name
    return {
        "format": 1,
        "name": src.name,
        "version": src.version,
        "source": {
            "repository": src.config["plugin"]["repository"],
            "revision": revision,
            "committed": _git(src.root, "show", "-s", "--format=%cI", revision),
        },
        "artifacts": [
            {
                "name": zip_path.name,
                "sha256": sha256_file(zip_path),
                "size": zip_path.stat().st_size,
                "layout": "Agent Plugins 1.0.0 plugin root at the archive root, "
                "plus .claude-plugin/plugin.json for Claude Code",
                "files": records,
            },
            {
                "name": market_zip.name,
                "sha256": sha256_file(market_zip),
                "size": market_zip.stat().st_size,
                "layout": "Claude Code and Codex marketplace root: "
                ".claude-plugin/marketplace.json, .agents/plugins/marketplace.json and the "
                f"plugin ZIP extracted into plugins/{src.name}/",
                "files": market_records,
            },
        ],
        "routes": src.config["routes"],
    }


def _same_tree(a: Path, b: Path) -> bool:
    def listing(root: Path) -> dict[str, str]:
        return {
            p.relative_to(root).as_posix(): sha256_file(p) for p in root.rglob("*") if p.is_file()
        }

    return listing(a) == listing(b)


def release(src: Source, out: Path, tag: str | None) -> Path:
    revision = release_preflight(src, tag)
    zip_path = out / src.zip_name
    if not zip_path.is_file():
        raise PackageError(f"{zip_path} is missing: run make dist first")
    records = verify_zip(zip_path, src)
    with tempfile.TemporaryDirectory(prefix="storytold-plugin-rebuild-") as tmp:
        rebuilt = Path(tmp) / src.zip_name
        build_zip(src, rebuilt)
        if rebuilt.read_bytes() != zip_path.read_bytes():
            raise PackageError(f"{zip_path.name} is not what {revision[:12]} builds: run make dist")

    releases = out / "release"
    releases.mkdir(parents=True, exist_ok=True)
    final = releases / src.version
    staging = Path(tempfile.mkdtemp(prefix=f".staging-{src.version}-", dir=releases))
    try:
        shutil.copyfile(zip_path, staging / zip_path.name)
        market_records = build_marketplace_zip(
            src, staging / zip_path.name, staging / src.marketplace_zip_name
        )
        manifest = release_manifest(src, revision, staging, records, market_records)
        (staging / "release.json").write_bytes(_dump_json(manifest))
        sums = "".join(
            f"{sha256_file(staging / name)}  {name}\n" for name in release_files(src)[:-1]
        )
        (staging / "SHA256SUMS").write_text(sums, encoding="utf-8")
        for name in release_files(src):
            (staging / name).chmod(FILE_MODE)
        verify_checksums(staging)
        verify_zip(staging / zip_path.name, src)
        verify_marketplace_zip(staging / src.marketplace_zip_name, src)
        check_release_catalog(src, staging / zip_path.name)
        if final.exists():
            if _same_tree(staging, final):
                print(f"==> {final} already holds these exact artifacts; nothing to do.")
                return final
            raise PackageError(f"{final} already holds different bytes; it was left unchanged")
        os.rename(staging, final)
        return final
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def verify_checksums(bundle: Path) -> None:
    for line in (bundle / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if sha256_file(bundle / name) != digest:
            raise PackageError(f"{bundle.name}/{name}: checksum mismatch")


# ---- Publishing ----

_CHANGELOG_LINK = re.compile(r"^\[[^\]]+\]: ")


def changelog_notes(path: Path, version: str) -> str:
    """The body of the ``## [<version>] - YYYY-MM-DD`` section of a Keep a Changelog file."""
    if not path.is_file():
        raise PackageError(f"{path.name} is missing")
    heading = re.compile(rf"^## \[{re.escape(version)}\] - \d{{4}}-\d{{2}}-\d{{2}}\s*$")
    lines = path.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if heading.match(line):
            body = []
            for following in lines[i + 1 :]:
                if following.startswith("## ") or _CHANGELOG_LINK.match(following):
                    break
                body.append(following)
            notes = "\n".join(body).strip()
            if not notes:
                raise PackageError(f"{path.name}: the {version} section is empty")
            return notes + "\n"
    raise PackageError(
        f"{path.name} has no '## [{version}] - YYYY-MM-DD' section: "
        "move the Unreleased entries under it first"
    )


def github_slug(url: str) -> str:
    """``owner/name`` of a GitHub repository URL (HTTPS or SSH)."""
    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
        r"([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?",
        url.strip(),
    )
    if not match:
        raise PackageError(f"{url!r} is not a GitHub repository URL")
    return f"{match[1]}/{match[2]}"


def check_remote(root: Path, remote: str, slug: str) -> None:
    """``remote`` must point at the repository plugin.toml names."""
    url = _git(root, "remote", "get-url", remote)
    if github_slug(url) != slug:
        raise PackageError(f"remote {remote!r} is {url}, not github.com/{slug}")


def _peeled_remote_tag(root: Path, remote: str, tag: str) -> str:
    refs = _git(root, "ls-remote", "--tags", remote, f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}")
    found = {}
    for line in refs.splitlines():
        sha, ref = line.split("\t", 1)
        found[ref] = sha
    return found.get(f"refs/tags/{tag}^{{}}") or found.get(f"refs/tags/{tag}", "")


def _run_gh(root: Path, *args: str) -> subprocess.CompletedProcess:
    if shutil.which("gh") is None:
        raise PackageError("the GitHub CLI (gh) is not installed: brew install gh")
    return subprocess.run(["gh", *args], cwd=root, capture_output=True, text=True)


def _check_published(gh, root: Path, slug: str, tag: str, bundle: Path, names) -> None:
    with tempfile.TemporaryDirectory(prefix="storytold-release-download-") as tmp:
        result = gh(root, "release", "download", tag, "--repo", slug, "--dir", tmp)
        if result.returncode != 0:
            raise PackageError(f"gh release download {tag} failed: {result.stderr.strip()}")
        published = sorted(p.name for p in Path(tmp).iterdir())
        if published != sorted(names):
            raise PackageError(f"release {tag} holds {published}, not {sorted(names)}")
        for name in names:
            if sha256_file(Path(tmp) / name) != sha256_file(bundle / name):
                raise PackageError(f"release {tag}: {name} differs from {_display(bundle)}")


def publish(
    src: Source,
    out: Path,
    tag: str | None,
    *,
    remote: str = "origin",
    gh: Callable[..., subprocess.CompletedProcess] = _run_gh,
) -> str:
    """Tag ``v<version>`` at HEAD, push it and publish the bundle as a GitHub release."""
    expected_tag = f"v{src.version}"
    tag = tag or expected_tag
    if tag != expected_tag:
        raise PackageError(f"a GitHub release of {src.version} is tagged {expected_tag}, not {tag}")
    revision = release_preflight(src, tag)
    bundle = out / "release" / src.version
    names = release_files(src)
    if not bundle.is_dir():
        raise PackageError(f"{_display(bundle)} is missing: run make release-bundle first")
    if sorted(p.name for p in bundle.iterdir()) != sorted(names):
        raise PackageError(f"{_display(bundle)} must hold exactly {', '.join(names)}")
    verify_checksums(bundle)
    check_release_catalog(src, bundle / src.zip_name)
    built_from = load_json_strict(bundle / "release.json")["source"]["revision"]
    if built_from != revision:
        raise PackageError(
            f"{_display(bundle)} was built from {built_from[:12]}, not HEAD {revision[:12]}"
        )
    notes = changelog_notes(src.root / "CHANGELOG.md", src.version)
    slug = github_slug(src.config["plugin"]["repository"])
    check_remote(src.root, remote, slug)

    _git(src.root, "fetch", "--quiet", remote, "main")
    on_main = subprocess.run(
        ["git", "merge-base", "--is-ancestor", revision, f"refs/remotes/{remote}/main"],
        cwd=src.root,
        capture_output=True,
    )
    if on_main.returncode != 0:
        raise PackageError(f"HEAD {revision[:12]} is not on {remote}/main: push main first")

    pushed = _peeled_remote_tag(src.root, remote, tag)
    if pushed and pushed != revision:
        raise PackageError(f"{remote} has {tag} at {pushed[:12]}, not HEAD {revision[:12]}")
    if not _git(src.root, "tag", "--list", tag):
        _git(src.root, "tag", "-a", tag, "-m", f"{src.name} {src.version}")
    if not pushed:
        # The pre-push hooks run here, as for any push.
        if subprocess.run(["git", "push", remote, f"refs/tags/{tag}"], cwd=src.root).returncode:
            raise PackageError(f"git push {remote} {tag} failed")

    view = gh(src.root, "release", "view", tag, "--repo", slug, "--json", "isDraft,url")
    if view.returncode == 0:
        info = json.loads(view.stdout)
        if info.get("isDraft"):
            raise PackageError(f"{tag} is a draft release on GitHub: publish or delete it there")
        _check_published(gh, src.root, slug, tag, bundle, names)
        print(f"==> {tag} is already published with these exact files; nothing to do.")
        return info.get("url", "")
    if "not found" not in view.stderr.lower():
        raise PackageError(f"gh release view {tag} failed: {view.stderr.strip()}")

    with tempfile.TemporaryDirectory(prefix="storytold-release-notes-") as tmp:
        notes_file = Path(tmp) / "notes.md"
        notes_file.write_text(notes, encoding="utf-8")
        created = gh(
            src.root,
            "release",
            "create",
            tag,
            "--repo",
            slug,
            "--verify-tag",
            "--title",
            f"{src.name} {src.version}",
            "--notes-file",
            str(notes_file),
            *(str(bundle / name) for name in names),
        )
    if created.returncode != 0:
        raise PackageError(f"gh release create {tag} failed: {created.stderr.strip()}")
    _check_published(gh, src.root, slug, tag, bundle, names)
    return created.stdout.strip()


# ---- CLI ----


def _display(path: Path) -> str:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return str(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)
    p_dist = sub.add_parser("dist", help="build and verify the plugin ZIP and local marketplace")
    p_dist.add_argument("--out", type=Path, default=None)
    p_verify = sub.add_parser("verify", help="verify a plugin ZIP from a fresh extraction")
    p_verify.add_argument("zip", type=Path)
    p_check = sub.add_parser("release-check", help="check the revision and tag for a release")
    p_check.add_argument("--tag", default=None)
    p_catalog = sub.add_parser("catalog", help=f"write {REPO_CATALOG} for this version")
    p_catalog.add_argument("--out", type=Path, default=None)
    p_release = sub.add_parser("release", help="write dist/release/<version>/")
    p_release.add_argument("--tag", default=None)
    p_release.add_argument("--out", type=Path, default=None)
    p_publish = sub.add_parser("publish", help="tag v<version> and publish the GitHub release")
    p_publish.add_argument("--tag", default=None)
    p_publish.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        src = load_source(args.root)
        out = getattr(args, "out", None) or src.root / "dist"
        if args.command == "dist":
            zip_path = out / src.zip_name
            records = build_zip(src, zip_path)
            write_marketplace(src, zip_path, out / "marketplace")
            print(f"==> Plugin package: {_display(zip_path)}")
            print(f"    sha256 {sha256_file(zip_path)}")
            print(f"    {len(records)} files, verified from a fresh extraction")
            print(f"==> Local marketplace: {_display(out / 'marketplace')}")
        elif args.command == "verify":
            records = verify_zip(args.zip, src)
            print(f"==> {_display(args.zip)}: {len(records)} files verified")
            print(f"    sha256 {sha256_file(args.zip)}")
        elif args.command == "release-check":
            revision = release_preflight(src, args.tag)
            print(f"==> Releasing {src.name} {src.version} from {revision}")
        elif args.command == "catalog":
            zip_path = out / src.zip_name
            if not zip_path.is_file():
                raise PackageError(f"{_display(zip_path)} is missing: run make dist first")
            verify_zip(zip_path, src)
            path = write_release_catalog(src, zip_path)
            print(f"==> Claude Code catalog: {_display(path)}")
            print(f"    installs {release_url(src, src.zip_name)}")
            print(f"    sha256 {sha256_file(zip_path)}")
        elif args.command == "release":
            final = release(src, out, args.tag)
            print(f"==> Release bundle: {_display(final)}")
            for line in (final / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
                print(f"    {line}")
        else:
            url = publish(src, out, args.tag)
            print(f"==> GitHub release: {url}")
    except PackageError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
