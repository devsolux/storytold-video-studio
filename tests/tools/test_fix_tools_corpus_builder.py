"""corpus_builder fails when every stock search failed, instead of reporting 0 clips added.

A search that raises was logged and skipped, so when every source failed (an expired
key, no network, a changed API) nothing was seen, the total-failure check never
tripped and the run reported success with an empty corpus.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest

import storytold_video.tools.video.stock_sources as stock_sources
from storytold_video.retrieval.corpus import Corpus
from storytold_video.tools.video.corpus_builder import CorpusBuilder

pytestmark = pytest.mark.usefixtures("model_downloads_authorized")


@dataclass
class _Candidate:
    clip_id: str


class _Source:
    def __init__(self, name: str, *, fails: bool = False, count: int = 0) -> None:
        self.name = name
        self.fails = fails
        self.count = count

    def is_available(self) -> bool:
        return True

    def search(self, query, filters):
        if self.fails:
            raise ConnectionError(f"{self.name}: 401 Unauthorized")
        return [_Candidate(f"{self.name}-{i}") for i in range(self.count)]


@pytest.fixture
def run_builder(monkeypatch, tmp_path):
    def run(*sources: _Source):
        monkeypatch.setattr(stock_sources, "available_sources", lambda: list(sources))
        monkeypatch.setattr(stock_sources, "source_summary", lambda: {})
        monkeypatch.setattr(CorpusBuilder, "_process_candidate", lambda self, cand, **kw: None)
        monkeypatch.setattr(Corpus, "has", lambda self, clip_id: True)
        return CorpusBuilder().execute(
            {
                "corpus_dir": str(tmp_path / "corpus"),
                "queries": [{"query": "city at night"}, {"query": "rain on glass"}],
                "max_new_clips": 10,
            }
        )

    return run


def test_every_source_failing_every_search_fails_the_run(run_builder):
    result = run_builder(_Source("pexels", fails=True), _Source("pixabay", fails=True))

    assert result.success is False
    assert "401 Unauthorized" in result.error
    assert result.data["clips_added"] == 0
    assert {e["source"] for e in result.data["errors"]} == {"pexels", "pixabay"}


def test_one_working_source_keeps_an_empty_search_valid(run_builder):
    result = run_builder(_Source("pexels", fails=True), _Source("pixabay", count=0))

    assert result.success is True
    assert result.data["candidates_seen"] == 0
    assert any(e["phase"] == "search" for e in result.data["errors"])
