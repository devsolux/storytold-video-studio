"""direct_clip_search download hygiene.

- A download that fails part-way must not leave a file at the clip path:
  the next run's ``skip_existing`` accepts any file over 1 KB as finished.
- A provider clip id is joined into a path, so one that carries a path
  separator or ``..`` must never write outside ``output_dir``.
- A Pixabay search error must not put the API key into ``data["errors"]``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import storytold_video.tools.video.direct_clip_search as direct_clip_search
import storytold_video.tools.video.stock_sources as stock_sources
from storytold_video.tools.video.direct_clip_search import DirectClipSearch
from storytold_video.tools.video.stock_sources import Candidate


class _Source:
    """A stock source whose search and download the test controls."""

    def __init__(self, name: str, source_id: str, download):
        self.name = name
        self._source_id = source_id
        self._download = download
        self.download_calls: list[Path] = []

    def is_available(self) -> bool:
        return True

    def search(self, query: str, filters):
        return [
            Candidate(
                source=self.name,
                source_id=self._source_id,
                source_url="https://example.test/page",
                download_url="https://example.test/clip.mp4",
                kind="video",
            )
        ]

    def download(self, candidate, out_path: Path):
        self.download_calls.append(Path(out_path))
        return self._download(candidate, Path(out_path))


def _use_sources(monkeypatch, *sources):
    monkeypatch.setattr(stock_sources, "all_sources", lambda: list(sources))
    monkeypatch.setattr(stock_sources, "available_sources", lambda: list(sources))
    monkeypatch.setattr(
        stock_sources,
        "source_summary",
        lambda: {
            "configured": len(sources),
            "total": len(sources),
            "available_source_names": [s.name for s in sources],
            "unavailable_source_names": [],
        },
    )


def _run(output_dir: Path, **extra):
    inputs = {
        "output_dir": str(output_dir),
        "queries": [{"query": "harbor"}],
        "extract_thumbnails": False,
    }
    inputs.update(extra)
    return DirectClipSearch().execute(inputs)


def _write_then_fail(exc: BaseException):
    def download(candidate, out_path: Path):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(b"0" * 4096)  # well over the 1 KB "finished" bar
        raise exc

    return download


def _write_ok(candidate, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(b"1" * 4096)
    return out_path


def test_failed_download_leaves_no_file_for_skip_existing(monkeypatch, tmp_path):
    failing = _Source("flaky", "c1", _write_then_fail(ConnectionError("reset by peer")))
    _use_sources(monkeypatch, failing)

    first = _run(tmp_path)

    assert first.success is True
    assert first.data["clips"] == []
    assert first.data["errors"][0]["phase"] == "download"
    clips_dir = tmp_path / "clips"
    assert list(clips_dir.iterdir()) == []

    # The next run must download again rather than reuse a truncated file.
    healthy = _Source("flaky", "c1", _write_ok)
    _use_sources(monkeypatch, healthy)

    second = _run(tmp_path)

    assert len(healthy.download_calls) == 1
    assert second.data["clips_downloaded"] == 1
    assert second.data["clips_reused"] == 0
    final = clips_dir / "flaky_c1.mp4"
    assert final.read_bytes() == b"1" * 4096
    assert sorted(p.name for p in clips_dir.iterdir()) == ["flaky_c1.mp4"]


def test_deadline_during_download_leaves_no_file(monkeypatch, tmp_path):
    failing = _Source(
        "slow",
        "c2",
        _write_then_fail(direct_clip_search._DeadlineExceeded("deadline")),
    )
    _use_sources(monkeypatch, failing)

    result = _run(tmp_path)

    assert result.success is False
    assert result.data["timed_out"] is True
    assert result.data["phase"] == "download"
    assert list((tmp_path / "clips").iterdir()) == []


def test_successful_download_lands_at_the_clip_path(monkeypatch, tmp_path):
    source = _Source("good", "c3", _write_ok)
    _use_sources(monkeypatch, source)

    result = _run(tmp_path)

    assert result.success is True
    clip = result.data["clips"][0]
    assert Path(clip["path"]) == tmp_path / "clips" / "good_c3.mp4"
    assert Path(clip["path"]).read_bytes() == b"1" * 4096
    # The adapter never writes straight to the final name.
    assert source.download_calls[0] != tmp_path / "clips" / "good_c3.mp4"
    assert sorted(p.name for p in (tmp_path / "clips").iterdir()) == ["good_c3.mp4"]


@pytest.mark.parametrize(
    "source_id",
    [
        # clips/evil_x/../../../escaped lands in tmp_path, beside output_dir.
        "x/../../../escaped",
        "..",
        "a\\..\\b",
        "c:evil",
        "nul\x00byte",
    ],
)
def test_unsafe_clip_ids_never_reach_the_filesystem(monkeypatch, tmp_path, source_id):
    output_dir = tmp_path / "out"
    source = _Source("evil", source_id, _write_ok)
    _use_sources(monkeypatch, source)

    result = _run(output_dir, extract_thumbnails=True)

    assert result.success is True
    assert result.data["clips"] == []
    assert source.download_calls == []
    assert result.data["errors"][0]["phase"] == "download"
    assert "unsafe" in result.data["errors"][0]["error"].lower()
    # Nothing was written anywhere outside output_dir.
    written = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert written == []


def test_unsafe_clip_id_is_not_reused_from_an_existing_file(monkeypatch, tmp_path):
    """skip_existing must not report a file outside output_dir as a clip."""
    output_dir = tmp_path / "out"
    outside = tmp_path / "escaped.mp4"
    outside.write_bytes(b"2" * 4096)
    source = _Source("evil", "x/../../../escaped", _write_ok)  # resolves to `outside`
    _use_sources(monkeypatch, source)

    result = _run(output_dir)

    assert result.data["clips"] == []
    assert result.data["clips_reused"] == 0
    assert outside.read_bytes() == b"2" * 4096


def test_pixabay_search_error_does_not_leak_the_api_key(monkeypatch, tmp_path):
    import requests

    from storytold_video.tools.video.stock_sources.pixabay_video import PixabayVideoSource

    planted = "planted-pixabay-123"
    monkeypatch.setenv("PIXABAY_API_KEY", planted)

    def fake_get(url, params=None, **kwargs):
        raise requests.ConnectionError(
            f"HTTPSConnectionPool(host='pixabay.com'): Max retries exceeded with url: "
            f"/api/videos/?key={params['key']}&q=harbor"
        )

    monkeypatch.setattr(requests, "get", fake_get)
    _use_sources(monkeypatch, PixabayVideoSource())

    result = _run(tmp_path)

    assert result.data["errors"], "the search failure should be reported"
    text = repr(result.data["errors"])
    assert planted not in text
    assert "[redacted]" in text
