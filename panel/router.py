"""Offline routing and fallback. Executors and allowance readings are supplied by callers."""

from datetime import datetime, timezone
from math import isfinite

from research.architecture import router_math

from panel.envelope import validate
from panel.critics import critic_author


def cascade_estimate(measurements):
    """Estimate a measured cascade, using certified quality bounds supplied by the caller."""
    reach = router_math.reach_from_pass([item["pass_probability"] for item in measurements])
    return router_math.expected_cascade(
        [item["cost"] for item in measurements],
        [item["quality"] for item in measurements],
        reach,
    )


class Router:
    def __init__(self, lanes, ledger, score_store=None):
        self.lanes = list(lanes)
        self.by_name = {lane["name"]: lane for lane in self.lanes}
        self.ledger = ledger
        self.score_store = score_store

    def _score(self, lane, kind):
        if self.score_store is None:
            return 0.5
        return self.score_store.score(lane["name"], kind)

    def _eligible(self, lane, job, legal, source_lane=None):
        if (not lane["on"] or lane.get("owner_only", False)
                or lane["capabilities"].get(job["kind"]) not in {"ok", "strong"}):
            return False
        if source_lane in lane.get("blocked_sources", ()):
            return False
        if job["target"] != "any" and lane["target"] != job["target"]:
            return False
        if job["privacy"] == "kid" and (
            lane["target"] != "laptop" or not lane["kid_safe"] or lane.get("owner_only", False)
        ):
            return False
        if job["privacy"] == "micah" and lane["target"] not in {"phone", "panel"}:
            return False
        if lane["provider"] == "deepseek" and legal:
            return False
        if lane["provider"] == "google" and job["privacy"] != "public":
            return False
        if lane["name"] in {"qwen-web", "qwen-paste"} and (job["privacy"] != "public" or legal):
            return False
        return True

    def _log(self, event, lane, kind, error=None, next_action=None, *, privacy, reference=None):
        self.ledger.append(
            event=event, lane=lane, kind=kind, privacy=privacy,
            error=error, next_action=next_action, reference=reference,
        )

    def route(self, job, *, execute=None, allowance=None, legal=True,
              approved_by=None, verify_signature=None, measurements=None, policy=None,
              reconcile_failures=False, meter=None, source_lane=None):
        """Route and optionally execute a job, retrying eligible lanes on failure.

        legal defaults to True: callers may pass False only after classifying the
        task as non-legal. Unknown allowance is not a claim of remaining budget.
        """
        validate(job)
        author = critic_author(job)
        if author is not None and author not in self.by_name:
            raise ValueError("unknown critic author lane")
        if job["deadline"] is not None and datetime.fromisoformat(
            job["deadline"].replace("Z", "+00:00")
        ) <= datetime.now(timezone.utc):
            self._log("decision", None, job["kind"], "deadline_expired", "stalled",
                      privacy=job["privacy"])
            return {"status": "stalled", "reason": "deadline_expired"}
        if job["kind"] == "control" and (
            verify_signature is None or not verify_signature(job)
        ):
            self._log("decision", None, job["kind"], "signature_unverified", "stalled",
                      privacy=job["privacy"])
            return {"status": "stalled", "reason": "signature_unverified"}
        if job["approval"] != "none" and approved_by != job["approval"]:
            self._log("decision", None, job["kind"], "approval_required", "needs_approval",
                      privacy=job["privacy"])
            return {"status": "needs_approval", "approval": job["approval"]}

        author_provider = self.by_name[author].get("provider") if author else None
        candidates = [
            lane for lane in self.lanes
            if (author is None or (
                author_provider not in {None, "", "unknown"}
                and lane.get("provider") not in {None, "", "unknown", author_provider}
                and lane["name"] != author
            )) and self._eligible(lane, job, legal, source_lane=source_lane)
        ]
        if policy is not None:
            tiers = policy["allowed_tiers"]
            if not isinstance(tiers, (list, tuple)) or any(
                not isinstance(tier, str) or not tier for tier in tiers
            ) or len(set(tiers)) != len(tiers):
                raise ValueError("allowed_tiers must be an ordered list of unique tier names")
            candidates = [
                lane for lane in candidates
                if lane.get("tier") in tiers
                and (lane.get("tier") != policy["top_tier"] or policy["human_ok"] is True)
            ]
        if measurements is not None and candidates and all(
            item["name"] in measurements for item in candidates
        ):
            estimates = [measurements[item["name"]] for item in candidates]
            for estimate in estimates:
                if any(not isinstance(estimate[key], (int, float))
                       or isinstance(estimate[key], bool) or not isfinite(estimate[key])
                       for key in ("cost", "quality", "pass_probability")):
                    raise ValueError("cascade measurements must be finite numbers")
            cascade_estimate(estimates)
            candidates.sort(key=lambda item: measurements[item["name"]]["cost"])
        elif candidates:
            order = {lane["name"]: index for index, lane in enumerate(self.lanes)}
            candidates.sort(
                key=lambda lane: (-self._score(lane, job["kind"]), order[lane["name"]])
            )
        preferred = None
        attempted = False
        while candidates:
            lane = next((item for item in candidates if item["name"] == preferred), candidates[0])
            candidates.remove(lane)
            name = lane["name"]
            if not attempted and policy is not None and job["kind"] not in policy["escalate_kinds"]:
                starting_tier = tiers.index(lane["tier"])
                candidates = [item for item in candidates
                              if tiers.index(item["tier"]) <= starting_tier]
            attempted = True
            preferred = lane.get("backup")
            next_lane = next((item["name"] for item in candidates if item["name"] == preferred),
                             candidates[0]["name"] if candidates else "stalled")
            if meter is not None:
                try:
                    exhausted = meter(name) == "exhausted"
                except Exception:
                    exhausted = False
                if exhausted:
                    self._log("decision", name, job["kind"], "allowance_exhausted", next_lane,
                              privacy=job["privacy"])
                    continue
            if allowance is None and execute is not None and lane["automatic"]:
                self._log("decision", name, job["kind"], "allowance_unknown", next_lane,
                          privacy=job["privacy"])
                continue
            if allowance is not None and lane["automatic"]:
                try:
                    budget = allowance(lane)
                    if budget is None:
                        self._log("decision", name, job["kind"], "allowance_unknown", next_lane,
                                  privacy=job["privacy"])
                        continue
                    for key in ("daily_token_budget", "daily_request_budget",
                                "used_tokens", "used_requests", "projected_tokens", "reserve_tokens"):
                        value = budget[key]
                        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                            raise ValueError("invalid budget")
                    remaining = router_math.budget_left(
                        budget, budget["used_tokens"], budget["used_requests"]
                    )
                    if (remaining["exhausted"] or remaining["tokens_left"]
                            < budget["projected_tokens"] + budget["reserve_tokens"]):
                        self._log("decision", name, job["kind"], "allowance_exhausted", next_lane,
                                  privacy=job["privacy"])
                        continue
                except Exception:
                    self._log("decision", name, job["kind"], "allowance_invalid", next_lane,
                              privacy=job["privacy"])
                    continue
            if not lane["automatic"]:
                self._log("decision", name, job["kind"], None, "manual",
                          privacy=job["privacy"])
                return {"status": "manual", "lane": name}
            if execute is None:
                self._log("decision", name, job["kind"], None, "selected",
                          privacy=job["privacy"])
                return {"status": "selected", "lane": name}
            self._log("decision", name, job["kind"], None, "execute",
                      privacy=job["privacy"])
            try:
                result = execute(lane, job)
            except Exception:
                if reconcile_failures:
                    self._log("failed_run", name, job["kind"], "execution_uncertain", "reconcile",
                              privacy=job["privacy"], reference=job["id"])
                    return {"status": "uncertain", "lane": name}
                self._log("failed_run", name, job["kind"], "execution_failed", next_lane,
                          privacy=job["privacy"], reference=job["id"])
                continue
            if isinstance(result, dict):
                if result.get("status") == "uncertain":
                    self._log("failed_run", name, job["kind"], "execution_uncertain", "reconcile",
                              privacy=job["privacy"], reference=job["id"])
                    return {"status": "uncertain", "lane": name}
                if result.get("status") == "failed":
                    if reconcile_failures and result.get("retry_safe") is not True:
                        self._log("failed_run", name, job["kind"], "execution_uncertain", "reconcile",
                                  privacy=job["privacy"], reference=job["id"])
                        return {"status": "uncertain", "lane": name}
                    self._log("failed_run", name, job["kind"], "execution_failed", next_lane,
                              privacy=job["privacy"], reference=job["id"])
                    continue
                if result.get("passed") is False:
                    if reconcile_failures and result.get("retry_safe") is not True:
                        self._log("failed_run", name, job["kind"], "execution_uncertain", "reconcile",
                                  privacy=job["privacy"], reference=job["id"])
                        return {"status": "uncertain", "lane": name}
                    self._log("failed_run", name, job["kind"], "quality_check_failed", next_lane,
                              privacy=job["privacy"], reference=job["id"])
                    continue
                if result.get("status") == "queued":
                    return {"status": "queued", "lane": name, "result": result}
            return {"status": "done", "lane": name, "result": result}
        self._log("decision", None, job["kind"], "no_capable_lane", "stalled",
                  privacy=job["privacy"])
        return {"status": "stalled", "reason": "no_capable_lane"}
