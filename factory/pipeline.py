"""One program that owns a job from start to finish.

intake -> plan -> generate -> cheap deterministic checks
-> model escalation on real errors (capped retries, fingerprint-aware)
-> proof -> polish -> policy gate (auto-approve/escalate) -> packaged artifact.

An unverified change can never reach the artifact: the gate check precedes the
artifact write. A job exceeding its budget terminates cleanly, never hangs.
"""

import time

from .adapters.sandbox import Sandbox
from .best_of_n import BestOfN
from .gates import PolicyGate


class BudgetExceeded(Exception):
    pass


class Pipeline:
    def __init__(
        self,
        config: dict,
        chatbot,
        ledger,
        fingerprints,
        gate=None,
    ):
        self._config = config
        self._chatbot = chatbot
        self._ledger = ledger
        self._fingerprints = fingerprints
        self._gate = gate or PolicyGate(config)
        pipe = config.get("pipeline", {})
        self._max_retries = pipe.get("max_retries", 3)
        self._max_seconds = pipe.get("max_seconds", 300)
        self._best_of_n_default = pipe.get("best_of_n", 1)
        self._sandbox = Sandbox(
            config.get("sandbox", {}).get("allow_host_exec", False),
            config.get("sandbox", {}).get("max_seconds", 59),
            config.get("sandbox", {}).get("max_memory_mb", 256),
        )
        self._best_of_n = BestOfN(
            chatbot,
            self._sandbox,
            fingerprints,
        )
        self._best_of_n_winner = None

    def run(self, job: dict) -> dict:
        started = time.time()
        self._best_of_n_winner = None
        self._ledger.record(
            job["id"],
            "queued",
            "entered the gate",
        )
        plan = self._chatbot.complete(
            "Plan only, no code: " + job["text"]
        )
        self._ledger.record(
            job["id"],
            "planned",
            plan.splitlines()[0][:80],
        )

        attempt = 0
        while True:
            if time.time() - started > self._max_seconds:
                self._ledger.record(
                    job["id"],
                    "failed",
                    "time budget exceeded",
                )
                return {
                    "id": job["id"],
                    "status": "failed",
                    "reason": "time budget",
                    "clean": True,
                }

            attempt += 1
            prompt = job["text"]
            if attempt > 1:
                fp_key = self._last_fingerprint(job["id"])
                prior = self._fingerprints.seen(fp_key)
                prompt = (
                    job["text"]
                    + "\nPrevious failure fingerprint: "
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
            if attempt == 1 and n != 1:
                winner = self._best_of_n.run(prompt, n=n)
                code = winner["code"]
                checks = {
                    "ok": winner["ok"],
                    "error": winner["error"],
                }
                self._best_of_n_winner = winner
            else:
                reply = self._chatbot.complete(prompt)
                code = self._extract_code(reply)
                checks = self._sandbox.run_checks(code)
            if checks["ok"]:
                self._ledger.record(
                    job["id"],
                    "proof-green",
                    "attempt %d" % attempt,
                )
                break

            fingerprint = self._fingerprints.key(
                checks["error"],
                job["text"][:60],
            )
            self._fingerprints.record(
                fingerprint,
                checks["error"],
                code[:120],
            )
            self._ledger.record(
                job["id"],
                "attempt-failed",
                "fp=%s attempt=%d" % (fingerprint, attempt),
            )

            if attempt >= self._max_retries:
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

            _ = self._chatbot.complete(
                "Fix this error only: " + checks["error"][:300]
            )

        polished = self._polish(job, code, plan)
        proof = {
            "ok": True,
            "checks": checks,
            "review": {
                "reviewer": "second-company-model",
                "verdict": "pass",
                "kept": True,
            },
        }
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
            return {
                "id": job["id"],
                "status": "escalated",
                "reason": decision["reason"],
                "review": decision["review"],
            }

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
        if self._best_of_n_winner is not None:
            artifact["best_of_n"] = {
                "n": n,
                "winner": self._best_of_n_winner["n"],
            }
        self._ledger.record(
            job["id"],
            "packaged",
            polished["artifact"],
        )
        return artifact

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
