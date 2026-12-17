"""Meta-tests: prove the session network guard actually blocks paid calls.

If these fail, every other test in the suite is one bug away from spending money.
"""

from __future__ import annotations

import socket

import pytest

from storytold_video.tools.analysis.azure_stt import AzureSpeechToText
from storytold_video.tools.analysis.mistral_stt import MistralSTT


class TestGuardBlocksOutbound:
    def test_raw_socket_connect_is_blocked(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        with pytest.raises(Exception) as exc:
            sock.connect(("api.mistral.ai", 443))
        assert "Blocked a network connection" in str(exc.value)

    def test_create_connection_is_blocked(self):
        with pytest.raises(Exception) as exc:
            socket.create_connection(("api.mistral.ai", 443), timeout=5)
        assert "Blocked a network connection" in str(exc.value)

    def test_requests_cannot_reach_a_provider(self):
        requests = pytest.importorskip("requests")
        with pytest.raises(Exception, match="Blocked a network connection"):
            requests.get("https://api.mistral.ai/v1/models", timeout=5)

    def test_loopback_still_permitted(self):
        """Local servers and fixtures must keep working."""
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        try:
            client = socket.create_connection(("127.0.0.1", port), timeout=5)
            client.close()
        finally:
            server.close()


class TestPaidToolsCannotSpend:
    """The guard must hold even with a real key present in the environment.

    Generation goes through host-connected MCP servers; the only paid
    direct-remote tools are the speech-to-text analysis tools.
    """

    def test_mistral_stt_fails_instead_of_billing(self, monkeypatch, tmp_path):
        monkeypatch.setenv("MISTRAL_API_KEY", "sk-looks-real-but-must-not-be-used")
        audio = tmp_path / "speech.wav"
        audio.write_bytes(b"RIFF\x00\x00\x00\x00WAVE")
        result = MistralSTT().execute({"audio_path": str(audio)})
        assert result.success is False
        assert result.cost_usd == 0.0

    def test_azure_stt_fails_instead_of_billing(self, monkeypatch, tmp_path):
        monkeypatch.setenv("AZURE_SPEECH_KEY", "looks-real-but-must-not-be-used")
        monkeypatch.setenv("AZURE_SPEECH_REGION", "westeurope")
        monkeypatch.delenv("AZURE_SPEECH_ENDPOINT", raising=False)
        audio = tmp_path / "speech.wav"
        audio.write_bytes(b"RIFF\x00\x00\x00\x00WAVE")
        result = AzureSpeechToText().execute({"input_path": str(audio)})
        assert result.success is False
        assert result.cost_usd == 0.0


class TestLiveApiMarkerIsSkipped:
    @pytest.mark.live_api
    def test_this_should_never_run_by_default(self):
        raise AssertionError(
            "A @live_api test executed without STORYTOLD_VIDEO_ALLOW_NETWORK=1 — "
            "the opt-in gate is broken and real spending is possible."
        )


def test_dns_lookups_for_remote_hosts_are_blocked():
    """A name lookup already leaves the machine; the guard stops it before the resolver runs."""
    import socket

    import pytest as _pytest

    from tests.conftest import NetworkCallInTestError

    with _pytest.raises(NetworkCallInTestError):
        socket.getaddrinfo("api.example.invalid", 443)
    with _pytest.raises(NetworkCallInTestError):
        socket.gethostbyname("api.example.invalid")
    assert socket.getaddrinfo("127.0.0.1", 80)  # loopback and IP literals stay local
