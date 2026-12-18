"""Stock-source adapter fixes: stable ids, filters, kinds, URLs and key hygiene.

None of these tests touch the network: each adapter's lazy ``import
requests`` (and ``bs4`` where it scrapes) is pointed at a stub.
"""

from __future__ import annotations

import json
import sys
import types

import pytest

from storytold_video.tools.video.stock_sources import SearchFilters, get_source
from storytold_video.tools.video.stock_sources.base import stable_url_id


class _Response:
    status_code = 200

    def __init__(self, payload=None, text=""):
        self._payload = payload or {}
        self.text = text

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def _stub_requests(monkeypatch, fake_get):
    stub = types.ModuleType("requests")
    stub.get = fake_get
    monkeypatch.setitem(sys.modules, "requests", stub)


# ---------------------------------------------------------------------
# Pixabay video adapter: duration filters and key redaction
# ---------------------------------------------------------------------


def _pixabay_hit(hit_id: int, duration: float) -> dict:
    return {
        "id": hit_id,
        "duration": duration,
        "pageURL": f"https://pixabay.com/videos/id-{hit_id}/",
        "videos": {"medium": {"url": f"https://cdn.pixabay.test/{hit_id}.mp4", "width": 1280}},
    }


def test_pixabay_adapter_filters_duration_client_side(monkeypatch):
    seen = {}

    def fake_get(url, params=None, timeout=None, **kwargs):
        seen["params"] = dict(params)
        return _Response({"hits": [_pixabay_hit(1, 5), _pixabay_hit(2, 20), _pixabay_hit(3, 60)]})

    monkeypatch.setenv("PIXABAY_API_KEY", "k")
    _stub_requests(monkeypatch, fake_get)

    results = get_source("pixabay_video").search(
        "rain", SearchFilters(kind="video", min_duration=10, max_duration=30)
    )

    assert [c.source_id for c in results] == ["2"]
    # The video API has no duration parameters; sending them filters nothing.
    assert "min_duration" not in seen["params"]
    assert "max_duration" not in seen["params"]


def test_pixabay_adapter_keeps_every_hit_without_duration_filters(monkeypatch):
    monkeypatch.setenv("PIXABAY_API_KEY", "k")
    _stub_requests(
        monkeypatch,
        lambda *a, **k: _Response({"hits": [_pixabay_hit(1, 5), _pixabay_hit(2, 600)]}),
    )

    results = get_source("pixabay_video").search("rain", SearchFilters(kind="video"))

    assert [c.source_id for c in results] == ["1", "2"]


class _KeyInUrlError(Exception):
    pass


def test_pixabay_adapter_redacts_the_key_from_search_errors(monkeypatch):
    planted = "planted-pixabay-987"
    monkeypatch.setenv("PIXABAY_API_KEY", planted)

    def fake_get(url, params=None, **kwargs):
        raise _KeyInUrlError(f"400 Client Error for url: {url}?key={params['key']}&q=rain")

    _stub_requests(monkeypatch, fake_get)

    with pytest.raises(_KeyInUrlError) as info:
        get_source("pixabay_video").search("rain", SearchFilters(kind="video"))

    assert planted not in str(info.value)
    assert "[redacted]" in str(info.value)
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__ is True


# ---------------------------------------------------------------------
# JAXA: ids from query-string detail URLs must not collide
# ---------------------------------------------------------------------


class _Tag:
    def __init__(self, attrs=None, text=""):
        self._attrs = attrs or {}
        self._text = text

    def get(self, key, default=None):
        return self._attrs.get(key, default)

    def get_text(self, strip=False):
        return self._text


class _JaxaItem:
    def __init__(self, href: str, title: str):
        self._link = _Tag({"href": href}, title)
        self._title = _Tag(text=title)

    def select_one(self, selector):
        if selector == "a[href]":
            return self._link
        if selector == "img":
            return None
        return self._title


def _jaxa_soup(items):
    class _Soup:
        def __init__(self, *_args, **_kwargs):
            pass

        def select(self, *_args, **_kwargs):
            return items

    return _Soup


def test_jaxa_ids_differ_for_query_string_detail_pages(monkeypatch):
    items = [
        _JaxaItem("result.php?id=aaa", "Launch A"),
        _JaxaItem("result.php?id=bbb", "Launch B"),
    ]
    _stub_requests(monkeypatch, lambda *a, **k: _Response(text="<html></html>"))
    bs4_stub = types.ModuleType("bs4")
    bs4_stub.BeautifulSoup = _jaxa_soup(items)
    monkeypatch.setitem(sys.modules, "bs4", bs4_stub)

    results = get_source("jaxa").search("launch", SearchFilters(kind="video"))

    assert len(results) == 2
    assert results[0].clip_id != results[1].clip_id
    assert results[0].source_id == stable_url_id("https://jda.jaxa.jp/result.php?id=aaa")


