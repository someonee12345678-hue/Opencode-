"""Shared fixtures. Everything runs offline in mock mode: zero credentials,
zero paid accounts, zero human interaction.
"""

import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
)

from factory.adapters.chatbot import MockChatbot  # noqa: E402
from factory.adapters.storage import Fingerprints, Ledger  # noqa: E402
from factory.gates import PolicyGate  # noqa: E402
from factory.pipeline import Pipeline  # noqa: E402


@pytest.fixture
def workspace(tmp_path):
    return {
        "ledger": Ledger(str(tmp_path / "ledger.jsonl")),
        "fingerprints": Fingerprints(
            str(tmp_path / "fingerprints.json")
        ),
        "tmp": str(tmp_path),
    }


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("FACTORY_WEBHOOK_SECRET", "test-secret")
    return {
        "chatbot": {"adapter": "mock"},
        "telephony": {
            "adapter": "mock",
            "secret_env": "FACTORY_WEBHOOK_SECRET",
        },
        "storage": {
            "ledger": str(tmp_path / "ledger.jsonl"),
            "fingerprints": str(tmp_path / "fingerprints.json"),
        },
        "publish": {
            "artifacts": str(tmp_path / "artifacts"),
        },
        "github": {
            "enabled": False,
            "repo": "",
            "label": "factory-job",
            "poll_seconds": 30,
        },
        "github_lane": {
            "enabled": False,
            "repo": "",
            "label": "factory-job",
            "poll_seconds": 30,
        },
        "phone_bridge": {
            "inbox": str(tmp_path / "bridge-requests"),
            "outbox": str(tmp_path / "bridge-replies"),
            "running": str(tmp_path / "bridge-running"),
        },
        "watcher": {
            "inbox": str(tmp_path / "inbox"),
            "processed": str(tmp_path / "processed"),
            "quarantine": str(tmp_path / "quarantine"),
            "debounce_seconds": 0.05,
        },
        "sandbox": {
            "allow_host_exec": False,
            "max_seconds": 5,
            "max_memory_mb": 128,
        },
        "pipeline": {
            "max_retries": 3,
            "max_seconds": 10,
            "max_diff_lines": 400,
            "best_of_n": 1,
        },
        "gates": {
            "auto_approve": True,
            "protected_paths": ["infra/"],
            "high_risk_paths": ["security/"],
        },
    }


@pytest.fixture
def pipeline(config, workspace):
    return Pipeline(
        config,
        MockChatbot(),
        workspace["ledger"],
        workspace["fingerprints"],
    )


@pytest.fixture
def gate(config):
    return PolicyGate(config)
