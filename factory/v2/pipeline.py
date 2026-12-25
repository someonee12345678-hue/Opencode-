"""Pipeline extras (design step 5): test-first jobs, code map, second-model
review, flaky flag, and test-before-publish on top of the core publish gate.
"""
from __future__ import annotations

import ast
from pathlib import Path

from .core import FactoryError, Gate, Job, Queue, Review

SUITE_PROOF = "full-suite-vs-main"


def define_job(queue: Queue, goal: str, failing_test: str,
               source: str = "chat", legal: bool = False) -> Job:
    """A job is defined by a failing test first: no test named, no job."""
    if not (failing_test or "").strip():
        raise FactoryError("a job needs its failing test named first")
    job = Job(goal, source=source)
    job.failing_test = failing_test.strip()
    job.legal = bool(legal)
    queue.add(job)
    job.steps.append({"state": "test_first",
                      "note": "defined by failing test: " + job.failing_test})
    queue._save(job, "test_first", test=job.failing_test)
    return job


def build_code_map(root: Path, terms: list[str], limit: int = 8) -> list[dict]:
    """Only the files that matter: score each Python file by how many of the
    job's terms appear in its code and symbol names, and list its functions
    and classes so the AI gets a map, not the whole repo."""
    root = Path(root)
    wanted = [t.lower() for t in terms if t.strip()]
    scored = []
    for path in sorted(root.rglob("*.py")):
        try:
            text = path.read_text(encoding="utf-8")
            tree = ast.parse(text)
        except (OSError, SyntaxError):
            continue
        symbols = [node.name for node in ast.walk(tree)
                   if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                        ast.ClassDef))]
        haystack = (text + " " + " ".join(symbols)).lower()
        score = sum(haystack.count(term) for term in wanted)
        if score:
            scored.append({"file": str(path.relative_to(root)), "score": score,
                           "symbols": symbols})
    scored.sort(key=lambda item: (-item["score"], item["file"]))
    return scored[:limit]


def review_change(queue: Queue, job_id: str, diff: str, reviewer_client,
                  reviewer: str = "second-model") -> bool:
    """A second model reviews every change before a pull request opens.
    The client is injectable: callable(diff) -> (verdict, note)."""
    verdict, note = reviewer_client(diff)
    return Review(queue, reviewer).record(job_id, verdict, note)


class FlakyTracker:
    """A test that fails once and passes on rerun is flagged flaky: it neither
    blocks good work nor lets bad work through (design section 5)."""

    def __init__(self):
        self.history: dict[str, list[bool]] = {}

    def record(self, name: str, passed: bool) -> str:
        runs = self.history.setdefault(name, [])
        runs.append(bool(passed))
        if passed and any(not run for run in runs[:-1]):
            return "flaky"
        return "passed" if passed else "failed"

    def is_flaky(self, name: str) -> bool:
        runs = self.history.get(name, [])
        return any(runs) and not all(runs) and runs[-1]


def test_before_publish(queue: Queue, job_id: str, run_suite, open_pr) -> bool:
    """Test before publish: the full suite runs against the newest main on the
    job's private working branch, and a draft pull request opens only if
    everything passes and a reviewer approved. The suite run is stored as a
    proof with its exit code and output — no proof, no publish."""
    exit_code, output = run_suite()
    if not queue.add_proof(job_id, SUITE_PROOF, True, exit_code, output):
        queue.block(job_id, "full suite failed against newest main",
                    "fix the failures in the sandbox and rerun")
        return False
    reason = Gate(queue).blocked_reason(job_id)
    if reason:
        queue.block(job_id, reason, "open the sandbox or call a reviewer")
        return False
    queue.move(job_id, "draft_pr")
    open_pr(job_id)  # the caller's draft-PR opener; only reached when green
    return True
