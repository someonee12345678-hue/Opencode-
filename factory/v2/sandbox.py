"""The sandbox loop (design step 4).

Main sandbox: a fresh GitHub Actions machine per job. The workflow that runs
there is a TEMPLATE in factory/v2/templates/, because the repo's own token
cannot change .github/workflows/ (AGENTS.md rule 6) — the runner installs it
in a reviewed pull request instead of editing workflows directly.

Backup sandbox: proot-distro on the phone, for light or offline jobs.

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
MODES = ("actions", "proot")


def render_workflow(job_id: str, setup_key: str = "v1") -> str:
    """The Actions workflow for one job, from the template asset."""
    text = TEMPLATE.read_text(encoding="utf-8")
    return text.replace("{job_id}", job_id).replace("{setup_key}", setup_key)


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
    backup for light or offline jobs; the loop itself is identical.
    """
    if mode not in MODES:
        raise FactoryError("unknown sandbox mode: " + mode)
    output = ""
    for round_no in range(1, max_rounds + 1):
        edit(round_no, output)
        exit_code, output = run_tests()
        if queue.add_proof(job_id, "sandbox:%s:round-%d" % (mode, round_no),
                           True, exit_code, output):
            return {"passed": True, "rounds": round_no, "mode": mode}
    return {"passed": False, "rounds": max_rounds, "mode": mode,
            "last_output": output[-2000:]}
