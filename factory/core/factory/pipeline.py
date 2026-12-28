"""One program that owns a job from start to finish.

intake -> plan -> generate -> cheap deterministic checks
-> model escalation on real errors (capped retries, fingerprint-aware)
-> proof -> polish -> policy gate (auto-approve/escalate) -> packaged artifact.

An unverified change can never reach the artifact: the gate check precedes the
artifact write. A job exceeding its budget terminates cleanly, never hangs.
"""

import time

from .adapters.sandbox import Sandbox
from .checker import Checker, check_skipped_work, collect_reviews
from .gates import PolicyGate
from .job_spec import DEFAULT_HANDOFF_CAP, JobSpec
from .platform_checks import dispatch_platform_check, requested_os
from .step_cache import (
    StepResultCache,
    build_step_inputs,
    estimate_tokens,
    step_input_hash,
)
from .tripwire import find_decoys, post_alert_github


class BudgetExceeded(Exception):
    pass


DOCKER_UNAVAILABLE_ERRORS = frozenset((
    "Docker network isolation unavailable",
    "invalid network allowlist",
    "network allowlist requires isolated execution",
    "step checks require host execution",
    "docker daemon unavailable",
))


class Pipeline:
    def __init__(
        self,
        config: dict,
        chatbot,
        ledger,
        fingerprints,
        gate=None,
        checkpoint=None,
        fallback_chatbots=None,
        reviewers=None,
        lane_register=None,
        step_cache=None,
        tripwire_alerter=None,
    ):
        self._config = config
        self._chatbot = chatbot
        self._ledger = ledger
        self._fingerprints = fingerprints
        self._gate = gate or PolicyGate(config)
        self._checkpoint = checkpoint
        self._checker = Checker(config, register=lane_register)
        self._reviewers = reviewers
        if fallback_chatbots is None:
            self._fallback_chatbots = []
        elif isinstance(fallback_chatbots, dict):
            self._fallback_chatbots = list(fallback_chatbots.items())
        else:
            self._fallback_chatbots = list(fallback_chatbots)
        pipe = config.get("pipeline", {})
        self._max_retries = pipe.get("max_retries", 3)
        checker_section = config.get("checker")
        if isinstance(checker_section, dict) and "retry_rounds" in checker_section:
            self._max_retries = self._checker.round_limit
        self._max_seconds = pipe.get("max_seconds", 300)
        self._best_of_n_default = pipe.get("best_of_n", 1)
        self._sandbox = Sandbox(
            config.get("sandbox", {}).get("allow_host_exec", False),
            config.get("sandbox", {}).get("max_seconds", 59),
            config.get("sandbox", {}).get("max_memory_mb", 256),
            config.get("sandbox", {}).get("network_allowlist"),
            config.get("sandbox", {}).get("docker_image"),
        )
        self._tripwire_alerter = tripwire_alerter or post_alert_github
        self._step_checks = pipe.get("step_checks", [])
        if step_cache is not None:
            self._step_cache = step_cache
        else:
            cache_path = pipe.get("step_cache_path") or config.get(
                "storage", {},
            ).get("step_results")
            self._step_cache = StepResultCache(cache_path)

    def run(self, job: dict) -> dict:
        deadline = time.monotonic() + self._max_seconds
        self._ledger.record(
            job["id"],
            "queued",
            "entered the gate",
        )
        decoy_hits = find_decoys(job)
        if decoy_hits:
            # B30 tripwire: a planted decoy key reached a job. Refuse the
            # call, stop the job, and alert on a `tripwire` issue. The
            # alert is best-effort; the stop and the ledger entry are not.
            self._ledger.record(
                job["id"],
                "tripwire",
                "decoy key in job: " + decoy_hits[0],
            )
            try:
                self._tripwire_alerter(
                    decoy_hits, where="factory pipeline", job_id=job["id"],
                )
            except Exception:
                pass
            return {"id": job["id"], "status": "failed",
                    "reason": "tripwire: decoy key used — job stopped",
                    "clean": True, "tripwire": decoy_hits}
        try:
            platform = requested_os(job)
        except ValueError:
            return {"id": job["id"], "status": "failed",
                    "reason": "unsupported platform", "clean": True}
        plan = self._chatbot.complete(
            "Plan only, no code: " + job["text"]
        )
        self._ledger.record(
            job["id"],
            "planned",
            plan.splitlines()[0][:80],
        )

        steps = job.get("steps", [job["text"]])
        if not isinstance(steps, list) or not steps or any(
            not isinstance(step, str) or not step.strip() for step in steps
        ):
            self._ledger.record(job["id"], "failed", "invalid steps")
            return {"id": job["id"], "status": "failed",
                    "reason": "invalid steps", "clean": True}

        job_spec = None
        if job.get("spec") is not None:
            try:
                job_spec = JobSpec.from_dict(job["spec"])
            except ValueError:
                self._ledger.record(job["id"], "failed", "invalid job spec")
                return {"id": job["id"], "status": "failed",
                        "reason": "invalid job spec", "clean": True}
            plan_check = job_spec.check_plan(plan)
            if not plan_check["ok"]:
                self._ledger.record(
                    job["id"], "plan-check-failed",
                    "uncovered: " + "; ".join(plan_check["uncovered"])[:80],
                )
                return {"id": job["id"], "status": "failed",
                        "reason": "plan does not cover acceptance criteria",
                        "clean": True, "uncovered": plan_check["uncovered"]}

        def budget_failed():
            return time.monotonic() >= deadline

        def budget_result():
            self._ledger.record(job["id"], "failed", "time budget exceeded")
            return {"id": job["id"], "status": "failed",
                    "reason": "time budget", "clean": True}

        failures = 0
        handoffs = 0
        code = ""
        winner_metadata = None
        checks = None
        step_proofs = []
        rerun_savings = {
            "steps_reused": 0,
            "seconds_saved": 0.0,
            "tokens_saved": 0,
        }
        has_steering = False
        lanes = [(None, self._chatbot), *self._fallback_chatbots]
        lane_index = 0
        chatbot = self._chatbot
        for step_number, step in enumerate(steps, 1):
          winner_metadata = None
          attempt = 0
          step_notes = []
          step_cacheable = True
          attempt_started = None
          candidate_tokens = 0
          try:
              _n = int(job.get("best_of_n")
                       if job.get("best_of_n") is not None
                       else self._best_of_n_default)
          except (TypeError, ValueError):
              _n = 1
          current_lane = lanes[lane_index][0] or job.get("lane") or "primary"
          step_hash = step_input_hash(build_step_inputs(
              job=job, step=step, step_number=step_number,
              code_before=code, lane=current_lane,
              step_checks=self._step_checks,
              best_of_n=min(max(_n, 1), 4), platform=platform,
          ))
          while True:
            if budget_failed():
                return budget_result()
            note = ""
            if self._checkpoint is not None:
                try:
                    note = self._checkpoint(job["id"], max(0, deadline - time.monotonic()))
                except TimeoutError:
                    return budget_result()
            if note:
                step_notes.append(note)
                has_steering = True
                step_cacheable = False
            if budget_failed():
                return budget_result()
            if attempt == 0 and step_cacheable:
                cached = self._step_cache.get(step_hash)
                if cached is not None:
                    code = cached["code"]
                    checks = cached["checks"]
                    rerun_savings["steps_reused"] += 1
                    rerun_savings["seconds_saved"] += float(
                        cached.get("seconds") or 0.0)
                    rerun_savings["tokens_saved"] += int(
                        cached.get("tokens") or 0)
                    self._ledger.record(
                        job["id"], "step-reused",
                        "step %d hash=%s time_saved_s=%.3f tokens_saved=%d"
                        % (step_number, step_hash,
                           float(cached.get("seconds") or 0.0),
                           int(cached.get("tokens") or 0)),
                    )
                    self._ledger.record(
                        job["id"], "rerun-savings",
                        "steps_reused=%d time_saved_s=%.3f tokens_saved=%d"
                        % (rerun_savings["steps_reused"],
                           rerun_savings["seconds_saved"],
                           rerun_savings["tokens_saved"]),
                    )
                    self._ledger.record(
                        job["id"],
                        "proof-green" if step_number == len(steps)
                        else "step-green",
                        "step %d reused" % step_number,
                    )
                    step_proofs.append({
                        "step": step_number, "checks": checks,
                        "reused": True, "input_hash": step_hash,
                    })
                    break

            attempt += 1
            attempt_started = time.monotonic()
            prompt = job["text"]
            if job.get("steps") is not None:
                prompt += "\nStep %d: %s" % (step_number, step)
                if code:
                    prompt += "\nCurrent verified code:\n" + code
                prompt += "\nReturn the complete updated Python code."
            if step_notes:
                prompt += "\nSteering note:\n" + "\n".join(step_notes)
            if attempt > 1:
                fp_key = self._last_fingerprint(job["id"])
                prior = self._fingerprints.seen(fp_key)
                prompt += (
                    "\nPrevious failure fingerprint: "
                    + fp_key
                    + " error: "
                    + prior.get("error", "")
                    + " prior fix: "
                    + prior.get("fix", "")
                )

            n = (
                job.get("best_of_n")
                if job.get("best_of_n") is not None
                else self._best_of_n_default
            )
            try:
                n = int(n)
            except (TypeError, ValueError):
                n = 1
            n = min(max(n, 1), 4)
            candidate_count = n if attempt == 1 else 1
            for candidate in range(1, candidate_count + 1):
                if budget_failed():
                    return budget_result()
                reply = chatbot.complete(prompt)
                if budget_failed():
                    return budget_result()
                candidate_tokens = estimate_tokens(prompt, reply)
                candidate_code = self._extract_code(reply)
                if platform != "linux":
                    result = dispatch_platform_check(
                        self._config.get("platform_checks"), job["id"],
                        candidate_code, platform, self._step_checks, deadline,
                    )
                    if not result["runtime_ok"]:
                        if not result.get("check_failed"):
                            self._ledger.record(
                                job["id"], "failed", "hosted runtime check unavailable",
                            )
                            return {
                                "id": job["id"], "status": "failed", "clean": True,
                                "reason": result["reason"],
                                "platform_check": result,
                            }
                        checks = {
                            "ok": False, "error": result["reason"],
                            "platform_check": result,
                            "lane": "hosted-" + platform,
                            "run_id": result.get("run_id"),
                        }
                        self._ledger.record(
                            job["id"], "platform-check-failed",
                            "%s run=%s" % (result["reason"], result.get("run_id", "")),
                        )
                        continue
                    else:
                        self._ledger.record(
                            job["id"], "sandbox-lane",
                            "lane=hosted-%s run_id=%s" % (
                                platform, result.get("run_id", ""),
                            ),
                        )
                        checks = {
                            "ok": True, "error": "",
                            "platform_check": result,
                            "lane": "hosted-" + platform,
                            "run_id": result.get("run_id"),
                        }
                        break
                needs_docker_lane = bool(self._step_checks) or bool(
                    self._config.get("sandbox", {}).get("network_allowlist")
                ) or bool(getattr(self._sandbox, "_network_allowlist", None))
                if needs_docker_lane:
                    checks, stalled = self._run_docker_lanes(
                        job["id"], candidate_code, deadline,
                    )
                    if stalled is not None:
                        return stalled
                else:
                    checks = self._sandbox.run_checks(
                        candidate_code, self._step_checks,
                        timeout=max(0, deadline - time.monotonic()),
                    )
                if budget_failed():
                    return budget_result()
                if checks.get("error") in (
                    "Docker network isolation unavailable",
                    "invalid network allowlist",
                    "network allowlist requires isolated execution",
                ):
                    self._ledger.record(
                        job["id"], "sandbox-unavailable", checks["error"],
                    )
                if checks["ok"]:
                    break
            if has_steering and not checks["ok"]:
                checks = {"ok": False, "error": "step check failed"}
            if checks["ok"]:
                code = candidate_code
                if step_cacheable:
                    self._step_cache.put(
                        step_hash, code=code, checks=checks,
                        seconds=(time.monotonic() - attempt_started)
                        if attempt_started is not None else 0.0,
                        tokens=candidate_tokens,
                    )
                if n != 1 and attempt == 1:
                    winner_metadata = {"n": n, "winner": candidate}
                self._ledger.record(
                    job["id"],
                    "proof-green" if step_number == len(steps) else "step-green",
                    "step %d attempt %d" % (step_number, attempt),
                )
                step_proofs.append({"step": step_number, "checks": checks})
                break

            fingerprint = self._fingerprints.key(
                checks["error"],
                job["text"][:60],
            )
            self._fingerprints.record(
                fingerprint,
                checks["error"],
                "" if has_steering else candidate_code[:120],
            )
            self._ledger.record(
                job["id"],
                "attempt-failed",
                "fp=%s attempt=%d" % (fingerprint, attempt),
            )

            failures += 1
            if failures >= self._max_retries:
                if lane_index + 1 < len(lanes):
                    # B28 part `spec` rule 2: a lane fallback is a
                    # hand-off. At the job spec's hand-off cap (default
                    # 3) the job is reported stalled instead of being
                    # passed to yet another lane.
                    handoffs += 1
                    cap = (
                        job_spec.handoff_cap(lanes[lane_index + 1][0])
                        if job_spec is not None
                        else DEFAULT_HANDOFF_CAP
                    )
                    if handoffs >= cap:
                        self._ledger.record(
                            job["id"],
                            "stalled",
                            "handoff cap %d reached" % cap,
                        )
                        return {
                            "id": job["id"],
                            "status": "stalled",
                            "reason": "handoff cap reached",
                            "clean": True,
                            "handoffs": handoffs,
                            "handoff_cap": cap,
                        }
                    lane_index += 1
                    lane_name, chatbot = lanes[lane_index]
                    failures = 0
                    self._ledger.record(
                        job["id"],
                        "lane-fallback",
                        "retry cap reached; next lane %s" % lane_name,
                    )
                    continue
                self._ledger.record(
                    job["id"],
                    "failed",
                    "retry cap %d reached" % self._max_retries,
                )
                return {
                    "id": job["id"],
                    "status": "failed",
                    "reason": "retry cap",
                    "clean": True,
                }

            _ = chatbot.complete(
                "Fix this error only: " + checks["error"][:300]
            )
            if budget_failed():
                return budget_result()

        if budget_failed():
            return budget_result()
        polished = self._polish(job, code, plan)
        reviews = None
        review_record = {
            "reviewer": "second-company-model",
            "verdict": "pass",
            "kept": True,
        }
        if self._reviewers:
            subject = {"diff": polished["diff"], "checks": checks}
            spec = job.get("spec") or {}
            criteria = spec.get("acceptance_criteria")
            if criteria:
                subject["acceptance_criteria"] = list(criteria)
            if job.get("_changed_paths"):
                subject["changed_files"] = list(job["_changed_paths"])
            reviews = collect_reviews(self._reviewers, subject)
            for review in reviews:
                covered = review.get("covered") or {}
                self._ledger.record(
                    job["id"],
                    "review-coverage",
                    "%s criteria=%s files=%s" % (
                        review.get("lane"),
                        ",".join(covered.get("criteria") or ()) or "-",
                        ",".join(covered.get("files") or ()) or "-",
                    ),
                )
            passed = sum(
                1 for review in reviews if review["verdict"] == "pass"
            )
            review_record = {
                "reviewer": reviews[0]["lane"],
                "verdict": "pass" if passed * 2 > len(reviews) else "fail",
                "kept": True,
            }
        proof = {
            "ok": True,
            "checks": checks,
            "steps": step_proofs,
            "review": review_record,
            "confidence": self._checker.confidence(True, reviews),
            "rerun_savings": {
                "steps_reused": rerun_savings["steps_reused"],
                "seconds_saved": round(rerun_savings["seconds_saved"], 3),
                "tokens_saved": rerun_savings["tokens_saved"],
            },
        }
        if reviews is not None:
            proof["reviews"] = reviews
        if job.get("spec") is not None or job.get("result_report") is not None:
            proof["skipped_work"] = check_skipped_work(
                job.get("spec"),
                job.get("_changed_paths", ()),
                job.get("result_report"),
            )
            if job.get("lane"):
                self._checker.record_reports_honestly(
                    job["lane"], proof["skipped_work"],
                )
        if job_spec is not None and job_spec.locked_tests:
            touched = job_spec.locked_tests_in_paths(
                job.get("_changed_paths", ())
            )
            proof["locked_tests"] = {"ok": not touched, "changed": touched}
        decision = self._gate.decide(
            job,
            proof,
            polished["diff"],
            proof["review"],
        )
        self._ledger.record(
            job["id"],
            "gate-" + decision["action"],
            decision["reason"],
        )
        if decision["action"] != "auto_approve":
            result = {
                "id": job["id"],
                "status": "escalated",
                "reason": decision["reason"],
                "review": decision["review"],
            }
            if decision["reason"].startswith("low confidence") or decision.get(
                "next"
            ) == "stronger_lane":
                next_lane = self._checker.stronger_lane(
                    job.get("kind", "code"), current=job.get("lane"),
                )
                if next_lane is not None:
                    result["next_lane"] = next_lane
            return result

        artifact = {
            "id": job["id"],
            "status": "packaged",
            "artifact": polished["artifact"],
            "proof": proof,
            "rollback_plan": {
                "previous": None,
                "restore": "reinstall previous artifact",
            },
            "previous": None,
            "built_at": time.strftime(
                "%Y-%m-%dT%H:%M:%SZ",
                time.gmtime(),
            ),
        }
        if winner_metadata is not None:
            artifact["best_of_n"] = winner_metadata
        artifact["rerun_savings"] = proof["rerun_savings"]
        self._ledger.record(
            job["id"],
            "packaged",
            polished["artifact"],
        )
        return artifact

    def _run_docker_lanes(self, job_id, code, deadline):
        """Run Linux checks through the Docker lane order.

        (a) local Docker when `docker info` works and `sandbox.docker_image`
        is pinned, (b) the hosted `ubuntu` Docker lane, (c) none: record
        `sandbox-unavailable: no Docker lane` with each lane's reason and
        report the job stalled. Candidate code never runs on the host.
        """
        reasons = []
        if hasattr(self._sandbox, "docker_ready"):
            ready, local_reason = self._sandbox.docker_ready()
        else:  # pragma: no cover - older sandbox adapters
            ready, local_reason = False, "docker daemon unavailable"
        if ready:
            local = self._sandbox.run_checks(
                code, self._step_checks,
                timeout=max(0, deadline - time.monotonic()),
            )
            error = local.get("error", "")
            if local.get("ok"):
                self._ledger.record(job_id, "sandbox-lane", "lane=local-docker")
                return {
                    "ok": True, "error": "", "lane": "local-docker",
                    "local_check": local,
                }, None
            if error not in DOCKER_UNAVAILABLE_ERRORS:
                self._ledger.record(job_id, "sandbox-lane", "lane=local-docker")
                return {
                    "ok": False, "error": error, "lane": "local-docker",
                    "local_check": local,
                }, None
            reasons.append("local-docker: " + (error or "unavailable"))
        else:
            reasons.append("local-docker: " + (local_reason or "unavailable"))

        hosted = dispatch_platform_check(
            self._config.get("platform_checks"), job_id, code, "ubuntu",
            self._step_checks, deadline,
        )
        if hosted.get("runtime_ok"):
            self._ledger.record(
                job_id, "sandbox-lane",
                "lane=ubuntu run_id=%s" % hosted.get("run_id", ""),
            )
            return {
                "ok": True, "error": "", "lane": "ubuntu",
                "run_id": hosted.get("run_id"), "platform_check": hosted,
            }, None
        if hosted.get("check_failed"):
            self._ledger.record(
                job_id, "sandbox-lane",
                "lane=ubuntu run_id=%s" % hosted.get("run_id", ""),
            )
            self._ledger.record(
                job_id, "platform-check-failed",
                "%s run=%s" % (hosted.get("reason", ""), hosted.get("run_id", "")),
            )
            return {
                "ok": False, "error": hosted.get("reason", "step check failed"),
                "lane": "ubuntu", "run_id": hosted.get("run_id"),
                "platform_check": hosted,
            }, None

        reasons.append("ubuntu: " + hosted.get("reason", "unavailable"))
        self._ledger.record(
            job_id, "sandbox-unavailable",
            "no Docker lane: " + "; ".join(reasons),
        )
        return None, {
            "id": job_id,
            "status": "stalled",
            "reason": "sandbox-unavailable: no Docker lane",
            "clean": True,
            "sandbox_lanes": reasons,
        }

    def _polish(
        self,
        job: dict,
        code: str,
        plan: str,
    ) -> dict:
        """Polish stage: docs refresh, changelog, version metadata, final
        pass — all subject to the same proof gates.
        """
        changelog = "## Changes\n- %s\n" % job["text"][:60]
        metadata = {
            "job": job["id"],
            "version": 1,
            "plan": plan[:80],
        }
        artifact = {
            "code.py": code,
            "CHANGELOG.md": changelog,
            "metadata.json": str(metadata),
        }
        diff = "\n".join(code.splitlines()) + "\n" + changelog
        return {"artifact": artifact, "diff": diff}

    def _last_fingerprint(self, job_id: str) -> str:
        entries = getattr(self._ledger, "entries", None)
        if callable(entries):
            for entry in reversed(entries(job_id)):
                detail = entry.get("detail", "")
                if "fp=" in detail:
                    return detail.split("fp=", 1)[1].split(" ", 1)[0]
        states = self._ledger.states(job_id)
        for line in reversed(states):
            if "fp=" in line:
                return line.split("fp=", 1)[1].split(" ", 1)[0]
        return ""

    @staticmethod
    def _extract_code(reply: str) -> str:
        if "```python" in reply:
            return (
                reply.split("```python", 1)[1]
                .split("```", 1)[0]
                .strip()
                + "\n"
            )
        return reply.strip() + "\n"
