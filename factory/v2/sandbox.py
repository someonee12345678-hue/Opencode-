"""The sandbox loop (design step 4).

Main sandbox: the shared `ubuntu` Docker lane on GitHub Actions. The workflow
that runs there is a TEMPLATE in factory/v2/templates/, because the repo's own
token cannot change .github/workflows/ (AGENTS.md rule 6) - the runner installs
it in a reviewed pull request instead of editing workflows directly. Docker
proof comes from the same `ubuntu` platform lane (factory-platform.yml), not
from one workflow file per job.

Backup sandbox: proot-distro on the phone, for light or offline jobs. It is a
phone backup, not Docker proof; only the `ubuntu` Docker lane can be a Docker
PASS.

In the sandbox the AI edits, runs the tests, reads the errors and fixes, all
in that one machine, until the tests pass. A round counts only when the test
run's exit code and output are stored on the job as a proof (no false PASS).
Setup is saved between runs and reused.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .core import FactoryError, Queue

TEMPLATE = Path(__file__).parent / "templates" / "sandbox_job.yml"
MODES = ("ubuntu", "actions", "proot")
PROOT_NOTE = "phone backup, not Docker proof"


def render_workflow(job_id: str = "", setup_key: str = "v1") -> str:
    """One shared Actions workflow, not one workflow file per job."""
    text = TEMPLATE.read_text(encoding="utf-8")
    text = text.replace("factory-v2-sandbox-{job_id}", "factory-v2-sandbox")
    return text.replace("{job_id}", job_id).replace("{setup_key}", setup_key)


def dispatch_docker_lane(config: dict, job_id: str, code: str, checks, deadline) -> dict:
    """Send Docker work through the shared `ubuntu` platform lane."""
    try:
        from factory.platform_checks import dispatch_platform_check
    except ImportError:  # imported from the repo root as factory.v2
        from factory.core.factory.platform_checks import dispatch_platform_check
    result = dispatch_platform_check(
        config, job_id, code, "ubuntu", checks or [], deadline,
    )
    passed = bool(result.get("runtime_ok"))
    check_failed = bool(result.get("check_failed"))
    return {
        "passed": passed,
        "mode": "ubuntu",
        "lane": "ubuntu",
        "sandbox": "docker" if (passed or check_failed) else None,
        "run_id": result.get("run_id"),
        "reason": result.get("reason", ""),
        "check_failed": check_failed,
        "result": result,
    }


def counts_as_docker_pass(proof: dict) -> bool:
    """Only the shared ubuntu Docker lane counts as a Docker PASS, never proot."""
    return (
        isinstance(proof, dict)
        and proof.get("passed") is True
        and proof.get("lane") == "ubuntu"
        and proof.get("sandbox") == "docker"
        and proof.get("mode") != "proot"
    )


class SetupCache:
    """Setup state saved between runs: what was installed, and when."""

    def __init__(self, root: Path):
        self.path = Path(root) / "setup_state.json"

    def load(self) -> dict:
        if self.path.exists():
            return json.loads(self.path.read_text(encoding="utf-8"))
        return {}

    def record(self, steps: list[str]) -> dict:
        state = {"steps": list(steps), "saved_at": time.time()}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(state, sort_keys=True, indent=2), encoding="utf-8")
        tmp.replace(self.path)
        return state

    def fresh(self, max_age: float = 86400.0, now: float | None = None) -> bool:
        state = self.load()
        if not state:
            return False
        return (now or time.time()) - state["saved_at"] <= max_age


def run_loop(queue: Queue, job_id: str, edit, run_tests,
             mode: str = "actions", max_rounds: int = 5) -> dict:
    """Edit -> test -> read errors -> fix, until the tests pass.

    `edit(round, last_output)` makes one round of changes; `run_tests()`
    returns (exit_code, output). Each round's run is stored as a proof, so a
    PASS is only ever a run that really happened. The proot mode is the phone
    backup for light or offline jobs; the loop itself is identical, but proot
    is marked "phone backup, not Docker proof" and never counts as a Docker PASS.
    """
    if mode not in MODES:
        raise FactoryError("unknown sandbox mode: " + mode)
    output = ""
    for round_no in range(1, max_rounds + 1):
        edit(round_no, output)
        exit_code, output = run_tests()
        if queue.add_proof(job_id, "sandbox:%s:round-%d" % (mode, round_no),
                           True, exit_code, output):
            result = {"passed": True, "rounds": round_no, "mode": mode, "lane": mode}
            if mode == "proot":
                result["note"] = PROOT_NOTE
                result["docker_proof"] = False
            return result
    result = {"passed": False, "rounds": max_rounds, "mode": mode, "lane": mode,
              "last_output": output[-2000:]}
    if mode == "proot":
        result["note"] = PROOT_NOTE
        result["docker_proof"] = False
    return result
