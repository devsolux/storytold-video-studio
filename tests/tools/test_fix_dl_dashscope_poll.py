"""DashScope ASR polling stops on every terminal task state.

A CANCELED or UNKNOWN task never turns into SUCCEEDED, but the poll loop only
stopped on SUCCEEDED or FAILED and so spun until the timeout (300 s by
default) before reporting a misleading "did not finish" error.

The HTTP layer is a stub; nothing reaches DashScope.
"""

from __future__ import annotations

import sys
import time
import types

import pytest

from storytold_video.tools.analysis import dashscope_asr
from storytold_video.tools.analysis.dashscope_asr import DashscopeAsr


class _Response:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


def _requests_stub(status: str, message: str = ""):
    polls = {"count": 0}

    def get(url, headers=None, timeout=None):
        polls["count"] += 1
        output = {"task_status": status}
        if message:
            output["message"] = message
        return _Response({"output": output})

    def post(url, headers=None, json=None, timeout=None):
        return _Response({"output": {"task_id": "task-1"}})

    stub = types.ModuleType("requests")
    stub.get = get
    stub.post = post
    return stub, polls


@pytest.mark.parametrize("status", ["CANCELED", "UNKNOWN"])
def test_poll_treats_canceled_and_unknown_as_terminal(monkeypatch, status):
    monkeypatch.setattr(dashscope_asr.time, "sleep", lambda _s: None)
    stub, polls = _requests_stub(status, message="task gone")

    started = time.monotonic()
    with pytest.raises(RuntimeError) as info:
        DashscopeAsr()._poll_task(
            requests_module=stub,
            api_key="k",
            task_id="task-1",
            poll_interval=0.0,
            timeout_seconds=3,
        )

    assert not isinstance(info.value, TimeoutError)
    assert status in str(info.value)
    assert polls["count"] == 1
    assert time.monotonic() - started < 1.0


def test_execute_reports_a_canceled_task_without_waiting(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "k")
    monkeypatch.setattr(dashscope_asr.time, "sleep", lambda _s: None)
    stub, polls = _requests_stub("CANCELED")
    monkeypatch.setitem(sys.modules, "requests", stub)

    result = DashscopeAsr().execute(
        {
            "audio_url": "https://example.test/a.mp3",
            "poll_interval_seconds": 0,
            "timeout_seconds": 3,
        }
    )

    assert result.success is False
    assert "CANCELED" in result.error
    assert polls["count"] == 1


def test_pending_and_running_keep_polling_until_success(monkeypatch):
    monkeypatch.setattr(dashscope_asr.time, "sleep", lambda _s: None)
    states = iter(["PENDING", "RUNNING", "SUCCEEDED"])

    def get(url, headers=None, timeout=None):
        return _Response({"output": {"task_status": next(states)}})

    stub = types.ModuleType("requests")
    stub.get = get

    data = DashscopeAsr()._poll_task(
        requests_module=stub, api_key="k", task_id="t", poll_interval=0.0, timeout_seconds=3
    )

    assert data["output"]["task_status"] == "SUCCEEDED"
