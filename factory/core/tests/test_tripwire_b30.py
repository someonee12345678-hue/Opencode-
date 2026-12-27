"""B30 part `tripwire`: planted decoy keys must refuse the call, stop
the job, and raise an alert — in the factory pipeline, the panel
router, and the Hermes pickup hook. Detection only; nothing real is
ever sent anywhere with a decoy.
"""

import ast
import json
from pathlib import Path

from factory.adapters.chatbot import MockChatbot
from factory.pipeline import Pipeline
from factory.tripwire import (
    DECOY_KEYS,
    alert_body,
    alert_title,
    find_decoys,
    guard,
    post_alert_github,
    TripwireTriggered,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_find_decoys_exact_nested_and_variant():
    assert find_decoys("use key " + DECOY_KEYS[0]) == [DECOY_KEYS[0]]
    nested = {"spec": {"keys": ["plain", DECOY_KEYS[1]]}, DECOY_KEYS[2]: "x"}
    assert find_decoys(nested) == sorted(DECOY_KEYS[1:])
    # A re-typed variant (different word/number) is caught by the pattern.
    assert find_decoys("tripwire-decoy-delta-0042-not-a-real-key") == [
        "tripwire-decoy-delta-0042-not-a-real-key"
    ]


def test_find_decoys_no_false_positives():
    assert find_decoys("an ordinary job with no keys") == []
    assert find_decoys({"api_key": "sk-example-not-a-decoy"}) == []
    assert find_decoys(None) == []
    assert find_decoys(42) == []


def test_guard_raises_with_hits():
    try:
        guard({"text": "please use " + DECOY_KEYS[0]}, where="test")
    except TripwireTriggered as exc:
        assert exc.hits == [DECOY_KEYS[0]]
        assert exc.where == "test"
    else:
        raise AssertionError("guard did not raise")


def test_alert_issue_via_fake_runner():
    calls = []

    class Result:
        returncode = 0

    def run(argv, **kwargs):
        calls.append(argv)
        return Result()

    assert post_alert_github([DECOY_KEYS[0]], where="test", job_id="j1", run=run)
    argv = calls[0]
    assert argv[:3] == ["gh", "issue", "create"]
    assert "--label" in argv and "tripwire" in argv
    assert DECOY_KEYS[0] in argv[argv.index("--body") + 1]
    assert alert_title([DECOY_KEYS[0]], "test").startswith("Tripwire:")
    assert "fake by design" in alert_body([DECOY_KEYS[0]], "test", "j1")


def test_alert_failure_never_raises():
    def run(argv, **kwargs):
        raise OSError("gh missing")

    assert post_alert_github([DECOY_KEYS[0]], run=run) is False


def test_pipeline_stops_job_and_alerts(config, workspace):
    alerts = []
    pipe = Pipeline(
        config,
        MockChatbot(),
        workspace["ledger"],
        workspace["fingerprints"],
        tripwire_alerter=lambda hits, where="", job_id=None: alerts.append(
            (hits, where, job_id)),
    )
    job = {"id": "tw1", "text": "do it with " + DECOY_KEYS[1], "target": "generic"}
    result = pipe.run(job)
    assert result["status"] == "failed"
    assert "tripwire" in result["reason"]
    assert result["tripwire"] == [DECOY_KEYS[1]]
    assert alerts == [([DECOY_KEYS[1]], "factory pipeline", "tw1")]
    assert "tripwire" in pipe._ledger.states("tw1")


def test_pipeline_normal_job_unaffected(pipeline):
    result = pipeline.run({"id": "ok1", "text": "add a readme", "target": "generic"})
    assert result.get("tripwire") is None


def test_decoys_planted_where_leaks_reach():
    plants = [
        REPO_ROOT / "config.decoy.json",
        REPO_ROOT / "research" / "tripwire_decoys.txt",
        REPO_ROOT / "phone" / "chatgpt_share" / "decoy_config.json",
    ]
    for path in plants:
        text = path.read_text(encoding="utf-8")
        for decoy in DECOY_KEYS:
            assert decoy in text, f"{decoy} missing from {path}"
    config = json.loads(plants[0].read_text(encoding="utf-8"))
    assert config["provider_keys"]["alpha"] == DECOY_KEYS[0]


def test_pickup_hook_list_matches_canonical():
    source = (REPO_ROOT / "phone" / "hermes_pickup" / "pickup.py").read_text(
        encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "DECOY_KEYS" for t in node.targets
        ):
            assert ast.literal_eval(node.value) == DECOY_KEYS
            return
    raise AssertionError("DECOY_KEYS not found in pickup.py")
