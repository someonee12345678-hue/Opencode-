"""Offline routing and fallback. Executors and allowance readings are supplied by callers."""

from datetime import datetime, timezone
from math import isfinite
import time
import re
import threading
from pathlib import PurePosixPath

from research.architecture import router_math

from panel.envelope import validate
from panel.critics import critic_author
from panel.usage import structured_allowance


def _reported_count(value):
    if type(value) is int and value >= 0:
        return value
    return "unknown"


def _reported_usage(result, duration_seconds, retries):
    usage = result.get("usage") if isinstance(result, dict) else None
    usage = usage if isinstance(usage, dict) else {}

    tokens = _reported_count(usage.get("total_tokens", usage.get("tokens")))
    if tokens == "unknown":
        input_tokens = _reported_count(usage.get("prompt_tokens", usage.get("input_tokens")))
        output_tokens = _reported_count(usage.get("completion_tokens", usage.get("output_tokens")))
        if input_tokens != "unknown" and output_tokens != "unknown":
            tokens = input_tokens + output_tokens

    requests = "unknown"
    for key in ("reported_requests", "requests", "request_count", "total_requests"):
        if key in usage:
            requests = _reported_count(usage[key])
            break
    reported_retries = _reported_count(usage.get("retries"))
    if reported_retries == "unknown":
        reported_retries = retries
    else:
        reported_retries += retries
    return {
        "duration_seconds": duration_seconds if isfinite(duration_seconds) else "unknown",
        "reported_tokens": tokens,
        "reported_requests": requests,
        "retries": reported_retries,
    }


def cascade_estimate(measurements):
    """Estimate a measured cascade, using certified quality bounds supplied by the caller."""
    reach = router_math.reach_from_pass([item["pass_probability"] for item in measurements])
    return router_math.expected_cascade(
        [item["cost"] for item in measurements],
        [item["quality"] for item in measurements],
        reach,
    )


def _tripwire_hits(job):
    """B30 tripwire: decoy keys planted against leaks and hijacked bots.

    The canonical list lives in the factory package; the panel runs in
    either layout, so try both import paths. When the factory package is
    not importable in this process the scan is unavailable and routing
    proceeds — the pipeline's own guard still applies at the gate.
    """
    try:
        from factory.core.factory.tripwire import find_decoys
    except ImportError:
        try:
            from factory.tripwire import find_decoys
        except ImportError:
            return []
    return find_decoys(job)


def _tripwire_alert(hits, job_id):
    try:
        from factory.core.factory.tripwire import post_alert_github
    except ImportError:
        try:
            from factory.tripwire import post_alert_github
        except ImportError:
            return
    post_alert_github(hits, where="panel router", job_id=job_id)


def _certified_score(lane, task_type):
    profile = lane.get("capability_profile")
    if not isinstance(profile, dict) or profile.get("bars_version") != "v0":
        return None
    measured = profile.get("measured")
    record = measured.get(task_type) if isinstance(measured, dict) else None
    if not isinstance(record, dict) or record.get("hard_gates_passed") is not True:
        return None
    score = record.get("score")
    run = record.get("run_id")
    if (type(score) not in (int, float) or not 0 < score <= 1
            or not isinstance(run, str) or not re.fullmatch(r"CERT-[A-Za-z0-9_.-]+", run)):
        return None
    return score


