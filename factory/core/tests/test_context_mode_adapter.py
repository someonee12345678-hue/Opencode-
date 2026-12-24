"""Tests for the context-mode adapter (off by default, external tool).

The adapter talks MCP over stdio to an installed `context-mode` server.
These tests never touch the real tool or the network: a small stub
server written by the test speaks just enough JSON-RPC to answer.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory.adapters.context_mode import (  # noqa: E402
    ContextModeAdapter,
    ContextModeError,
    context_mode_from_config,
)

STUB_SERVER = r'''
import json
import sys

def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()

for line in sys.stdin:
    msg = json.loads(line)
    method = msg.get("method")
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": msg["id"], "result": {"protocolVersion": "2024-11-05"}})
    elif "id" in msg:
        params = msg.get("params", {})
        name = params.get("name", "")
        args = params.get("arguments", {})
        if name == "ctx_execute" and "FAIL" in args.get("code", ""):
            send({"jsonrpc": "2.0", "id": msg["id"], "result": {
                "isError": True,
                "content": [{"type": "text", "text": "stub failure"}]}})
        else:
            send({"jsonrpc": "2.0", "id": msg["id"], "result": {
                "content": [{"type": "text", "text": "stub:" + name}]}})
'''


@pytest.fixture()
def stub_command(tmp_path):
    stub = tmp_path / "stub_mcp_server.py"
    stub.write_text(STUB_SERVER, encoding="utf-8")
    return [sys.executable, str(stub)]


def test_off_by_default_without_section():
    assert context_mode_from_config({}) is None


def test_off_by_default_when_disabled():
    config = {"context_mode": {"enabled": False, "command": ["context-mode"]}}
    assert context_mode_from_config(config) is None


def test_shipped_config_keeps_it_off():
    config_path = Path(__file__).resolve().parents[1] / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert config["context_mode"]["enabled"] is False
    assert context_mode_from_config(config) is None


def test_from_config_builds_adapter_when_enabled(stub_command):
    config = {
        "context_mode": {
            "enabled": True,
            "command": stub_command,
            "timeout_seconds": 30,
        }
    }
    adapter = context_mode_from_config(config)
    assert isinstance(adapter, ContextModeAdapter)


def test_bad_command_rejected():
    with pytest.raises(ContextModeError):
        ContextModeAdapter([])
    with pytest.raises(ContextModeError):
        ContextModeAdapter("context-mode")


def test_missing_binary_raises_clean_error():
    adapter = ContextModeAdapter(["definitely-not-a-real-binary-xyz"])
    with pytest.raises(ContextModeError):
        adapter.search(["anything"])


def test_execute_returns_only_printed_text(stub_command):
    adapter = ContextModeAdapter(stub_command, timeout_seconds=30)
    assert adapter.execute("print('hello')") == "stub:ctx_execute"


def test_index_and_search_round_trip(stub_command):
    adapter = ContextModeAdapter(stub_command, timeout_seconds=30)
    assert adapter.index(path="docs/api.md", source="docs") == "stub:ctx_index"
    assert adapter.search(["auth"], source="docs") == "stub:ctx_search"


def test_query_document_indexes_then_searches(stub_command):
    adapter = ContextModeAdapter(stub_command, timeout_seconds=30)
    combined = adapter.query_document("docs/api.md", ["auth"], source="docs")
    assert combined == "stub:ctx_index\nstub:ctx_search"


def test_tool_error_raises(stub_command):
    adapter = ContextModeAdapter(stub_command, timeout_seconds=30)
    with pytest.raises(ContextModeError):
        adapter.execute("FAIL now")


def test_index_needs_path_or_content(stub_command):
    adapter = ContextModeAdapter(stub_command, timeout_seconds=30)
    with pytest.raises(ContextModeError):
        adapter.index()
