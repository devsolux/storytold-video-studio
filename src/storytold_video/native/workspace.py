"""Staged native workspaces: copy originals in, never edit them, prove they are unchanged.

Ported from Storytold v1.6.13 (MIT, commit 45a02ec38d2bbe64009db8aa262b6a2efebb07c6):
``storytold_tools/workspace.py`` (init/open/stage/verify_inputs/verify_artifact) and the
file helpers it relies on in ``storytold_tools/common.py`` (within, absolute, regular,
snapshot, child, create_new). Behaviour kept: new owner-only directories only, no
adoption of existing folders, staged copies read-only with a receipt per input,
no-clobber publication by hard link, symlink and hard-link refusal, change detection
during reads, and verification that claims only what it checked.

Deliberate differences, recorded so a future upstream review can compare:
- marker file ``.storytold-video-workspace.json`` (a Storytold workspace is not adopted);
- media staging limit raised from 128 MiB to 4 GiB because video sources are large
  (STAGE_LIMIT_MEDIA); JSON and text limits are unchanged;
- ``mp4/mov`` checks are delegated to ``lib.native.filmcraft.verify_export`` (ffprobe),
  which also enforces FilmCraft's offline-media placeholder rule.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import stat
import struct
import tempfile
import unicodedata
import uuid
import wave
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MARKER = ".storytold-video-workspace.json"
STAGE_LIMIT_MEDIA = 4 * 1024 * 1024 * 1024
MAX_JSON = 8 * 1024 * 1024
IS_WINDOWS = os.name == "nt"
PARTS = ("inputs", "outputs", "receipts")


class WorkspaceError(ValueError):
    """Expected validation failure, safe to show to the user."""


def require(condition: object, message: str) -> None:
    if not condition:
        raise WorkspaceError(message)


def encoded(value: Any) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()


def within(child: str | Path, parent: str | Path) -> bool:
    """Exclusion test under any spelling a case/normalization-insensitive volume accepts."""

    def folded(p: str | Path) -> tuple[str, ...]:
        return tuple(
            unicodedata.normalize("NFC", part).casefold() for part in Path(os.path.abspath(p)).parts
        )

    c, p = folded(child), folded(parent)
    return c[: len(p)] == p


def text(value: Any, label: str, limit: int = 512) -> str:
    require(
        isinstance(value, str) and 0 < len(value) <= limit,
        f"{label} must be non-empty text, <= {limit} characters",
    )
    require(
        not any(ord(c) < 32 or ord(c) == 127 for c in value), f"{label} contains control characters"
    )
    return value


def absolute(path: str | Path) -> Path:
    value = text(str(path), "path", 4096)
    require(not value.startswith(("//", "\\\\")), "network/UNC paths are not supported")
    result = Path(value)
    require(result.is_absolute(), "an absolute path is required")
    require(".." not in result.parts, "path traversal is not allowed")
    for node in [*reversed(result.parents), result]:  # no resolve(): it would hide symlinks
        try:
            st = node.lstat()
        except FileNotFoundError:
            continue
        require(not stat.S_ISLNK(st.st_mode), f"symlink path is not allowed: {node}")
        require(
            not getattr(st, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400),
            f"reparse/junction path is not allowed: {node}",
        )
    return result


def directory(path: str | Path) -> Path:
    p = absolute(path)
    require(p.is_dir(), f"missing directory: {p}")
    return p


def regular(path: str | Path, *, multiple_links: bool = True) -> Path:
    p = absolute(path)
    st = p.stat()
    require(stat.S_ISREG(st.st_mode), f"not a regular file: {p}")
    require(multiple_links or st.st_nlink == 1, f"hard-linked file is not allowed: {p}")
    return p


def snapshot(
    path: str | Path, *, limit: int = STAGE_LIMIT_MEDIA, sink: io.RawIOBase | None = None
) -> tuple[str, int]:
    """SHA-256 and size of a regular file, refusing files that change while read.

    When ``sink`` is given the bytes are streamed into it (staging copies large media
    without holding it in memory)."""
    p = regular(path)
    flags = (
        os.O_RDONLY
        | getattr(os, "O_BINARY", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    with os.fdopen(os.open(p, flags), "rb") as f:
        before = os.fstat(f.fileno())
        require(
            stat.S_ISREG(before.st_mode) and before.st_size <= limit,
            "file type or byte limit rejected",
        )
        h = hashlib.sha256()
        total = 0
        while chunk := f.read(1024 * 1024):
            total += len(chunk)
            require(total <= limit, "file byte limit exceeded during read")
            h.update(chunk)
            if sink is not None:
                sink.write(chunk)
        after = os.fstat(f.fileno())
        current = p.stat()
        require(
            (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "file changed during read",
        )
        require(
            (current.st_dev, current.st_ino) == (after.st_dev, after.st_ino),
            "file replaced during read",
        )
        require(total == before.st_size, "incomplete file read")
        return h.hexdigest(), total


def load_json(path: str | Path) -> Any:
    p = regular(absolute(path))
    require(p.stat().st_size <= MAX_JSON, "JSON byte limit exceeded")

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in items:
            require(k not in out, f"duplicate JSON key: {k}")
            out[k] = v
        return out

    try:
        return json.loads(p.read_bytes().decode(), object_pairs_hook=pairs)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise WorkspaceError("invalid UTF-8 JSON") from exc


def child(root: Path, relative: str) -> Path:
    text(relative, "relative path", 4096)
    require(
        "\\" not in relative and ":" not in relative,
        "portable relative paths must use forward slashes, without drives",
    )
    parts = relative.split("/")
    require(all(p not in {"", ".", ".."} for p in parts), "invalid relative path")
    candidate = absolute(root.joinpath(*parts))
    require(candidate.is_relative_to(root), "path escapes root")
    return candidate


def _publish(tmp: Path, dest: Path, mode: int) -> Path:
    try:
        if not IS_WINDOWS:
            tmp.chmod(mode)
        os.link(tmp, dest, follow_symlinks=False)  # no-clobber; never a rename fallback
    finally:
        tmp.unlink(missing_ok=True)
    if IS_WINDOWS:
        dest.chmod(mode)
    return dest


def create_new(path: Path, data: bytes, mode: int = 0o600) -> Path:
    p = absolute(path)
    directory(p.parent)
    require(not p.exists(), f"refusing to overwrite existing file: {p}")
    fd, name = tempfile.mkstemp(prefix=".stv-write-", dir=p.parent)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return _publish(Path(name), p, mode)


def init_workspace(root: str | Path) -> dict[str, Any]:
    root = absolute(root)
    directory(root.parent)
    require(
        not root.exists(), "workspace must be a new directory; existing folders are never adopted"
    )
    require(root != Path.home() and root != Path(root.anchor), "refusing home/filesystem root")
    root.mkdir(mode=0o700)
    for (
        part
    ) in PARTS:  # a partial failure leaves an incomplete directory; it never deletes user data
        (root / part).mkdir(mode=0o700)
    marker = {
        "schema_version": 1,
        "id": str(uuid.uuid4()),
        "created_at": datetime.now(UTC).isoformat(),
    }
    create_new(root / MARKER, encoded(marker))
    return {"root": str(root), "output_root": str(root / "outputs"), **marker}


def open_workspace(root: str | Path) -> dict[str, Any]:
    root = directory(root)
    marker = load_json(root / MARKER)
    require(
        isinstance(marker, dict) and set(marker) == {"schema_version", "id", "created_at"},
        "invalid workspace marker",
    )
    require(
        type(marker["schema_version"]) is int and marker["schema_version"] == 1,
        "unsupported workspace version",
    )
    require(
        isinstance(marker["id"], str) and str(uuid.UUID(marker["id"])) == marker["id"],
        "invalid workspace id",
    )
    require(
        datetime.fromisoformat(marker["created_at"]).tzinfo is not None,
        "workspace timestamp must include timezone",
    )
    for path in (root, *(root / p for p in PARTS)):
        directory(path)
        if not IS_WINDOWS:
            require(path.stat().st_mode & 0o077 == 0, "workspace directories must be owner-only")
    return marker


def stage(
    root: str | Path, source: str | Path, name: str | None = None, *, limit: int = STAGE_LIMIT_MEDIA
) -> dict[str, Any]:
    """Copy one original into ``inputs/`` (read-only) and write its receipt. Never moves or edits the original."""
    root = absolute(root)
    ws = open_workspace(root)
    source = regular(source)
    require(not within(source, root), "stage originals from outside this workspace")
    name = text(name or source.name, "staged filename", 255)
    require(
        "/" not in name and "\\" not in name and not name.startswith("."),
        "staged filename must be one visible basename",
    )
    dest = child(root / "inputs", name)
    require(not dest.exists(), f"refusing to overwrite existing file: {dest}")
    fd, tmp = tempfile.mkstemp(prefix=".stv-stage-", dir=dest.parent)
    try:
        with os.fdopen(fd, "wb") as sink:
            h, n = snapshot(source, limit=limit, sink=sink)
            sink.flush()
            os.fsync(sink.fileno())
        require(n > 0, "empty input")
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    _publish(Path(tmp), dest, 0o400)
    receipt = {
        "schema_version": 1,
        "kind": "staged_input",
        "workspace_id": ws["id"],
        "source": str(source),
        "staged_path": "inputs/" + name,
        "sha256": h,
        "bytes": n,
    }
    receipt_path = root / "receipts" / ("input-" + uuid.uuid4().hex + ".json")
    try:
        create_new(receipt_path, encoded(receipt))
    except (OSError, ValueError) as exc:
        raise WorkspaceError(
            f"copy preserved at {dest}; staging receipt failed, so staging is incomplete"
        ) from exc
    return {**receipt, "receipt": str(receipt_path), "os_immutable": False}


def verify_inputs(root: str | Path) -> dict[str, Any]:
    """Prove every staged copy and its original are byte-identical to the receipt."""
    root = absolute(root)
    ws = open_workspace(root)
    rows, tracked = [], set()
    receipts = sorted((root / "receipts").glob("input-*.json"))
    require(len(receipts) <= 4096, "input receipt count exceeds limit")
    for p in receipts:
        r = load_json(p)
        require(
            isinstance(r, dict)
            and set(r)
            == {
                "schema_version",
                "kind",
                "workspace_id",
                "source",
                "staged_path",
                "sha256",
                "bytes",
            },
            "invalid input receipt",
        )
        require(r["schema_version"] == 1 and r["kind"] == "staged_input", "invalid receipt")
        require(r["workspace_id"] == ws["id"], "cross-workspace input receipt")
        require(
            isinstance(r["sha256"], str) and re.fullmatch("[a-f0-9]{64}", r["sha256"]),
            "invalid receipt digest",
        )
        require(type(r["bytes"]) is int and r["bytes"] > 0, "invalid receipt size")
        require(
            isinstance(r["staged_path"], str)
            and r["staged_path"].startswith("inputs/")
            and len(r["staged_path"].split("/")) == 2,
            "staged input must be a basename in inputs/",
        )
        require(r["staged_path"] not in tracked, "duplicate receipt for one staged input")
        tracked.add(r["staged_path"])
        original = absolute(r["source"])
        require(not within(original, root), "original must remain outside workspace")
        for label, path in (("original", original), ("copy", child(root, r["staged_path"]))):
            h, n = snapshot(path)
            require((h, n) == (r["sha256"], r["bytes"]), f"{label} changed: {path.name}")
        rows.append({"staged_path": r["staged_path"], "unchanged": True})
    require(bool(rows), "no staged input receipts; nothing was checked")
    actual = set()
    for file in (root / "inputs").iterdir():
        regular(file, multiple_links=False)
        actual.add("inputs/" + file.name)
    require(
        actual == tracked,
        "staged input files and receipts differ; an input/receipt may be missing or untracked",
    )
    return {"schema_version": 1, "workspace_id": ws["id"], "inputs": rows, "all_unchanged": True}


def inspect_bytes(data: bytes, fmt: str) -> tuple[str, dict[str, Any]]:
    """Limited independent checks. Returns the check level; never claims fidelity."""
    if fmt == "json":
        return "parsed", {"json_type": type(json.loads(data.decode())).__name__}
    if fmt in {"txt", "md", "csv", "srt", "vtt"}:
        s = data.decode("utf-8")
        require("\x00" not in s, "NUL in text")
        return "utf8_only", {"characters": len(s)}
    if fmt == "wav":
        with wave.open(io.BytesIO(data), "rb") as f:
            channels, rate, frames = f.getnchannels(), f.getframerate(), f.getnframes()
            require(channels > 0 and rate > 0 and frames > 0, "invalid/empty WAV")
            require(
                len(f.readframes(frames)) == frames * channels * f.getsampwidth(), "truncated WAV"
            )
        return "parsed_pcm", {
            "channels": channels,
            "sample_rate": rate,
            "frames": frames,
            "duration_seconds": frames / rate,
        }
    if fmt == "png":
        require(
            len(data) >= 33 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR",
            "not PNG",
        )
        width, height = struct.unpack(">II", data[16:24])
        require(width > 0 and height > 0, "invalid PNG dimensions")
        return "signature_only", {"width": width, "height": height}
    if fmt in {"jpeg", "jpg"}:
        require(
            data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"), "missing JPEG markers"
        )
        return "signature_only", {}
    require(
        fmt == "bytes",
        "unsupported format; use bytes for a hash-only check, or verify_export for video",
    )
    return "hash_only", {}


def verify_artifact(
    root: str | Path, relative: str, fmt: str, expected_sha256: str | None = None
) -> dict[str, Any]:
    root = absolute(root)
    ws = open_workspace(root)
    require(relative.startswith("outputs/"), "only exported files in outputs/ may be verified")
    p = regular(child(root, relative), multiple_links=False)
    require(
        p.stat().st_size <= 128 * 1024 * 1024 or fmt == "bytes", "use verify_export for large media"
    )
    data = p.read_bytes()
    h = hashlib.sha256(data).hexdigest()
    require(len(data) > 0, "missing/empty output")
    if expected_sha256 is not None:  # an empty value must fail, not skip the digest check
        require(h == str(expected_sha256).strip().lower(), "artifact digest mismatch")
    try:
        level, facts = inspect_bytes(data, fmt)
    except (wave.Error, EOFError, UnicodeError, json.JSONDecodeError) as exc:
        raise WorkspaceError("invalid or unsupported artifact encoding") from exc
    return {
        "schema_version": 1,
        "workspace_id": ws["id"],
        "path": relative,
        "bytes": len(data),
        "sha256": h,
        "requested_checks_passed": True,
        "check_level": level,
        "facts": facts,
        "native_reopen_verified": False,
        "visual_review_verified": False,
        "format_fidelity_verified": False,
        "warnings": [
            "These checks do not prove edit correctness, safe active content, or format fidelity."
        ],
    }
