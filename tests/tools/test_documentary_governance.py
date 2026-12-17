from __future__ import annotations

from pathlib import Path

from storytold_video.tools.base_tool import ToolStatus
from storytold_video.tools.tool_registry import ToolRegistry
from storytold_video.tools.video.corpus_builder import CorpusBuilder
from storytold_video.tools.video.direct_clip_search import DirectClipSearch
from storytold_video.tools.video.stock_sources import Candidate
from storytold_video.tools.video.video_compose import VideoCompose


class _DummySource:
    def __init__(self, name: str, available: bool) -> None:
        self.name = name
        self._available = available

    def is_available(self) -> bool:
        return self._available

    def search(self, query: str, filters):  # pragma: no cover - protocol stub
        return []

    def download(self, candidate, out_path: Path):  # pragma: no cover - protocol stub
        return out_path


def test_corpus_builder_reports_source_level_discoverability(monkeypatch):
    import storytold_video.tools.video.stock_sources as stock_sources

    monkeypatch.setattr(
        stock_sources,
        "all_sources",
        lambda: [_DummySource("pexels", False), _DummySource("archive_org", True)],
    )
    monkeypatch.setattr(
        stock_sources,
        "available_sources",
        lambda: [_DummySource("archive_org", True)],
    )
    monkeypatch.setattr(
        stock_sources,
        "source_catalog",
        lambda: [
            {"name": "pexels", "status": "unavailable"},
            {"name": "archive_org", "status": "available"},
        ],
    )
    monkeypatch.setattr(
        stock_sources,
        "source_summary",
        lambda: {
            "configured": 1,
            "total": 2,
            "available_source_names": ["archive_org"],
            "unavailable_source_names": ["pexels"],
        },
    )

    tool = CorpusBuilder()
    assert tool.get_status() == ToolStatus.DEGRADED

    info = tool.get_info()
    assert info["source_provider_summary"]["configured"] == 1
    assert info["source_provider_summary"]["total"] == 2
    assert {entry["name"] for entry in info["source_provider_menu"]} == {
        "pexels",
        "archive_org",
    }


def test_corpus_builder_rejects_unavailable_pinned_sources(
    monkeypatch, tmp_path, model_downloads_authorized
):
    import storytold_video.tools.video.stock_sources as stock_sources

    sources = {
        "pexels": _DummySource("pexels", False),
        "archive_org": _DummySource("archive_org", True),
    }

    monkeypatch.setattr(stock_sources, "all_sources", lambda: list(sources.values()))
    monkeypatch.setattr(
        stock_sources,
        "available_sources",
        lambda: [sources["archive_org"]],
    )
    monkeypatch.setattr(stock_sources, "get_source", lambda name: sources[name])
    monkeypatch.setattr(
        stock_sources,
        "source_summary",
        lambda: {
            "configured": 1,
            "total": 2,
            "available_source_names": ["archive_org"],
            "unavailable_source_names": ["pexels"],
        },
    )

    result = CorpusBuilder().execute(
        {
            "corpus_dir": str(tmp_path / "corpus"),
            "queries": [{"query": "rain at night"}],
            "sources": ["pexels"],
        }
    )

    assert not result.success
    assert "Requested stock sources are unavailable" in result.error
    assert "archive_org" in result.error


def _edit(runtime, **extra):
    edit = {
        "version": "1.0",
        "renderer_family": "documentary",
        "cuts": [{"id": "c1", "source": "x", "in_seconds": 0, "out_seconds": 2}],
        **extra,
    }
    if runtime is not None:
        edit["render_runtime"] = runtime
    return edit


def test_video_compose_surfaces_only_the_native_runtime():
    """Preflight sees one runtime: native FilmCraft."""
    from storytold_video.native.runtime_policy import NATIVE

    engines = VideoCompose().get_info()["render_engines"]
    assert set(engines) == {NATIVE}
    assert engines[NATIVE]["app"] == "filmcraft"


def test_video_compose_does_not_claim_native_readiness_itself(monkeypatch):
    """Regression (formerly: ffmpeg availability hardcoded True). get_info must
    not assert the runtime is ready: FilmCraft readiness comes only from the
    passive native status (preflight), never from a hardcoded flag."""
    import shutil

    monkeypatch.setattr(shutil, "which", lambda name: None)
    info = VideoCompose().get_info()
    assert info["render_engines"]["native"]["available"] is None
    assert "preflight" in info["render_engines"]["native"]["note"]


