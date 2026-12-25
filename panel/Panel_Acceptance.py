"""Panel acceptance checks — the named checks from the 25 Dec 2026 review.

Hermes's original Panel_Acceptance.py was never committed to this
repository (or to apccs), so this suite rebuilds the named checks 1:1
from the review's list and runs them against the code in this repo:

  F1  a reviewer's approval is never counted as a test result
  F2  the newest test run decides: a later failure blocks publishing
  F6  a model adapter with no way to send must not report itself ready
  H2  a job cannot reach "done" with no test run recorded
  H3  a failed final step makes the job "failed", never "done"
  H4  success is counted from recorded test results, not result text
      (a result saying "pull request not merged" is not verified success)
  H5  a switched-off (paused) route cannot be assigned to a new job
  H7  a damaged lane-state file with a good backup copy must not revive
      lanes that were off/dead; with no good copy, no lane comes back on
  H8  a long GitHub request keeps its ending: the full text is saved
      before any shortened copy is made
  H10 a job that declares itself legal is never stored as public until
      sharing is explicitly cleared

  W1-W3 live in glm_web.py (the old website), which is not in this
  repository — it exists only on Micah's phone. They are reported as
  OUT-OF-BATCH below, not as passes and not as failures of this code.

Run:  python3 panel/Panel_Acceptance.py
Exit code is the number of failed checks. No credentials are used.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

RESULTS = []


def report(check_id, ok, detail):
    RESULTS.append((check_id, ok, detail))
    print("%-4s %-6s %s" % (check_id, "PASS" if ok else "FAIL", detail))


def out_of_batch(check_id, detail):
    print("%-4s %-6s %s" % (check_id, "SKIP", detail))


def _store(tmp):
    from panel.jobs import JobStore
    return JobStore(Path(tmp) / "jobs.sqlite3")


def check_f1_f2():
    from factory.v2.core import Gate, Job, Queue, Review
    with tempfile.TemporaryDirectory() as tmp:
        queue = Queue(Path(tmp) / "q")
        # F1: review approval alone, no test ever ran -> gate stays shut.
        job = Job("goal one", job_id="f1")
        queue.add(job)
        queue.approve("f1", "owner")
        queue.claim("f1", "bot")
        Review(queue, "critic").record("f1", "approve", "looks fine")
        reason = Gate(queue).blocked_reason("f1")
        report("F1", reason == "no test has run",
               "review-only job blocked at the gate (%r)" % reason)
        # F2: test passed, then a newer test run failed -> gate stays shut.
        job2 = Job("goal two", job_id="f2")
        queue.add(job2)
        queue.approve("f2", "owner")
        queue.claim("f2", "bot2")
        queue.add_proof("f2", "tests", True, 0, "ok")
        queue.add_proof("f2", "tests", True, 1, "boom")
        Review(queue, "critic").record("f2", "approve", "fine")
        reason2 = Gate(queue).blocked_reason("f2")
        report("F2", reason2 == "the latest test run failed",
               "stale pass does not publish (%r)" % reason2)


def check_h2():
    with tempfile.TemporaryDirectory() as tmp:
        store = _store(tmp)
        store.create({"id": "h2", "text": "public example", "privacy": "public",
                      "steps": [{"name": "code", "lane": "codex"}]})
        claim = store.claim("codex")
        store.result("h2", claim["lease_token"], {"status": "done"})
        status = store.get("h2")["status"]
        step_ok = status != "done"
        # Factory path: bare {"status": "done"} with no proof completes nothing.
        view_job = {"id": "h2f", "text": "public example", "privacy": "public",
                    "origin": "github"}
        store.enqueue(view_job)
        claim2 = store.factory_claim()
        done = store.factory_complete("h2f", claim2["lease_token"], {"status": "done"})
        factory_ok = (not done) and store.get("h2f")["status"] != "done"
        report("H2", step_ok and factory_ok,
               "step path status=%r, factory completion refused=%s" % (status, not done))
        store.close()


def check_h3():
    with tempfile.TemporaryDirectory() as tmp:
        store = _store(tmp)
        store.create({"id": "h3", "text": "public example", "privacy": "public",
                      "steps": [{"name": "code", "lane": "codex"}]})
        claim = store.claim("codex")
        store.result("h3", claim["lease_token"], {"status": "failed"},
                     test_result=True)
        status = store.get("h3")["status"]
        report("H3", status == "failed",
               "failed final step leaves the job %r, not done" % status)
        store.close()


def check_h4():
    with tempfile.TemporaryDirectory() as tmp:
        store = _store(tmp)
        store.enqueue({"id": "h4", "text": "public example", "privacy": "public",
                       "origin": "github"})
        claim = store.factory_claim()
        done = store.factory_complete(
            "h4", claim["lease_token"],
            {"status": "done", "message": "pull request not merged"})
        ok = (not done) and store.get("h4")["status"] != "done"
        report("H4", ok,
               "'pull request not merged' with no passing test proof is not success")
        store.close()


def check_h5():
    with tempfile.TemporaryDirectory() as tmp:
        store = _store(tmp)
        try:
            store.create({"id": "h5", "text": "public example", "privacy": "public",
                          "steps": [{"name": "code", "lane": "deepseek-web"}]})
            refused = False
        except ValueError:
            refused = True
        report("H5", refused,
               "new job naming the switched-off lane deepseek-web is refused at creation")
        store.close()


def check_h10():
    with tempfile.TemporaryDirectory() as tmp:
        store = _store(tmp)
        store.create({"id": "h10", "text": "made-up legal example",
                      "legal": True, "privacy": "public",
                      "steps": [{"name": "code", "lane": "codex"}]})
        record = store.get("h10")
        stored_privacy = record["job"]["privacy"]
        try:
            store.public_context("h10")
            shared = True
        except PermissionError:
            shared = False
        store.create({"id": "h10b", "text": "made-up legal example",
                      "legal": True, "privacy": "public",
                      "steps": [{"name": "code", "lane": "codex"}]},
                     share_cleared=True)
        cleared = store.get("h10b")["job"]["privacy"] == "public"
        report("H10", stored_privacy != "public" and not shared and cleared,
               "legal job stored as %r (not public), public context refused; "
               "explicit share_cleared keeps public" % stored_privacy)
        store.close()


def check_f6():
    from factory.v2.glm_adapter import GLMAdapter, MockAdapter, glm_status, make_adapter
    env = {"GLM_API_KEY": "made-up-key"}
    adapter = GLMAdapter(env=env)
    picked = make_adapter(env=env)
    ok = (not adapter.wired()
          and isinstance(picked, MockAdapter)
          and "not wired" in glm_status(env=env)
          and GLMAdapter(post=lambda k, g, e: "edit", env=env).wired())
    report("F6", ok,
           "key-without-a-sender reports not wired and falls back to the mock; "
           "key+sender is wired")


def check_h7_h8():
    """Run in a subprocess: factory/core has its own `factory` package root."""
    snippet = r'''
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from factory.watchdog import Watchdog
from factory.github_lane import GitHubLane

class Registry:
    def __init__(self):
        self.lanes = {"phone": {"heartbeat": 10, "timeout": 5, "dead": True},
                      "local": {"heartbeat": 12, "timeout": 5, "dead": False}}
    def snapshot(self): return {"lanes": self.lanes}
    def restore(self, state): self.lanes = state["lanes"]

class Queue:
    def requeue(self, job_id, token): return True

out = {}
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "lanes.json"
    registry = Registry()
    Watchdog(registry, path, Queue()).persist()
    path.write_text("{ damaged", encoding="utf-8")
    restored = Registry()
    restored.lanes = {"phone": {"heartbeat": 0, "timeout": 5, "dead": False},
                      "local": {"heartbeat": 0, "timeout": 5, "dead": False}}
    ok = Watchdog(restored, path, Queue()).restore()
    out["h7_recovered"] = bool(ok and restored.lanes["phone"]["dead"] is True)
    # No good copy anywhere: nothing comes back alive.
    path2 = Path(tmp) / "gone.json"
    path2.write_text("{ damaged", encoding="utf-8")
    fresh = Registry()
    fresh.lanes = {}
    out["h7_fail_closed"] = (Watchdog(fresh, path2, Queue()).restore() is False
                             and fresh.lanes == {})

class Result:
    def __init__(self, payload=None, returncode=0):
        self.returncode = returncode
        self.stdout = payload if isinstance(payload, str) else json.dumps(payload)
        self.stderr = ""

class Ledger:
    def __init__(self): self.events = []
    def record(self, job, state, detail=""): self.events.append((str(job), state, detail))
    def entries(self, job): return [e for e in self.events if e[0] == str(job)]

body = "start-" + ("x" * 7000) + "-THE ENDING"
def run(args, **kwargs):
    return Result([{"number": 5, "title": "long", "body": body,
                    "assignees": [{"login": "copilot-swe-agent"}]}])
ledger = Ledger()
lane = GitHubLane("o/r", ledger, runner=run)
jobs = lane.fetch_jobs()
out["h8"] = bool(jobs and len(jobs[0]["text"]) == 6000
                 and lane.full_text("issue-5") == body
                 and any(state == "request-saved" for _, state, _ in ledger.events))
print(json.dumps(out))
'''
    proc = subprocess.run(
        [sys.executable, "-c", snippet, str(REPO / "factory" / "core")],
        capture_output=True, text=True)
    if proc.returncode != 0:
        report("H7", False, "subprocess failed: " + proc.stderr.strip()[-300:])
        report("H8", False, "subprocess failed")
        return
    out = json.loads(proc.stdout.strip().splitlines()[-1])
    report("H7", out["h7_recovered"] and out["h7_fail_closed"],
           "damaged state file restores the last-good copy (dead lane stays dead); "
           "no good copy -> restore fails closed, no lane revived")
    report("H8", out["h8"],
           "7000-char request: job copy shortened to 6000, full text saved and journalled")


def _guarded(check_id, fn):
    try:
        fn()
    except Exception as error:  # a crashed check is a failed check, said plainly
        report(check_id, False, "check errored: %s: %s"
               % (type(error).__name__, str(error)[:200]))


def main():
    _guarded("F1/F2", check_f1_f2)
    _guarded("H2", check_h2)
    _guarded("H3", check_h3)
    _guarded("H4", check_h4)
    _guarded("H5", check_h5)
    _guarded("H10", check_h10)
    _guarded("F6", check_f6)
    _guarded("H7/H8", check_h7_h8)
    for wid in ("W1", "W2", "W3"):
        out_of_batch(wid, "glm_web.py is not in this repository (phone only) — "
                          "out of this batch, stated on issue #721")
    failed = [cid for cid, ok, _ in RESULTS if not ok]
    print("\n%d checks: %d pass, %d fail (W1-W3 out of batch)"
          % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    return len(failed)


if __name__ == "__main__":
    sys.exit(main())
