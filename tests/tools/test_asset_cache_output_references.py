"""A cache hit must report the materialized output, not an earlier destination."""

from pathlib import Path

import pytest

from storytold_video.tools.asset_cache import reset_default_asset_cache
from storytold_video.tools.base_tool import (
    BaseTool,
    Determinism,
    ToolResult,
    ToolRuntime,
    ToolTier,
    _result_from_cache,
)


@pytest.fixture(autouse=True)
def reset_owned_cache():
    reset_default_asset_cache()
    yield
    reset_default_asset_cache()


class _Keyer(BaseTool):
    """Deterministic single-output tool whose cache hit this exercises."""

    name = "output_reference_keyer"
    version = "1.0.0"
    tier = ToolTier.CORE
    determinism = Determinism.DETERMINISTIC
    runtime = ToolRuntime.LOCAL
    idempotency_key_fields = ["input_path", "bg_color"]

    def execute(self, inputs: dict) -> ToolResult:
        out = Path(inputs["output_path"])
        out.write_bytes(
            b"KEYED:" + Path(inputs["input_path"]).read_bytes() + inputs["bg_color"].encode()
        )
        return ToolResult(success=True, data={"output_path": str(out)}, artifacts=[str(out)])


def test_cache_hit_reports_restored_file_not_first_destination(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("STORYTOLD_VIDEO_ASSET_CACHE", "1")
    monkeypatch.setenv("STORYTOLD_VIDEO_ASSET_CACHE_DIR", str(tmp_path / "cache"))
    source = tmp_path / "source.bin"
    source.write_bytes(b"green")
    request = {"input_path": str(source), "bg_color": "#0E172A"}
    first_path, restored_path = tmp_path / "first.bin", tmp_path / "restored.bin"
    first = _Keyer().execute({**request, "output_path": str(first_path)})
    assert first.success, first.error
    original = first_path.read_bytes()
    first_path.unlink()
    restored = _Keyer().execute({**request, "output_path": str(restored_path)})
    assert restored.success, restored.error
    assert restored.from_cache
    assert restored_path.read_bytes() == original
    assert restored.artifacts == [str(restored_path)]
    assert Path(restored.data["output_path"]) == restored_path


@pytest.mark.parametrize("alias", ["outputs", "video_paths", "image_paths", "audio_paths"])
def test_single_output_aliases_rebind_without_rewriting_provenance(alias, tmp_path):
    old, new = str(tmp_path / "old.bin"), tmp_path / "new.bin"
    data = {
        "output": old,
        "output_path": old,
        alias: [old],
        "remote_outputs": ["https://example.invalid/media"],
        "source_url": "https://example.invalid/source",
        "input_path": "input.bin",
        "caption": old,
    }
    restored = {"data": data, "seed": 123, "model": "fixture"}
    result = _result_from_cache(restored, new)
    assert result.data["output"] == str(new)
    assert result.data["output_path"] == str(new)
    assert result.data[alias] == [str(new)]
    assert result.data["remote_outputs"] == data["remote_outputs"]
    assert result.data["source_url"] == data["source_url"]
    assert result.data["input_path"] == data["input_path"]
    assert result.data["caption"] == old
    assert data[alias] == [old]
    assert data["output"] == old
    assert result.seed == 123 and result.model == "fixture"


def test_nonmatching_or_multiple_output_entries_are_preserved(tmp_path):
    data = {
        "output": "old.mp4",
        "outputs": ["https://example.invalid/remote"],
        "video_paths": ["old.mp4", "another.mp4"],
    }
    result = _result_from_cache({"data": data}, tmp_path / "new.mp4")
    assert result.data["outputs"] == data["outputs"]
    assert result.data["video_paths"] == data["video_paths"]
