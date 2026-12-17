"""Documented preflight must not restore cached files or overwrite outputs.

A deterministic file-writing tool that documents a ``dry_run`` input stands in.
The contract is BaseTool's, not the tool's.
"""

from pathlib import Path

import pytest

from storytold_video.tools.asset_cache import get_default_asset_cache, reset_default_asset_cache
from storytold_video.tools.base_tool import BaseTool, Determinism, ToolResult, ToolRuntime, ToolTier


class _Joiner(BaseTool):
    """Joins input files byte-wise; documents a dry_run preflight."""

    name = "dry_run_joiner"
    version = "1.0.0"
    tier = ToolTier.CORE
    determinism = Determinism.DETERMINISTIC
    runtime = ToolRuntime.LOCAL
    idempotency_key_fields = ["clips", "transition"]
    input_schema = {
        "type": "object",
        "properties": {
            "clips": {"type": "array", "items": {"type": "string"}},
            "transition": {"type": "string"},
            "output_path": {"type": "string"},
            "dry_run": {"type": "boolean"},
        },
    }

    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def execute(self, inputs: dict) -> ToolResult:
        if inputs.get("dry_run"):
            return ToolResult(
                success=True, data={"would_execute": True, "clip_count": len(inputs["clips"])}
            )
        self.calls += 1
        out = Path(inputs["output_path"])
        out.write_bytes(
            b"".join(Path(c).read_bytes() for c in inputs["clips"]) + f"#{self.calls}".encode()
        )
        return ToolResult(success=True, data={"output": str(out)}, artifacts=[str(out)])


@pytest.fixture(autouse=True)
def clean_owned_cache():
    reset_default_asset_cache()
    yield
    reset_default_asset_cache()


@pytest.mark.parametrize("existing_output", [False, True])
def test_dry_run_bypasses_cached_output(tmp_path, monkeypatch, existing_output):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("STORYTOLD_VIDEO_ASSET_CACHE", "1")
    monkeypatch.setenv("STORYTOLD_VIDEO_ASSET_CACHE_DIR", str(tmp_path / "cache"))
    clips = []
    for color in ("red", "blue"):
        source = tmp_path / f"{color}.bin"
        source.write_bytes(color.encode())
        clips.append(str(source))
    request = {"clips": clips, "transition": "cut"}
    first_path = tmp_path / "rendered.bin"
    first = _Joiner().execute({**request, "output_path": str(first_path)})
    assert first.success, first.error
    cache = get_default_asset_cache()
    original_manifest = cache.manifest_path.read_bytes()
    original_hits = cache.stats()["hits_this_session"]
    dry_path = tmp_path / "preflight.bin"
    original = None
    if existing_output:
        dry_path.write_bytes(Path(clips[1]).read_bytes())
        original = dry_path.read_bytes()
    tool = _Joiner()
    result = tool.execute({**request, "output_path": str(dry_path), "dry_run": True})
    assert result.success, result.error
    assert not result.from_cache
    assert result.artifacts == []
    assert result.data["would_execute"] is True
    assert result.data["clip_count"] == 2
    assert tool.calls == 0
    if existing_output:
        assert dry_path.read_bytes() == original
    else:
        assert not dry_path.exists()
    assert cache.manifest_path.read_bytes() == original_manifest
    assert cache.stats()["hits_this_session"] == original_hits
    restored_path = tmp_path / "normal-restored.bin"
    restorer = _Joiner()
    restored = restorer.execute({**request, "output_path": str(restored_path), "dry_run": False})
    assert restored.success and restored.from_cache
    assert restorer.calls == 0
    assert restored_path.read_bytes() == first_path.read_bytes()