# ---------------------------------------------------------------------
# Mixkit JSON-LD: ids must be file-name safe and stable
# ---------------------------------------------------------------------


class _Script:
    def __init__(self, payload):
        self.string = json.dumps(payload)


class _LdSoup:
    def __init__(self, nodes):
        self._scripts = [_Script({"@graph": nodes})]

    def select(self, *_args, **_kwargs):
        return self._scripts


_CONTENT = "https://assets.mixkit.co/videos/3458/3458-1080.mp4"


@pytest.mark.parametrize(
    "node_id",
    [
        None,  # no @id at all
        "https://mixkit.co/free-stock-video/candle/#video",  # no -NNNN suffix
        "https://mixkit.co/free-stock-video/candle-lighting/",  # suffix is not a number
    ],
    ids=["missing", "no-suffix", "word-suffix"],
)
def test_mixkit_json_ld_falls_back_to_a_stable_url_id(node_id):
    node = {"@type": "VideoObject", "contentUrl": _CONTENT, "name": "Candle"}
    if node_id is not None:
        node["@id"] = node_id

    (clip,) = get_source("mixkit")._parse_json_ld(_LdSoup([node]), "candle", SearchFilters())

    assert clip.source_id == f"mixkit_{stable_url_id(_CONTENT)}"
    assert "/" not in clip.clip_id and ":" not in clip.clip_id


def test_mixkit_json_ld_still_uses_the_numeric_page_suffix():
    node = {
        "@type": "VideoObject",
        "@id": "https://mixkit.co/free-stock-video/candle-lighting-in-the-dark-3458/#video",
        "contentUrl": _CONTENT,
    }

    (clip,) = get_source("mixkit")._parse_json_ld(_LdSoup([node]), "candle", SearchFilters())

    assert clip.source_id == "mixkit_3458"


# ---------------------------------------------------------------------
# Pond5: kind="any" labels each hit by what it really is
# ---------------------------------------------------------------------


def test_pond5_any_labels_photos_as_images():
    results = [
        {"id": "1", "t": "Rocket launch", "dur": 12.5, "v": "https://p5.test/1.mp4"},
        {"id": "2", "t": "Rocket on pad", "v": "https://p5.test/2.jpg", "type": "photo"},
        {"id": "3", "t": "Crowd", "v": "https://p5.test/3.jpeg"},
    ]

    out = get_source("pond5_pd")._parse_results(results, "any", SearchFilters(kind="any"))

    assert {c.source_id: c.kind for c in out} == {"1": "video", "2": "image", "3": "image"}


def test_pond5_any_skips_audio_hits():
    results = [
        {"id": "1", "t": "Speech", "dur": 30, "v": "https://p5.test/1.mp3", "type": "music"},
        {"id": "2", "t": "Film", "dur": 30, "v": "https://p5.test/2.mov"},
    ]

    out = get_source("pond5_pd")._parse_results(results, "any", SearchFilters(kind="any"))

    assert [(c.source_id, c.kind) for c in out] == [("2", "video")]


def test_pond5_explicit_kinds_keep_their_label():
    results = [{"id": "1", "t": "Film", "dur": 30, "v": "https://p5.test/1.mp4"}]

    (video,) = get_source("pond5_pd")._parse_results(results, "video", SearchFilters())

    assert video.kind == "video"


# ---------------------------------------------------------------------
# Archive.org: file names are URL-quoted in the download URL
# ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("file_name", "expected_tail"),
    [
        ("Reel #1 (1950).mp4", "Reel%20%231%20%281950%29.mp4"),
        ("what?.mp4", "what%3F.mp4"),
        ("sub dir/clip.mp4", "sub%20dir/clip.mp4"),
    ],
)
def test_archive_org_quotes_file_names_in_download_urls(monkeypatch, file_name, expected_tail):
    meta = {"files": [{"name": file_name, "format": "h.264", "size": "1000", "length": "10"}]}
    _stub_requests(monkeypatch, lambda *a, **k: _Response(meta))

    cand = get_source("archive_org")._hydrate_candidate({"identifier": "item1"}, SearchFilters())

    assert cand is not None
    assert cand.download_url == f"https://archive.org/download/item1/{expected_tail}"
    assert cand.extra["file_name"] == file_name
