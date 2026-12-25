"""The script the sandbox workflow runs (design step 4).

On the Actions machine (or in proot-distro on the phone with --mode proot) it
loops: run the job's test command; if it fails, ask the AI adapter for one
edit command and apply it; repeat until the tests pass or the rounds run out.
Every round's exit code and output go onto the job record as proofs, so the
publish gate only ever sees runs that really happened.

Run as: python -m factory.v2.sandbox_runner --job <id> --mode actions|proot
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from .core import Queue
from .glm_adapter import make_adapter
from .sandbox import SetupCache, run_loop


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sandbox_runner")
    parser.add_argument("--job", required=True)
    parser.add_argument("--mode", default="actions", choices=("actions", "proot"))
    parser.add_argument("--queue-root", default=".factory-queue")
    parser.add_argument("--test-cmd", default="python -m unittest discover -s tests")
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args(argv)

    # One job record: the panel SQLite store is the record of job state;
    # the queue writes through to it. If the store cannot open here (for
    # example a queue root inside the repository, which the store refuses),
    # say so plainly and run queue-only rather than pretending it is wired.
    store = None
    try:
        from panel.jobs import JobStore
        store = JobStore(Path(args.queue_root) / "panel-jobs.sqlite3")
    except Exception as error:  # noqa: BLE001 - reported, not hidden
        print("canonical job store not wired: %s" % error, file=sys.stderr)
    queue = Queue(Path(args.queue_root), store=store)
    job = queue.get(args.job)
    cache = SetupCache(Path(args.queue_root))
    if not cache.fresh():
        cache.record(["checkout", "python-3.11", "pip-cache"])

    adapter = make_adapter()
    state = {"command": ""}

    def edit(round_no: int, last_output: str) -> None:
        if round_no == 1:
            return
        state["command"] = adapter.propose_edit(job.goal, last_output)
        if state["command"]:
            subprocess.run(state["command"], shell=True, check=False)

    def run_tests():
        proc = subprocess.run(args.test_cmd, shell=True, capture_output=True,
                              text=True)
        return proc.returncode, (proc.stdout + proc.stderr)

    result = run_loop(queue, job.id, edit, run_tests,
                      mode=args.mode, max_rounds=args.rounds)
    print("sandbox %s: %s" % (args.mode, result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