def test_video_compose_refuses_a_non_native_runtime(tmp_path):
    """Governance: an edit that names any runtime other than native is refused
    with a structured blocker; nothing is planned or swapped silently."""
    for runtime in ("bogus-runtime", "external"):
        result = VideoCompose().execute(
            {
                "operation": "plan",
                "edit_decisions": _edit(runtime),
                "asset_manifest": {"assets": [{"id": "x", "path": "missing.png"}]},
                "project_dir": str(tmp_path),
            }
        )
        assert not result.success
        assert runtime in (result.error or "")
        assert "render_runtime 'native'" in (result.error or "")
        assert result.data["blockers"] == [{"code": "unsupported_runtime"}]
        assert not (tmp_path / "renders" / "native_composition_plan.json").exists()


def test_video_compose_unknown_operation_does_not_run_an_engine(tmp_path):
    result = VideoCompose().execute(
        {
            "operation": "render",
            "edit_decisions": _edit("native"),
            "asset_manifest": {"assets": []},
            "output_path": str(tmp_path / "out.mp4"),
        }
    )
    assert not result.success
    assert "Unknown operation: render" in (result.error or "")
    assert not (tmp_path / "out.mp4").exists()


def test_video_compose_blocks_a_missing_render_runtime(tmp_path):
    result = VideoCompose().execute(
        {
            "operation": "plan",
            "edit_decisions": _edit(None),
            "asset_manifest": {"assets": []},
            "project_dir": str(tmp_path),
        }
    )
    assert not result.success
    assert "render_runtime must be 'native'" in (result.error or "")
    assert {
        "code": "runtime_missing",
        "message": "render_runtime must be 'native' (locked at proposal); got 'nothing'.",
    } in result.data["blockers"]


def test_provider_menu_preserves_tool_discovery_metadata(monkeypatch):
    import storytold_video.tools.video.stock_sources as stock_sources

    monkeypatch.setattr(stock_sources, "all_sources", lambda: [_DummySource("archive_org", True)])
    monkeypatch.setattr(
        stock_sources, "available_sources", lambda: [_DummySource("archive_org", True)]
    )
    monkeypatch.setattr(
        stock_sources,
        "source_catalog",
        lambda: [{"name": "archive_org", "status": "available"}],
    )
    monkeypatch.setattr(
        stock_sources,
        "source_summary",
        lambda: {
            "configured": 1,
            "total": 1,
            "available_source_names": ["archive_org"],
            "unavailable_source_names": [],
        },
    )

    registry = ToolRegistry()
    registry.register(CorpusBuilder())
    menu = registry.provider_menu()
    entry = menu["corpus_population"]["available"][0]

    assert entry["name"] == "corpus_builder"
    assert entry["source_provider_summary"]["configured"] == 1
    assert entry["source_provider_menu"][0]["name"] == "archive_org"


def test_direct_clip_search_honors_overall_timeout(monkeypatch, tmp_path):
    """F-13 regression: direct clip search must stop on its own deadline and
    return partial progress instead of relying on an external PTY interrupt."""
    import storytold_video.tools.video.direct_clip_search as direct_clip_search
    import storytold_video.tools.video.stock_sources as stock_sources

    class SlowSource(_DummySource):
        def search(self, query: str, filters):
            return [
                Candidate(
                    source=self.name,
                    source_id="slow-1",
                    source_url="https://example.test/slow-1",
                    download_url="https://example.test/slow-1.mp4",
                    kind="video",
                )
            ]

        def download(self, candidate, out_path: Path):
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(b"0" * 2048)
            return out_path

    source = SlowSource("slow_source", True)
    monkeypatch.setattr(stock_sources, "all_sources", lambda: [source])
    monkeypatch.setattr(stock_sources, "available_sources", lambda: [source])
    monkeypatch.setattr(
        stock_sources,
        "source_summary",
        lambda: {
            "configured": 1,
            "total": 1,
            "available_source_names": ["slow_source"],
            "unavailable_source_names": [],
        },
    )

    ticks = iter([0.0, 2.0, 2.0, 2.0])
    monkeypatch.setattr(direct_clip_search.time, "time", lambda: next(ticks, 2.0))

    result = DirectClipSearch().execute(
        {
            "output_dir": str(tmp_path / "clips"),
            "queries": [{"query": "foggy harbor", "slot_id": "sc5"}],
            "timeout_seconds": 1,
            "extract_thumbnails": False,
        }
    )

    assert not result.success
    assert "timed out" in (result.error or "").lower()
    assert result.data["timed_out"] is True
    assert result.data["phase"] in {"query", "search", "download"}
    assert result.data["clips"] == []


