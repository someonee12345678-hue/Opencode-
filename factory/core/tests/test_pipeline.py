"""Pipeline: success, failure, retry handling — including the self-repair
scenario where the first failing attempt updates the fingerprint record and
the retry consults it.
"""

import json

from factory.adapters.chatbot import MockChatbot


def test_success_reaches_packaged_artifact(pipeline):
    result = pipeline.run(
        {"id": "ok1", "text": "build a quote checker"}
    )
    assert result["status"] == "packaged"
    assert "code.py" in result["artifact"]
    assert result["artifact"]["code.py"].startswith("def solved")
    assert result["proof"]["ok"] is True
    assert result["rollback_plan"]["restore"] == (
        "reinstall previous artifact"
    )


def test_failure_terminates_cleanly_at_retry_cap(pipeline):
    """A job that always fails ends cleanly at the cap — never hangs."""

    class AlwaysFails:
        def complete(self, prompt):
            return (
                "```python\n"
                "def solved():\n"
                "    raise RuntimeError('boom')\n"
                "```\n"
            )

    pipeline._chatbot = AlwaysFails()
    result = pipeline.run(
        {"id": "bad1", "text": "impossible job"}
    )
    assert result["status"] == "failed"
    assert result["reason"] == "retry cap"
    assert result["clean"] is True


def test_self_repair_fingerprint_updated_then_consulted(pipeline):
    """First attempt fails -> fingerprint recorded -> retry consults it."""
    class CapturingChatbot(MockChatbot):
        def __init__(self):
            self.prompts = []

        def complete(self, prompt):
            self.prompts.append(prompt)
            return super().complete(prompt)

    pipeline._chatbot = CapturingChatbot()
    result = pipeline.run(
        {"id": "fix1", "text": "fix the flaky parser"}
    )
    assert result["status"] == "packaged"
    assert any(
        "Previous failure fingerprint:" in prompt
        for prompt in pipeline._chatbot.prompts
    )

    with open(pipeline._fingerprints._path) as handle:
        stored = json.load(handle)
    assert len(stored) == 1
    (fingerprint, entry), = stored.items()
    assert "boom" in entry["error"]

    states = pipeline._ledger.states("fix1")
    assert "attempt-failed" in " ".join(states)
    assert any(
        state.startswith("proof-green")
        for state in states
    )


def test_unverified_change_never_reaches_artifact(pipeline):
    """Gate enforcement: proof-red jobs cannot be packaged."""

    class AlwaysFails:
        def complete(self, prompt):
            return (
                "```python\n"
                "def solved():\n"
                "    raise RuntimeError('boom')\n"
                "```\n"
            )

    pipeline._chatbot = AlwaysFails()
    result = pipeline.run(
        {"id": "nv1", "text": "unverified work"}
    )
    assert result["status"] == "failed"
    assert "artifact" not in result


def test_budget_termination_is_clean(pipeline):
    """A job exceeding its time budget terminates cleanly, never hangs."""
    import time as _time

    pipeline._max_seconds = 0
    started = _time.time()
    result = pipeline.run(
        {"id": "slow1", "text": "any job"}
    )
    elapsed = _time.time() - started
    assert result["status"] == "failed"
    assert result["reason"] == "time budget"
    assert result["clean"] is True
    assert elapsed < 2.0
