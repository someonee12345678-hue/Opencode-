"""Offline routing and fallback. Executors and allowance readings are supplied by callers."""

from datetime import datetime, timezone

from research.architecture import router_math

from panel.envelope import validate


class Router:
    def __init__(self, lanes, ledger):
        self.lanes = list(lanes)
        self.by_name = {lane["name"]: lane for lane in self.lanes}
        self.ledger = ledger

    def _eligible(self, lane, job, legal):
        if not lane["on"] or lane["capabilities"].get(job["kind"]) not in {"ok", "strong"}:
            return False
        if job["target"] != "any" and lane["target"] != job["target"]:
            return False
        if job["privacy"] == "kid" and (
            lane["target"] != "laptop" or not lane["kid_safe"] or lane.get("owner_only", False)
        ):
            return False
        if lane["provider"] == "deepseek" and legal:
            return False
        if lane["provider"] == "google" and job["privacy"] != "public":
            return False
        if lane["name"] == "qwen-web" and (job["privacy"] != "public" or legal):
            return False
        return True

    def _log(self, event, lane, kind, error=None, next_action=None):
        self.ledger.append(event=event, lane=lane, kind=kind, error=error, next_action=next_action)

    def route(self, job, *, execute=None, allowance=None, legal=True,
              approved_by=None, verify_signature=None):
        """Route and optionally execute a job, retrying eligible lanes on failure.

        legal defaults to True: callers may pass False only after classifying the
        task as non-legal. Unknown allowance is not a claim of remaining budget.
        """
        validate(job)
        if job["deadline"] is not None and datetime.fromisoformat(
            job["deadline"].replace("Z", "+00:00")
        ) <= datetime.now(timezone.utc):
            self._log("decision", None, job["kind"], "deadline_expired", "stalled")
            return {"status": "stalled", "reason": "deadline_expired"}
        if job["kind"] == "control" and (
            verify_signature is None or not verify_signature(job)
        ):
            self._log("decision", None, job["kind"], "signature_unverified", "stalled")
            return {"status": "stalled", "reason": "signature_unverified"}
        if job["approval"] != "none" and approved_by != job["approval"]:
            self._log("decision", None, job["kind"], "approval_required", "needs_approval")
            return {"status": "needs_approval", "approval": job["approval"]}

        candidates = [lane for lane in self.lanes if self._eligible(lane, job, legal)]
        preferred = None
        while candidates:
            lane = next((item for item in candidates if item["name"] == preferred), candidates[0])
            candidates.remove(lane)
            name = lane["name"]
            preferred = lane.get("backup")
            next_lane = next((item["name"] for item in candidates if item["name"] == preferred),
                             candidates[0]["name"] if candidates else "stalled")
            if allowance is not None:
                try:
                    budget = allowance(lane)
                    if budget is not None:
                        remaining = router_math.budget_left(
                            budget, budget["used_tokens"], budget["used_requests"]
                        )
                        projected = budget.get("projected_tokens", 0)
                        reserve = budget.get("reserve_tokens", 0)
                        if projected < 0 or reserve < 0:
                            raise ValueError("invalid budget")
                        if remaining["exhausted"] or remaining["tokens_left"] < projected + reserve:
                            self._log("decision", name, job["kind"], "allowance_exhausted", next_lane)
                            continue
                except (KeyError, TypeError, ValueError):
                    self._log("decision", name, job["kind"], "allowance_invalid", next_lane)
                    continue
            if not lane["automatic"]:
                self._log("decision", name, job["kind"], None, "manual")
                return {"status": "manual", "lane": name}
            if execute is None:
                self._log("decision", name, job["kind"], None, "selected")
                return {"status": "selected", "lane": name}
            self._log("decision", name, job["kind"], None, "execute")
            try:
                result = execute(lane, job)
                if isinstance(result, dict) and result.get("status") == "failed":
                    raise RuntimeError("execution failed")
            except Exception:
                self._log("failed_run", name, job["kind"], "execution_failed", next_lane)
                continue
            return {"status": "done", "lane": name, "result": result}
        self._log("decision", None, job["kind"], "no_capable_lane", "stalled")
        return {"status": "stalled", "reason": "no_capable_lane"}
