"""Build step: ship the production instructions in the wheel.

The agent guide, the docs it cites, ``skills/`` and ``.agents/skills/`` live at the
checkout root, outside the package, because the checkout reads them there. An installed
copy has no checkout, so this build step copies the files that
``[tool.storytold-video.library]`` in pyproject.toml selects into the wheel under
``storytold_video/library/``, at the same relative paths. ``storytold-video paths``
reports where that is.

Only repository content ships: in a git checkout, files git ignores are left out (local
notes, logs, keys), and a file whose name or content looks like a credential stops the
build, with the same rules as the plugin build (scripts/plugin_package.py).

Everything else about the build is declared in pyproject.toml. The sdist carries the
same files (they are listed as build_py sources), so a wheel built from it is complete.
An editable install copies nothing: it runs from the checkout, which is its own library.
"""

from __future__ import annotations

import os
import re
import subprocess
import tomllib
from pathlib import Path, PurePosixPath

from setuptools import setup
from setuptools.command.build_py import build_py

ROOT = Path(__file__).resolve().parent
LIBRARY_IN_PACKAGE = PurePosixPath("storytold_video") / "library"

# The plugin build's credential rules (scripts/plugin_package.py); a test keeps them equal.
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


def _shipped(rel: PurePosixPath, base: PurePosixPath) -> bool:
    """Skip dotfiles, caches and bytecode below an included folder."""
    inner = rel.parts[len(base.parts) :]
    return not any(
        part.startswith(".") or part == "__pycache__" for part in inner
    ) and rel.suffix not in (".pyc", ".pyo")


def _git(root: Path, *args: str, stdin: bytes | None = None) -> subprocess.CompletedProcess:
    # Without the GIT_* variables a hook may set, git finds the repository of ``root``.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        ["git", "-C", str(root), *args], input=stdin, capture_output=True, env=env, check=False
    )


def git_ignored(root: Path, rels: list[str]) -> set[str]:
    """The files among ``rels`` that git ignores, when ``root`` is this project's checkout.

    An sdist, or a folder git does not track, has no ignore rules to apply: its files were
    chosen when it was made. Tracked files are never reported, even if a rule matches them.
    """
    if not rels:
        return set()
    try:
        if _git(root, "ls-files", "--error-unmatch", "pyproject.toml").returncode != 0:
            return set()
        result = _git(root, "check-ignore", "-z", "--stdin", stdin="\0".join(rels).encode())
    except OSError:  # no git
        return set()
    if result.returncode not in (0, 1):  # 1: nothing ignored
        raise ValueError(f"git check-ignore failed in {root}: {result.stderr.decode().strip()}")
    return {p for p in result.stdout.decode().split("\0") if p}


def _refuse_credentials(root: Path, rel: str) -> None:
    if SECRET_NAME.search(rel):
        raise ValueError(f"library file {rel} is named like a credential")
    data = (root / rel).read_bytes()
    for what, pattern in SECRET_CONTENT:
        if pattern.search(data):
            raise ValueError(f"library file {rel} contains {what}")


def library_files(root: Path = ROOT) -> list[str]:
    """The checkout files the wheel carries, as sorted POSIX paths relative to ``root``."""
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    spec = config["tool"]["storytold-video"]["library"]
    excluded = [PurePosixPath(e) for e in spec.get("exclude", [])]
    found: set[str] = set()
    for entry in spec["include"]:
        base = PurePosixPath(entry)
        if base.is_absolute() or ".." in base.parts:
            raise ValueError(f"library entry {entry!r} must be a relative path in the checkout")
        path = root / base
        if path.is_symlink():
            raise ValueError(f"library entry {entry!r} is a symbolic link")
        if path.is_file():
            candidates = [base]
        elif path.is_dir():
            candidates = [
                PurePosixPath(p.relative_to(root).as_posix())
                for p in path.rglob("*")
                if p.is_file() or p.is_symlink()
            ]
        else:
            raise ValueError(f"library entry {entry!r} is missing from {root}")
        for rel in candidates:
            if any(rel == e or e in rel.parents for e in excluded):
                continue
            if not _shipped(rel, base if path.is_dir() else rel.parent):
                continue
            if (root / rel).is_symlink():
                raise ValueError(f"library file {rel} is a symbolic link")
            found.add(rel.as_posix())
    shipped = sorted(found - git_ignored(root, sorted(found)))
    for rel in shipped:
        _refuse_credentials(root, rel)
    return shipped


class BuildPyWithLibrary(build_py):
    """build_py that also copies the instruction library into the package."""

    def _library_targets(self) -> list[tuple[str, str]]:
        if self.editable_mode:
            return []
        base = Path(self.build_lib) / LIBRARY_IN_PACKAGE
        return [(rel, str(base / rel)) for rel in library_files()]

    def run(self) -> None:
        super().run()
        for rel, target in self._library_targets():
            self.mkpath(str(Path(target).parent))
            self.copy_file(str(ROOT / rel), target, preserve_mode=False)

    def get_outputs(self, include_bytecode: bool = True) -> list[str]:
        outputs = super().get_outputs(include_bytecode)
        return [*outputs, *(target for _, target in self._library_targets())]

    def get_source_files(self) -> list[str]:
        return [*super().get_source_files(), *library_files()]


if __name__ == "__main__":
    setup(cmdclass={"build_py": BuildPyWithLibrary})
