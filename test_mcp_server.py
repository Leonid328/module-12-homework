"""The notes server returns structured errors and does not duplicate summaries."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from mcp_runtime import MCPRuntime  # noqa: E402


@pytest.fixture
def runtime():
    with MCPRuntime() as session:
        yield session


def _json(text: str) -> dict:
    return json.loads(text)


def test_missing_note_is_a_structured_error_and_server_stays_up(runtime):
    missing = _json(runtime.call("read_note", {"name": "no-such-note.md"}))
    assert missing["ok"] is False
    assert missing["error"] == "not_found"
    again = _json(runtime.call("search_notes", {"query": "MCP"}))
    assert again["ok"] is True
    assert any(item["name"] == "mcp-basics.md" for item in again["matches"])


def test_save_summary_is_idempotent_and_rejects_paths(runtime):
    target = ROOT / "summaries" / "idempotent-check.md"
    target.unlink(missing_ok=True)
    payload = {"name": "idempotent-check.md", "text": "one file\n"}
    first = _json(runtime.call("save_summary", payload))
    second = _json(runtime.call("save_summary", payload))
    assert first["created"] is True
    assert second["created"] is False
    assert second["updated"] is False
    assert second["idempotent"] is True
    files = list((ROOT / "summaries").glob("idempotent-check*.md"))
    assert [path.name for path in files] == ["idempotent-check.md"]
    rejected = _json(runtime.call("save_summary", {"name": "../../etc/passwd", "text": "pwned"}))
    assert rejected["ok"] is False
    assert rejected["error"] == "invalid_name"
    assert not (ROOT / "etc").exists()


def test_read_and_list_do_not_crash_on_missing_or_escaping_paths(runtime):
    missing = runtime.call("read_file", {"path": "missing-file.txt"})
    assert missing.startswith("error: file does not exist:")
    missing_dir = runtime.call("list_directory", {"path": "no-such-dir"})
    assert "does not exist" in missing_dir
    escaped = runtime.call("read_file", {"path": "../secrets.env"})
    assert escaped.startswith("error: path is not allowed:")
    listing = [line.strip() for line in runtime.call("list_directory", {"path": "."}).splitlines()]
    assert "agent.py" in listing
    assert "mcp_server.py" in listing