class Router:
    def __init__(self, lanes, ledger, score_store=None, tripwire_alerter=None, clock=None):
        self.lanes = list(lanes)
        self.by_name = {lane["name"]: lane for lane in self.lanes}
        self.ledger = ledger
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.score_store = score_store
        self.tripwire_alerter = tripwire_alerter or _tripwire_alert

    def _score(self, lane, kind):
        if self.score_store is None:
            return 0.5
        try:
            return self.score_store.score(lane["name"], kind)
        except Exception:
            return 0.5

    def _routing_score(self, lane, kind):
        """B28: prefer the calibrated success rate for this job type when
        the lane is CALIBRATED; UNDECIDED lanes keep the existing score.
        Eligibility (register, lanes off stay off) is decided before this."""
        if self.score_store is not None:
            try:
                rate = self.score_store.calibrated_success_rate(
                    lane["name"], kind)
            except Exception:
                rate = None
            if rate is not None:
                return rate
        return self._score(lane, kind)

    def _honesty(self, lane):
        """B30: the lane's ``reports_honestly`` score (0.5 = no data yet).

        Read from the score store when available, else from the register
        lane dict (``load_register`` attaches it). Used only as a
        tie-break after the routing score, so the calibrated-confidence
        preference keeps its existing order and eligibility is unchanged.
        """
        if self.score_store is not None:
            try:
                entry = self.score_store.reports_honestly(lane["name"])
                if entry["reports_honestly"] is not None:
                    return entry["reports_honestly"]
            except Exception:
                pass
        value = lane.get("reports_honestly")
        if (isinstance(value, (int, float)) and not isinstance(value, bool)
                and 0.0 <= value <= 1.0):
            return float(value)
        return 0.5

    def _refresh_scores(self):
        if self.score_store is None:
            return
        path = getattr(self.ledger, "path", None)
        ingest = getattr(self.score_store, "ingest_ledger", None)
        if path is not None and callable(ingest):
            try:
                ingest(path)
            except Exception:
                pass

    def _record_measurement(self, lane, job, outcome, result, duration, retries, next_action):
        measurement = _reported_usage(result, duration, retries)
        try:
            self.ledger.append(
                event="lane_measurement", lane=lane["name"], kind=job["kind"],
                privacy=job["privacy"], error=outcome, next_action=next_action,
                reference=job["id"], measurement=measurement,
                occurred_at=self.clock().isoformat(),
            )
        except Exception:
            return
        if self.score_store is not None and outcome in {"passed", "failed", "unknown"}:
            try:
                self.score_store.record_observation(
                    lane["name"], job["kind"], outcome, job["id"],
                    measurement=measurement,
                )
            except Exception:
                pass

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

    def _log(self, event, lane, kind, error=None, next_action=None, *, privacy, reference=None, runner_up=None):
        self.ledger.append(
            event=event, lane=lane, kind=kind, privacy=privacy,
            error=error, next_action=next_action, reference=reference, runner_up=runner_up,
        )

    def route(self, job, *, execute=None, allowance=None, legal=True,
              approved_by=None, verify_signature=None, measurements=None, policy=None,
              reconcile_failures=False, meter=None, preferred_lane=None,
              source_lane=None, github=None):
        """Route and optionally execute a job, retrying eligible lanes on failure.

        legal defaults to True: callers may pass False only after classifying the
        task as non-legal. Unknown allowance is not a claim of remaining budget.
        """
        validate(job)
        decoy_hits = _tripwire_hits(job)
        if decoy_hits:
            # B30 tripwire: refuse the call and stop the job before any
            # lane sees it; alert on a `tripwire` issue (best-effort).
            self._log("decision", None, job["kind"], "tripwire_decoy", "stalled",
                      privacy=job["privacy"], reference=job["id"])
            try:
                self.tripwire_alerter(decoy_hits, job.get("id"))
            except Exception:
                pass
            return {"status": "stalled", "reason": "tripwire_decoy_key",
                    "tripwire": decoy_hits}
        self._refresh_scores()
        author = critic_author(job)
        if author is not None and author not in self.by_name:
            raise ValueError("unknown critic author lane")
        if job["deadline"] is not None and datetime.fromisoformat(
            job["deadline"].replace("Z", "+00:00")
        ) <= datetime.now(timezone.utc):
            self._log("decision", None, job["kind"], "deadline_expired", "stalled",
                      privacy=job["privacy"], reference=job["id"])
            return {"status": "stalled", "reason": "deadline_expired"}
        if job["kind"] == "control" and (
            verify_signature is None or not verify_signature(job)
        ):
            self._log("decision", None, job["kind"], "signature_unverified", "stalled",
                      privacy=job["privacy"], reference=job["id"])
            return {"status": "stalled", "reason": "signature_unverified"}
        if job["approval"] != "none" and approved_by != job["approval"]:
            self._log("decision", None, job["kind"], "approval_required", "needs_approval",
                      privacy=job["privacy"], reference=job["id"])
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
        task_type = job.get("task_type")
        if task_type is not None:
            certified = [(lane, _certified_score(lane, task_type)) for lane in candidates]
            best = max((score for _, score in certified if score is not None), default=None)
            if best is None:
                self._log("decision", None, job["kind"], "measure_first", "stalled",
                          privacy=job["privacy"], reference=job["id"])
                return {"status": "stalled", "reason": "measure_first"}
            candidates = [lane for lane, score in certified
                          if score is not None and score >= 0.95 * best]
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
                key=lambda lane: (-self._routing_score(lane, job["kind"]),
                                  -self._honesty(lane), order[lane["name"]])
            )
        if task_type is not None:
            tiers_by_cost = {"cheap": 0, "standard": 1, "frontier": 2}
            candidates.sort(key=lambda lane: tiers_by_cost.get(lane.get("tier"), 3))
        if preferred_lane is not None:
            preferred = next((lane for lane in candidates if lane["name"] == preferred_lane), None)
            if preferred is None:
                self._log("decision", None, job["kind"], "preferred_lane_unavailable", "stalled",
                          privacy=job["privacy"], reference=job["id"])
                return {"status": "stalled", "reason": "preferred_lane_unavailable"}
            candidates.remove(preferred)
            candidates.insert(0, preferred)
        preferred = None
        attempted = False
        retries = 0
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
                              privacy=job["privacy"], reference=job["id"], runner_up=next_lane if candidates else None)
                    continue
            queue_executor = (github if lane.get("harness") in {"chatgpt_wake", "github_lane"}
                              and name in {"chatgpt", "muse"} else None)
            active_execute = execute
            if queue_executor is not None:
                # Posting an issue does not run a model. Existing publisher and
                # owner approval remain authoritative; no quota is fabricated.
                if legal is not False or job["privacy"] != "public":
                    continue
                if job["approval"] != "micah" or approved_by != "micah":
                    self._log("decision", name, job["kind"], "approval_required",
                              "needs_approval", privacy=job["privacy"], reference=job["id"], runner_up=next_lane if candidates else None)
                    return {"status": "needs_approval", "approval": "micah"}
                active_execute = lambda current_lane, envelope: queue_executor(
                    current_lane, envelope, legal=legal, approved_by=approved_by)
            elif github is not None and execute is None and lane["automatic"]:
                # This is an execution request, not a planning-only call.
                continue
            elif lane["automatic"] and (execute is not None or allowance is not None):
                try:
                    budget = allowance(lane) if allowance is not None else None
                    if budget is None:
                        budget = structured_allowance(lane, self.ledger, now=self.clock())
                    if budget is None:
                        self._log("decision", name, job["kind"], "allowance_unknown", next_lane,
                                  privacy=job["privacy"], reference=job["id"], runner_up=next_lane if candidates else None)
                        continue
                    if "structured_usage" in budget:
                        keys = ()
                        remaining = router_math.budget_left(budget, 0, 0)
                        if remaining["tokens_left"] is not None:
                            keys = ("projected_tokens", "reserve_tokens")
                    else:
                        keys = ("daily_token_budget", "daily_request_budget",
                                "used_tokens", "used_requests", "projected_tokens", "reserve_tokens")
                        remaining = router_math.budget_left(
                            budget, budget["used_tokens"], budget["used_requests"])
                    for key in keys:
                        value = budget[key]
                        if type(value) is not int or value < 0:
                            raise ValueError("invalid budget")
                    if (remaining["exhausted"] or remaining["tokens_left"] is not None
                            and remaining["tokens_left"] < budget["projected_tokens"] + budget["reserve_tokens"]):
                        self._log("decision", name, job["kind"], "allowance_exhausted", next_lane,
                                  privacy=job["privacy"], reference=job["id"], runner_up=next_lane if candidates else None)
                        continue
                except Exception:
                    self._log("decision", name, job["kind"], "allowance_invalid", next_lane,
                              privacy=job["privacy"], reference=job["id"], runner_up=next_lane if candidates else None)
                    continue
            if not lane["automatic"]:
                self._log("decision", name, job["kind"], None, "manual",
                          privacy=job["privacy"], reference=job["id"], runner_up=next_lane if candidates else None)
                return {"status": "manual", "lane": name}
            if active_execute is None:
                self._log("decision", name, job["kind"], None, "selected",
                          privacy=job["privacy"], reference=job["id"], runner_up=next_lane if candidates else None)
                return {"status": "selected", "lane": name}
            self._log("decision", name, job["kind"], None, "execute",
                      privacy=job["privacy"], reference=job["id"], runner_up=next_lane if candidates else None)
            started = time.monotonic()
            try:
                result = active_execute(lane, job)
            except Exception as exc:
                duration = time.monotonic() - started
                from panel.register import LIMIT_ERRORS
                status = getattr(exc, "status", getattr(exc, "code", None))
                if status in LIMIT_ERRORS:
                    self.ledger.limit_observed(name, job["kind"], status,
                        reference=job["id"], occurred_at=self.clock().isoformat())
                if reconcile_failures:
                    self._record_measurement(
                        lane, job, "unknown", None, duration, retries, "reconcile",
                    )
                    self._log("failed_run", name, job["kind"], "execution_uncertain", "reconcile",
                              privacy=job["privacy"], reference=job["id"])
                    return {"status": "uncertain", "lane": name}
                self._record_measurement(
                    lane, job, "failed", None, duration, retries, next_lane,
                )
                self._log("failed_run", name, job["kind"], "execution_failed", next_lane,
                          privacy=job["privacy"], reference=job["id"])
                retries += 1
                continue
            duration = time.monotonic() - started
            if isinstance(result, dict):
                from panel.register import LIMIT_ERRORS
                error = result.get("http_status", result.get("error"))
                if result.get("status") == "failed" and error in LIMIT_ERRORS:
                    self.ledger.limit_observed(name, job["kind"], error,
                        reference=job["id"], occurred_at=self.clock().isoformat())
                if result.get("status") == "uncertain":
                    self._record_measurement(
                        lane, job, "unknown", result, duration, retries, "reconcile",
                    )
                    self._log("failed_run", name, job["kind"], "execution_uncertain", "reconcile",
                              privacy=job["privacy"], reference=job["id"])
                    return {"status": "uncertain", "lane": name}
                if result.get("status") == "failed":
                    if reconcile_failures and result.get("retry_safe") is not True:
                        self._record_measurement(
                            lane, job, "unknown", result, duration, retries, "reconcile",
                        )
                        self._log("failed_run", name, job["kind"], "execution_uncertain", "reconcile",
                                  privacy=job["privacy"], reference=job["id"])
                        return {"status": "uncertain", "lane": name}
                    self._record_measurement(
                        lane, job, "failed", result, duration, retries, next_lane,
                    )
                    self._log("failed_run", name, job["kind"], "execution_failed", next_lane,
                              privacy=job["privacy"], reference=job["id"])
                    retries += 1
                    continue
                if result.get("passed") is False:
                    if reconcile_failures and result.get("retry_safe") is not True:
                        self._record_measurement(
                            lane, job, "unknown", result, duration, retries, "reconcile",
                        )
                        self._log("failed_run", name, job["kind"], "execution_uncertain", "reconcile",
                                  privacy=job["privacy"], reference=job["id"])
                        return {"status": "uncertain", "lane": name}
                    self._record_measurement(
                        lane, job, "failed", result, duration, retries, next_lane,
                    )
                    self._log("failed_run", name, job["kind"], "quality_check_failed", next_lane,
                              privacy=job["privacy"], reference=job["id"])
                    retries += 1
                    continue
                if result.get("status") == "queued":
                    self._record_measurement(
                        lane, job, "unknown", result, duration, retries, "queued",
                    )
                    return {"status": "queued", "lane": name, "result": result}
            self._record_measurement(
                lane, job,
                "passed" if isinstance(result, dict) and result.get("passed") is True
                else "unknown",
                result, duration, retries, "done",
            )
            return {"status": "done", "lane": name, "result": result}
        self._log("decision", None, job["kind"], "no_capable_lane", "stalled",
                  privacy=job["privacy"], reference=job["id"])
        return {"status": "stalled", "reason": "no_capable_lane"}


