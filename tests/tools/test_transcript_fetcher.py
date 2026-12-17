"""transcript_fetcher honours include_auto_generated and reports language codes.

A stand-in for youtube_transcript_api mirrors the real lookup order: for each
requested language, manually created captions before auto-generated ones
(fetch() / find_transcript), and find_manually_created_transcript() raising
NoTranscriptFound when only auto-generated captions exist. Like the real
FetchedTranscript, results carry the display name in `language` and the code
in `language_code`.
"""

import sys
import types

from storytold_video.tools.analysis.transcript_fetcher import TranscriptFetcher

VIDEO_ID = "abcdefghijk"
LANGUAGE_NAMES = {"en": "English", "de": "German"}


class NoTranscriptFound(Exception):
    pass


def _fetched(text: str, code: str, *, generated: bool) -> types.SimpleNamespace:
    snippet = types.SimpleNamespace(text=text, start=0.0, duration=1.5)
    return types.SimpleNamespace(
        snippets=[snippet],
        language=LANGUAGE_NAMES[code],
        language_code=code,
        is_generated=generated,
    )


def _install_fake_api(monkeypatch, *, manual: dict, generated: dict) -> list:
    """Install the stand-in; manual and generated map language code -> caption text."""
    calls = []

    class Transcript:
        def __init__(self, code: str):
            self.code = code

        def fetch(self):
            calls.append(("fetch", self.code))
            return _fetched(manual[self.code], self.code, generated=False)

    class TranscriptList:
        def find_manually_created_transcript(self, languages):
            calls.append(("find_manual", list(languages)))
            for code in languages:
                if code in manual:
                    return Transcript(code)
            raise NoTranscriptFound(VIDEO_ID)

    class YouTubeTranscriptApi:
        def fetch(self, video_id, languages=("en",)):
            calls.append(("api_fetch", list(languages)))
            for code in languages:
                if code in manual:
                    return _fetched(manual[code], code, generated=False)
                if code in generated:
                    return _fetched(generated[code], code, generated=True)
            raise NoTranscriptFound(video_id)

        def list(self, video_id):
            calls.append(("list", video_id))
            return TranscriptList()

    module = types.ModuleType("youtube_transcript_api")
    module.YouTubeTranscriptApi = YouTubeTranscriptApi
    module.NoTranscriptFound = NoTranscriptFound
    monkeypatch.setitem(sys.modules, "youtube_transcript_api", module)
    return calls


def test_default_falls_back_to_auto_generated_captions(monkeypatch):
    calls = _install_fake_api(monkeypatch, manual={}, generated={"en": "auto words"})

    result = TranscriptFetcher().execute({"url_or_video_id": VIDEO_ID})

    assert result.success, result.error
    assert result.data["full_text"] == "auto words"
    assert result.data["is_auto_generated"] is True
    assert calls == [("api_fetch", ["en"])]


def test_excluding_auto_generated_returns_manual_captions(monkeypatch):
    calls = _install_fake_api(
        monkeypatch, manual={"en": "manual words"}, generated={"en": "auto words"}
    )

    result = TranscriptFetcher().execute(
        {"url_or_video_id": VIDEO_ID, "include_auto_generated": False}
    )

    assert result.success, result.error
    assert result.data["full_text"] == "manual words"
    assert result.data["is_auto_generated"] is False
    assert ("api_fetch", ["en"]) not in calls


def test_excluding_auto_generated_skips_auto_captions_in_a_preferred_language(monkeypatch):
    # German exists only auto-generated, English manually: the default would
    # take the German auto captions; excluding them must yield English.
    _install_fake_api(monkeypatch, manual={"en": "manual english"}, generated={"de": "auto german"})
    inputs = {"url_or_video_id": VIDEO_ID, "languages": ["de", "en"]}

    default = TranscriptFetcher().execute(inputs)
    manual_only = TranscriptFetcher().execute({**inputs, "include_auto_generated": False})

    assert default.data["full_text"] == "auto german"
    assert manual_only.success, manual_only.error
    assert manual_only.data["full_text"] == "manual english"
    assert manual_only.data["is_auto_generated"] is False


def test_language_is_the_code_of_the_returned_transcript(monkeypatch):
    # The transcriber takes this value as an ISO 639-1 code, so a display name
    # ("German") would be passed on as an invalid language.
    _install_fake_api(monkeypatch, manual={"en": "manual english"}, generated={"de": "auto german"})
    inputs = {"url_or_video_id": VIDEO_ID, "languages": ["de", "en"]}

    default = TranscriptFetcher().execute(inputs)
    manual_only = TranscriptFetcher().execute({**inputs, "include_auto_generated": False})

    assert default.data["language"] == "de"
    assert manual_only.data["language"] == "en"


def test_excluding_auto_generated_fails_when_only_auto_captions_exist(monkeypatch):
    calls = _install_fake_api(monkeypatch, manual={}, generated={"en": "auto words"})

    result = TranscriptFetcher().execute(
        {"url_or_video_id": VIDEO_ID, "include_auto_generated": False}
    )

    assert not result.success
    assert "include_auto_generated" in result.error
    assert result.data == {"video_id": VIDEO_ID, "fallback_suggested": "transcriber"}
    assert not any(call[0] in ("api_fetch", "fetch") for call in calls)


def test_idempotency_key_distinguishes_auto_generated_setting():
    tool = TranscriptFetcher()
    inputs = {"url_or_video_id": VIDEO_ID, "languages": ["en"]}

    assert tool.idempotency_key({**inputs, "include_auto_generated": True}) != tool.idempotency_key(
        {**inputs, "include_auto_generated": False}
    )
