"""Asset cache and clip cache: stale fallback locks and manifest path confinement.

``filelock`` is not a dependency, so both caches serialize on an ``O_EXCL``
lock file. A process killed while holding it left the file behind and every
later cached call waited out the full timeout. And the asset cache trusted a
manifest row's ``file_name``, so eviction could delete, and restore could
copy, any path the row named.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

import storytold_video.tools.asset_cache as asset_cache
import storytold_video.tools.video.clip_cache as clip_cache
from storytold_video.tools.asset_cache import AssetCache, AssetCacheEntry
from storytold_video.tools.video.clip_cache import ClipCache


@pytest.fixture(params=["asset", "clip"])
def cache(request, monkeypatch, tmp_path):
    """Each cache on its O_EXCL fallback, whatever is installed."""
    if request.param == "asset":
        monkeypatch.setattr(asset_cache, "_HAVE_FILELOCK", False)
        return AssetCache(cache_dir=tmp_path / "cache")
    monkeypatch.setattr(clip_cache, "_HAVE_FILELOCK", False)
    return ClipCache(cache_dir=tmp_path / "cache")


def _dead_pid() -> int:
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


def _age(path: Path, seconds: float) -> None:
    past = time.time() - seconds
    os.utime(path, (past, past))


# ----------------------------------------------------------------------
# Stale locks
# ----------------------------------------------------------------------


@pytest.mark.skipif(os.name == "nt", reason="PID liveness is not probed on Windows")
def test_lock_left_by_a_dead_process_is_cleared(cache):
    cache.lock_path.write_text(f"{_dead_pid()} {socket.gethostname()} token\n")

    started = time.monotonic()
    with cache._locked(timeout=5.0):
        held = cache.lock_path.read_text()
    assert time.monotonic() - started < 2.0
    assert held.split()[0] == str(os.getpid())
    assert not cache.lock_path.exists()


def test_ownerless_lock_older_than_the_timeout_is_cleared(cache):
    cache.lock_path.write_text("")  # what the old fallback left behind
    _age(cache.lock_path, 120)

    started = time.monotonic()
    with cache._locked(timeout=5.0):
        pass
    assert time.monotonic() - started < 2.0
    assert not cache.lock_path.exists()


def test_fresh_ownerless_lock_is_waited_on_until_it_outlives_the_timeout(cache):
    cache.lock_path.write_text("")
    assert asset_cache._stale_lock_stat(cache.lock_path, max_age=60.0) is None

    started = time.monotonic()
    with cache._locked(timeout=0.5):
        pass
    assert time.monotonic() - started >= 0.4


def test_old_lock_held_by_a_live_process_is_still_respected(cache):
    cache.lock_path.write_text(f"{os.getpid()} {socket.gethostname()} someone-else\n")
    _age(cache.lock_path, 120)

    with pytest.raises(TimeoutError):
        with cache._locked(timeout=0.3):
            pass
    assert cache.lock_path.exists()


def test_public_calls_recover_from_a_stale_lock(cache, monkeypatch):
    cache.lock_path.write_text("")
    _age(cache.lock_path, 3600)

    started = time.monotonic()
    stats = cache.stats()
    assert stats["entry_count"] == 0
    assert time.monotonic() - started < 5.0


# ----------------------------------------------------------------------
# Asset cache manifest confinement
# ----------------------------------------------------------------------


def _write_manifest(cache: AssetCache, *entries: AssetCacheEntry) -> None:
    with open(cache.manifest_path, "w", encoding="utf-8") as f:
        for entry in entries:
            f.write(json.dumps(entry.to_dict()) + "\n")


def _entry(key: str, file_name: str, size: int = 10, at: float = 1.0) -> AssetCacheEntry:
    return AssetCacheEntry(
        key=key, file_name=file_name, size_bytes=size, added_at=at, last_access_at=at
    )


@pytest.mark.parametrize("file_name", ["../victim.bin", "VICTIM_ABS", "sub/../../victim.bin"])
def test_restore_never_copies_a_file_outside_the_cache(tmp_path, file_name):
    cache = AssetCache(cache_dir=tmp_path / "cache")
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"private bytes")
    name = str(victim) if file_name == "VICTIM_ABS" else file_name
    _write_manifest(cache, _entry("k" * 64, name))
    dest = tmp_path / "out" / "restored.bin"

    assert cache.try_restore("k" * 64, dest) is None
    assert not dest.exists()


def test_eviction_never_deletes_a_file_outside_the_cache(tmp_path):
    cache = AssetCache(cache_dir=tmp_path / "cache", max_total_bytes=100)
    victim = tmp_path / "victim.bin"
    victim.write_bytes(b"v" * 90)
    _write_manifest(cache, _entry("a" * 64, "../victim.bin", size=90, at=1.0))
    fresh = tmp_path / "fresh.bin"
    fresh.write_bytes(b"f" * 50)

    assert cache.store("b" * 64, fresh) is True

    assert victim.read_bytes() == b"v" * 90
    assert set(cache._read_manifest()) == {"b" * 64}


def test_store_does_not_treat_an_outside_file_as_already_cached(tmp_path):
    cache = AssetCache(cache_dir=tmp_path / "cache")
    (tmp_path / "victim.bin").write_bytes(b"x")
    _write_manifest(cache, _entry("c" * 64, "../victim.bin"))
    fresh = tmp_path / "fresh.bin"
    fresh.write_bytes(b"fresh")

    assert cache.store("c" * 64, fresh) is True

    entry = cache._read_manifest()["c" * 64]
    assert (cache.cache_dir / entry.file_name).read_bytes() == b"fresh"


@pytest.mark.parametrize("key", ["../escape", "a/b", ""])
def test_store_rejects_a_key_that_is_not_a_plain_file_name(tmp_path, key):
    cache = AssetCache(cache_dir=tmp_path / "cache")
    src = tmp_path / "src.bin"
    src.write_bytes(b"data")

    assert cache.store(key, src) is False
    assert not (tmp_path / "escape.bin").exists()
    assert cache._read_manifest() == {}
