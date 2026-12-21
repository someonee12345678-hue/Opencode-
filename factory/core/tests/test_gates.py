"""Policy gates: auto-approve vs escalate, protected paths, review record."""

from factory.gates import PolicyGate


PROOF = {
    "ok": True,
    "review": {
        "reviewer": "second-company-model",
        "verdict": "pass",
    },
}


def test_policy_green_auto_approves(gate):
    decision = gate.decide(
        {"_changed_paths": ("src/app.py",)},
        PROOF,
        "line1\nline2",
        PROOF["review"],
    )
    assert decision["action"] == "auto_approve"
    assert decision["reason"] == "policy green"


def test_protected_path_escalates(gate):
    decision = gate.decide(
        {"_changed_paths": ("infra/main.tf",)},
        PROOF,
        "small",
        PROOF["review"],
    )
    assert decision["action"] == "escalate"
    assert "protected" in decision["reason"]


def test_high_risk_path_escalates_for_cross_company_review(gate):
    decision = gate.decide(
        {"_changed_paths": ("security/auth.py",)},
        PROOF,
        "small",
        PROOF["review"],
    )
    assert decision["action"] == "escalate"
    assert "cross-company" in decision["reason"]


def test_oversized_diff_escalates(gate):
    decision = gate.decide(
        {"_changed_paths": ("src/big.py",)},
        PROOF,
        "\n" * 500,
        PROOF["review"],
    )
    assert decision["action"] == "escalate"
    assert "over budget" in decision["reason"]


def test_review_record_is_always_kept(gate):
    review = {
        "reviewer": "second-company-model",
        "verdict": "pass",
    }
    decision = gate.decide(
        {"_changed_paths": ()},
        PROOF,
        "x",
        review,
    )
    assert decision["review"] == review


def test_auto_approval_disabled_escalates(gate):
    gate._auto = False
    decision = gate.decide(
        {"_changed_paths": ()},
        PROOF,
        "small",
        PROOF["review"],
    )
    assert decision["action"] == "escalate"
    assert decision["reason"] == "auto-approval disabled"


def test_rollback_is_armed():
    artifact = {
        "previous": "build-41",
        "built_at": "2026-12-21T00:00:00Z",
    }
    rolled = PolicyGate.rollback(artifact)
    assert rolled["rolled_back_to"] == "build-41"
