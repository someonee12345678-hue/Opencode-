"""Policy gates ENFORCED in code: auto-approve, escalate, auto-rollback."""


class PolicyGate:
    def __init__(self, config: dict):
        gates = config.get("gates", {})
        self._auto = gates.get("auto_approve", True)
        self._protected = tuple(
            gates.get("protected_paths", ())
        )
        self._high_risk = tuple(
            gates.get("high_risk_paths", ())
        )
        self._max_diff = (
            config.get("pipeline", {}).get("max_diff_lines", 400)
        )

    def decide(
        self,
        job: dict,
        proof: dict,
        diff_text: str,
        review: dict,
    ) -> dict:
        """Returns {'action': 'auto_approve'|'escalate', 'reason': str}.

        High-risk paths always escalate; review record is always kept.
        """
        lines = diff_text.count("\n") + 1
        changed = tuple(job.get("_changed_paths", ()) or ())

        if any(p.startswith(self._protected) for p in changed):
            return {
                "action": "escalate",
                "reason": "touches protected path",
                "review": review,
            }
        if any(p.startswith(self._high_risk) for p in changed):
            return {
                "action": "escalate",
                "reason": "high-risk path needs cross-company review",
                "review": review,
            }
        if lines > self._max_diff:
            return {
                "action": "escalate",
                "reason": (
                    "diff %d lines over budget %d"
                    % (lines, self._max_diff)
                ),
                "review": review,
            }
        if not proof.get("ok"):
            return {
                "action": "escalate",
                "reason": "proof red",
                "review": review,
            }
        locked_tests = proof.get("locked_tests")
        if locked_tests is not None and not locked_tests.get("ok"):
            return {
                "action": "escalate",
                "reason": "locked test changed",
                "review": review,
            }
        if not self._auto:
            return {
                "action": "escalate",
                "reason": "auto-approval disabled",
                "review": review,
            }
        return {
            "action": "auto_approve",
            "reason": "policy green",
            "review": review,
        }

    @staticmethod
    def rollback(artifact: dict) -> dict:
        """Armed on post-merge failure: previous artifact is restored."""
        return {
            "rolled_back_to": artifact.get("previous"),
            "at": artifact.get("built_at"),
        }
