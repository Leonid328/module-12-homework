"""Retry, fallback, and idempotency tests. No real MCP server."""

from __future__ import annotations

import time

import pytest
from tenacity import wait_exponential

from resilient_mcp_client import MCPValidationError, ResilientMCPClient


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def no_sleep(monkeypatch):
    slept: list[float] = []

    def fake_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr(time, "sleep", fake_sleep)
    return slept


def test_backoff_schedule_is_1_2_4():
    wait = wait_exponential(multiplier=1, min=1, max=4)

    class State:
        def __init__(self, attempt_number: int) -> None:
            self.attempt_number = attempt_number

    assert [wait(State(n)) for n in (1, 2, 3)] == [1, 2, 4]


def test_retries_connection_errors_then_raises(no_sleep):
    calls = []

    def transport(name, arguments):
        calls.append((name, arguments))
        raise ConnectionError("reset")

    client = ResilientMCPClient(transport=transport)
    with pytest.raises(ConnectionError):
        client.call_tool("read_file", {"path": "a.py"})
    assert len(calls) == 3
    assert no_sleep == [1, 2]


def test_does_not_retry_validation_and_does_not_fall_back(no_sleep):
    calls = []

    def transport(name, arguments):
        calls.append(name)
        raise MCPValidationError("pattern is required")

    client = ResilientMCPClient(transport=transport, fallbacks={"read_file": "read_file_backup"})
    with pytest.raises(MCPValidationError):
        client.call_tool("read_file", {"path": ""})
    assert calls == ["read_file"]
    assert no_sleep == []


def test_fallback_uses_the_same_arguments(no_sleep):
    seen = []

    def transport(name, arguments):
        seen.append((name, arguments))
        if name == "read_file":
            raise TimeoutError("timed out")
        return "ok"

    client = ResilientMCPClient(transport=transport, fallbacks={"read_file": "read_backup"})
    assert client.call_tool("read_file", {"path": "a.py"}) == "ok"
    assert seen[:3] == [("read_file", {"path": "a.py"})] * 3
    assert seen[3] == ("read_backup", {"path": "a.py"})
    assert no_sleep == [1, 2]


def test_idempotency_cache_lasts_60_seconds(no_sleep):
    clock = Clock()
    calls = []

    def transport(name, arguments):
        calls.append(arguments)
        return "body"

    client = ResilientMCPClient(transport=transport, clock=clock)
    assert client.call_tool("read_file", {"path": "a.py"}, idempotency_key="k1") == "body"
    assert client.call_tool("read_file", {"path": "other.py"}, idempotency_key="k1") == "body"
    assert len(calls) == 1
    clock.now += 61
    assert client.call_tool("read_file", {"path": "a.py"}, idempotency_key="k1") == "body"
    assert len(calls) == 2


def test_logs_attempts_and_fallback(no_sleep, capsys):
    def transport(name, arguments):
        if name == "search_notes":
            raise ConnectionError("dropped")
        return "saved"

    client = ResilientMCPClient(transport=transport, fallbacks={"search_notes": "search_backup"})
    client.call_tool("search_notes", {"query": "MCP"})
    err = capsys.readouterr().err
    assert "attempt=1" in err
    assert "attempt=3" in err
    assert "status=fallback from=search_notes to=search_backup" in err
    assert "T" in err.splitlines()[0]


def test_success_does_not_sleep(no_sleep):
    client = ResilientMCPClient(transport=lambda name, arguments: "hello")
    assert client.call_tool("list_directory", {"path": "."}) == "hello"
    assert no_sleep == []