def test_direct_clip_search_times_out_streaming_download(monkeypatch, tmp_path):
    """F-13 regression: a streaming adapter download must not run past the
    tool-level deadline just because bytes keep arriving."""
    import requests

    import storytold_video.tools.video.direct_clip_search as direct_clip_search
    import storytold_video.tools.video.stock_sources as stock_sources

    clock = {"now": 0.0}

    class StreamingResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=1024):
            clock["now"] = 2.0
            yield b"0" * 2048

    class StreamingSource(_DummySource):
        def search(self, query: str, filters):
            return [
                Candidate(
                    source=self.name,
                    source_id="stream-1",
                    source_url="https://example.test/stream-1",
                    download_url="https://example.test/stream-1.mp4",
                    kind="video",
                )
            ]

        def download(self, candidate, out_path: Path):
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with requests.get(candidate.download_url, stream=True, timeout=300) as response:
                response.raise_for_status()
                with out_path.open("wb") as f:
                    for chunk in response.iter_content(chunk_size=1024):
                        if chunk:
                            f.write(chunk)
            return out_path

    source = StreamingSource("streaming_source", True)
    monkeypatch.setattr(stock_sources, "all_sources", lambda: [source])
    monkeypatch.setattr(stock_sources, "available_sources", lambda: [source])
    monkeypatch.setattr(
        stock_sources,
        "source_summary",
        lambda: {
            "configured": 1,
            "total": 1,
            "available_source_names": ["streaming_source"],
            "unavailable_source_names": [],
        },
    )
    monkeypatch.setattr(direct_clip_search.time, "time", lambda: clock["now"])
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: StreamingResponse())

    result = DirectClipSearch().execute(
        {
            "output_dir": str(tmp_path / "clips"),
            "queries": [{"query": "foggy harbor", "slot_id": "sc5"}],
            "timeout_seconds": 1,
            "extract_thumbnails": False,
        }
    )

    assert not result.success
    assert result.data["timed_out"] is True
    assert result.data["phase"] == "download"
    assert result.data["clips"] == []


def test_direct_clip_search_reports_downloaded_clip_when_thumbnail_times_out(monkeypatch, tmp_path):
    """F-13 regression: timeout data should include a clip that was already
    downloaded and validated before thumbnail extraction hit the deadline."""
    import storytold_video.tools.video.direct_clip_search as direct_clip_search
    import storytold_video.tools.video.stock_sources as stock_sources

    clock = {"now": 0.0}

    class SlowThumbnailSource(_DummySource):
        def search(self, query: str, filters):
            return [
                Candidate(
                    source=self.name,
                    source_id="thumb-1",
                    source_url="https://example.test/thumb-1",
                    download_url="https://example.test/thumb-1.mp4",
                    kind="video",
                )
            ]

        def download(self, candidate, out_path: Path):
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(b"0" * 2048)
            clock["now"] = 2.0
            return out_path

    source = SlowThumbnailSource("thumb_source", True)
    monkeypatch.setattr(stock_sources, "all_sources", lambda: [source])
    monkeypatch.setattr(stock_sources, "available_sources", lambda: [source])
    monkeypatch.setattr(
        stock_sources,
        "source_summary",
        lambda: {
            "configured": 1,
            "total": 1,
            "available_source_names": ["thumb_source"],
            "unavailable_source_names": [],
        },
    )
    monkeypatch.setattr(direct_clip_search.time, "time", lambda: clock["now"])

    result = DirectClipSearch().execute(
        {
            "output_dir": str(tmp_path / "clips"),
            "queries": [{"query": "foggy harbor", "slot_id": "sc5"}],
            "timeout_seconds": 1,
            "extract_thumbnails": True,
        }
    )

    assert not result.success
    assert result.data["timed_out"] is True
    assert result.data["phase"] == "thumbnail"
    assert result.data["clips_downloaded"] == 1
    assert result.data["total_clips"] == 1
    assert result.data["clips"][0]["clip_id"] == "thumb_source_thumb-1"
    assert result.data["clips"][0]["thumbnail"] == ""