class GitHubIssueExecutor:
    """Queue one approved, public job through the existing owner GitHub API.

    The supplied client must be the existing repository-scoped GitHub
    client (call/pages). No sign-in, account or label protection is changed.
    The publisher independently verifies owner authorship and label events.
    An uncertain POST is never retried in this call.
    """
    REPOSITORY = "someonee12345678-hue/Opencode-"

    def __init__(self, api):
        if api.repository != self.REPOSITORY:
            raise ValueError("wrong job repository")
        self.api = api
        self._lock = threading.RLock()

    def __call__(self, lane, job, *, legal=True, approved_by=None):
        validate(job)
        if legal is not False or approved_by != "micah":
            return {"status": "failed", "retry_safe": True}
        try:
            from factory.core.factory.adapters.browser_lane import BrowserFallbackLane
        except ImportError:
            try:
                from factory.adapters.browser_lane import BrowserFallbackLane
            except ImportError:
                return {"status": "failed", "retry_safe": True}
        if BrowserFallbackLane.refuses_legal(job):
            return {"status": "failed", "retry_safe": True}
        labels = {"chatgpt": "chatgpt-job", "muse": "for-muse"}
        if (lane["name"] not in labels or not lane["on"] or not lane["automatic"]
                or job["privacy"] != "public" or job["approval"] != "micah"
                or job["payload_ref"] is not None):
            return {"status": "failed", "retry_safe": True}
        payload = job["payload"]
        if set(payload) != {"title", "text", "files", "acceptance_test"}:
            return {"status": "failed", "retry_safe": True}
        title, text, files, test = (payload[key] for key in
                                    ("title", "text", "files", "acceptance_test"))
        if (any(not isinstance(value, str) or not value.strip()
                for value in (title, text, test)) or "\n" in title or "\n" in test
                or len(title) > 180 or not isinstance(files, list) or not files
                or re.search(r"(?mi)^\s*(---\s*$|files?\s*:|deadline\s*:|acceptance test\s*:)", text)):
            return {"status": "failed", "retry_safe": True}
        for file in files:
            if (not isinstance(file, str) or not re.fullmatch(r"[\w./-]+", file)
                    or PurePosixPath(file).is_absolute() or ".." in PurePosixPath(file).parts
                    or file.startswith((".github/", "runner/", "tools/", "bot-access"))
                    or file in {"AGENTS.md", "TASK.md", "opencode.json", "phone/phone_runner.py"}
                    or re.search(r"secret|token|auth", file, re.I)):
                return {"status": "failed", "retry_safe": True}
        # The classification and privacy gate are mandatory in Router. Also
        # refuse known forbidden destinations and control markers here.
        if re.search(r"apccs|uclrcde|<!--|chatgpt-result", title + "\n" + text + "\n" + test, re.I):
            return {"status": "failed", "retry_safe": True}
        marker = "<!-- panel-job:" + job["idempotency_key"] + " -->"
        label = labels[lane["name"]]
        body = (text.strip() + "\n\nFiles: " + ", ".join(files)
                + "\nAcceptance test: " + test.strip()
                + ("\nDeadline: " + job["deadline"] if job["deadline"] else "")
                + "\n\n" + marker)
        expected = {"title": title, "body": body, "labels": [label]}
        with self._lock:
            return self._queue(expected, marker, label)

    def _queue(self, expected, marker, label):
        title, body = expected["title"], expected["body"]
        try:
            existing = self.api.pages("/issues", {"state": "all"})
            if not isinstance(existing, list):
                return {"status": "uncertain"}
            matches = [i for i in existing if isinstance(i, dict)
                       and marker in (i.get("body") or "")]
            if len(matches) > 1:
                return {"status": "uncertain"}
            if matches:
                item = matches[0]
            else:
                item = self.api.call("POST", "/issues", data=expected)
            raw_labels = item.get("labels", []) if isinstance(item, dict) else []
            item_labels = {value.get("name") if isinstance(value, dict) else value
                           for value in raw_labels}
            if (label not in item_labels or not isinstance(item, dict)
                    or type(item.get("number")) is not int
                    or item["number"] < 1 or item.get("title") != title
                    or item.get("body") != body or item.get("state") != "open"
                    or item.get("user", {}).get("login", "").casefold()
                        != self.REPOSITORY.split("/")[0].casefold()):
                return {"status": "uncertain"}
            return {"status": "queued", "issue_number": item["number"]}
        except Exception:
            return {"status": "uncertain"}
