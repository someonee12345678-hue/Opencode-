"""Self-audit: aggregate failure patterns and propose repairs through the gate."""


class SelfAudit:
    def __init__(
        self,
        fingerprints,
        ledger,
        gate,
        min_sample=3,
        feedback_source=None,
    ):
        self._fp = fingerprints
        self._ledger = ledger
        self._gate = gate
        self._min = min_sample
        self._feedback_source = feedback_source

    def _record(self, job_id, state, detail):
        if self._ledger is not None:
            self._ledger.record(
                job_id,
                state,
                detail,
            )

    def feedback_proposals(self):
        """Build review jobs. The normal factory queue applies the policy gate."""
        if self._feedback_source is None:
            return []
        import re
        return [
            {"id": f"routing-feedback-{code}", "target": "generic", "origin": "self-audit",
             "text": f"Propose one routing rule change for repeated owner disagreements "
                     f"with reason code {code}. Keep existing approvals and gates."}
            for code in self._feedback_source()
            if isinstance(code, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", code)
        ]

    def run(self):
        """Return a repair proposal after the same failure repeats."""
        snapshot = getattr(self._fp, "snapshot", None)
        store = snapshot() if callable(snapshot) else getattr(self._fp, "_data", {})
        counts = {}
        for key, entry in store.items():
            error = entry.get("error", "")
            if not error:
                continue
            counts.setdefault(error, []).append(key)

        if not counts:
            return None

        worst_error, keys = max(
            counts.items(),
            key=lambda item: len(item[1]),
        )
        if len(keys) < self._min:
            return None

        proposal = {
            "id": "self-audit-%d" % max(len(store), 1),
            "text": (
                "Recurring failure x%d: '%s'. "
                "Tighten the check that catches it earliest."
                % (len(keys), worst_error)
            ),
            "target": "generic",
            "origin": "self-audit",
        }
        self._record(
            proposal["id"],
            "proposed",
            "self-audit: %d hits" % len(keys),
        )
        return proposal
