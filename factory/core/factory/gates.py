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
        checker = config.get("checker", {})
        threshold = (
            checker.get("pass_confidence", 0.8)
            if isinstance(checker, dict) else 0.8
        )
        if (not isinstance(threshold, (int, float))
                or isinstance(threshold, bool)
                or not 0.0 <= threshold <= 1.0):
            raise ValueError("checker pass_confidence must be between 0 and 1")
        self._pass_confidence = float(threshold)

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
        skipped_work = proof.get("skipped_work")
        if skipped_work is not None and not skipped_work.get("ok"):
            return {
                "action": "escalate",
                "reason": "unreported skip or change",
                "review": review,
            }
        confidence = proof.get("confidence")
        calibration = proof.get("calibration")
        if confidence is not None and isinstance(calibration, dict):
            # B28: cutoffs come from the calibrated numbers. An UNDECIDED
            # lane (too few records) never passes on its own; below the
            # calibrated cutoff the job escalates to the next stronger
            # lane in the register, then to Micah (caller resolves it).
            if calibration.get("status") != "CALIBRATED" or not calibration.get(
                "passes_alone", False
            ):
                return {
                    "action": "escalate",
                    "reason": "lane UNDECIDED: too few calibration records",
                    "review": review,
                    "next": "stronger_lane",
                }
            cutoff = calibration.get("pass_cutoff", self._pass_confidence)
            if confidence < cutoff:
                return {
                    "action": "escalate",
                    "reason": (
                        "low confidence %.2f below calibrated threshold %.2f"
                        % (confidence, cutoff)
                    ),
                    "review": review,
                    "next": "stronger_lane",
                }
        elif confidence is not None and confidence < self._pass_confidence:
            return {
                "action": "escalate",
                "reason": (
                    "low confidence %.2f below threshold %.2f"
                    % (confidence, self._pass_confidence)
                ),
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
