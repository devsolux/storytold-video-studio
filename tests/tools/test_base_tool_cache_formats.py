"""Local encoders must not restore a different container from the asset cache.

The contract is BaseTool's: the destination suffix is part of the cache key
because a local encoder picks its container from it. A fake encoder that
writes a container header chosen by suffix stands in, and an uncached run is
the oracle for what the destination must contain.
"""

from pathlib import Path

import pytest

from storytold_video.tools.asset_cache import reset_default_asset_cache
from storytold_video.tools.base_tool import BaseTool, Determinism, ToolResult, ToolRuntime, ToolTier

_HEADERS = {".wav": b"RIFF", ".mp3": b"ID3\x04", ".mp4": b"ftypisom", ".mkv": b"\x1aE\xdf\xa3"}


class _Encoder(BaseTool):
    name = "suffix_encoder"
    version = "1.0.0"
    tier = ToolTier.CORE
    determinism = Determinism.DETERMINISTIC
    runtime = ToolRuntime.LOCAL
    idempotency_key_fields = ["tracks"]

    def execute(self, inputs: dict) -> ToolResult:
        out = Path(inputs["output_path"])
        header = _HEADERS[out.suffix.lower()]
        out.write_bytes(header + b"".join(Path(t).read_bytes() for t in inputs["tracks"]))
        return ToolResult(success=True, data={"output": str(out)}, artifacts=[str(out)])


def _format(path: Path) -> bytes:
    data = path.read_bytes()
    return next(h for h in _HEADERS.values() if data.startswith(h))


@pytest.fixture
def enabled_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("STORYTOLD_VIDEO_ASSET_CACHE", "1")
    monkeypatch.setenv("STORYTOLD_VIDEO_ASSET_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("STORYTOLD_VIDEO_ASSET_CACHE_MAX_GB", "0.01")
    reset_default_asset_cache()
    yield
    reset_default_asset_cache()


@pytest.mark.parametrize(("first_suffix", "next_suffix"), [("wav", "mp3"), ("mp4", "mkv")])
def test_changed_container_renders_but_same_format_renames_hit(
    tmp_path, monkeypatch, enabled_cache, first_suffix, next_suffix
):
    source = tmp_path / "source.raw"
    source.write_bytes(b"samples")
    tool = _Encoder()
    inputs = {"tracks": [str(source)]}

    def execute(name, suffix):
        output = tmp_path / f"{name}.{suffix}"
        result = tool.execute({**inputs, "output_path": str(output)})
        assert result.success, result.error
        return output, result

    cold_path, cold = execute("cold", first_suffix)
    renamed_path, renamed = execute("renamed", first_suffix.upper())
    assert not cold.from_cache
    assert renamed.from_cache
    assert renamed_path.read_bytes() == cold_path.read_bytes()

    changed_path, changed = execute("changed", next_suffix)
    # Uncached execution is an independent container oracle.
    monkeypatch.setenv("STORYTOLD_VIDEO_ASSET_CACHE", "0")
    oracle_path, oracle = execute("oracle", next_suffix)
    assert not oracle.from_cache
    assert _format(oracle_path) == _HEADERS[f".{next_suffix}"]
    assert _format(changed_path) == _format(oracle_path)
    assert not changed.from_cache
    assert _format(changed_path) != _format(cold_path)


@pytest.mark.parametrize("output", [None, ""])
def test_key_api_accepts_absent_or_empty_destination(output):
    tool = _Encoder()
    assert tool.cache_key({}) == tool.cache_key({"output_path": output})
