"""The troubleshooter (design section 12): wakes only when a job fails.

Order of work, cheapest first:
1. Known problems first, no AI: the error code is checked against the failure
   memory. A problem solved before gets the same fix applied for free.
2. Cheap AI diagnosis: a free model reads the job record, the error and the
   log, writes down why it failed, and proposes ONE fix.
3. The fix is applied and the tests rerun in the sandbox, up to 3 tries.
4. Escalate once to a stronger model. If that fails too, the gate closes and
   Micah gets the reason in one line.

Every diagnosis and fix is saved to the failure memory, so the same failure
never costs tokens twice. Model access is an injectable client, so tests run
with zero credentials and no network.

Model order (a rule, not a preference): Z.ai free Flash first, Groq as backup
with small prompts, on-demand Qwen4 when the phone is offline, NVIDIA free
for testing only. Legal jobs are refused for every one of these models, and
for DeepSeek, always.
"""
from __future__ import annotations

import json
from pathlib import Path

from .core import FactoryError, Queue

MODEL_ORDER = ("zai-flash", "groq", "qwen4-on-demand", "nvidia-free")
GROQ_PROMPT_LIMIT = 800
MAX_FIX_TRIES = 3

LEGAL_REFUSAL = "legal job: no free provider or DeepSeek may see it"


class FailureMemory:
    """Error code -> the diagnosis and fix that worked, kept in the queue root."""

    def __init__(self, root: Path):
        self.path = Path(root) / "failure_memory.json"
        self.entries: dict = {}
        if self.path.exists():
            self.entries = json.loads(self.path.read_text(encoding="utf-8"))

    def lookup(self, code: str) -> dict | None:
        entry = self.entries.get(code)
        return entry if entry and entry.get("verified") else None

    def save(self, code: str, diagnosis: str, fix: str, verified: bool) -> None:
        self.entries[code] = {"diagnosis": diagnosis[:4000], "fix": fix[:4000],
                              "verified": bool(verified)}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self.entries, sort_keys=True, indent=2),
                       encoding="utf-8")
        tmp.replace(self.path)


def _prompt(job, code: str, error_text: str, log: str, limit: int | None = None) -> str:
    text = ("Job goal: %s\nError code: %s\nError: %s\nLog tail: %s"
            % (job.goal, code, error_text[-2000:], log[-2000:]))
    return text[:limit] if limit else text


def _available(name: str, offline: bool, testing: bool) -> bool:
    if name == "qwen4-on-demand":
        return offline
    if name == "nvidia-free":
        return testing
    return True


def troubleshoot(queue: Queue, job_id: str, code: str, error_text: str, log: str,
                 clients: dict, apply_fix, rerun,
                 escalate_client=None, offline: bool = False,
                 testing: bool = False) -> dict:
    """Run the troubleshooter once for a failed job.

    `clients` maps model name -> callable(prompt) -> (diagnosis, fix) or None.
    `apply_fix(fix)` applies a proposed fix; `rerun()` reruns the tests and
    returns (exit_code, output). A fix counts only when the rerun's exit code
    and output are stored on the job as a proof (no false PASS).
    """
    job = queue.get(job_id)
    memory = FailureMemory(queue.root)

    def try_fix(fix: str, tries: int) -> bool:
        for _ in range(tries):
            apply_fix(fix)
            exit_code, output = rerun()
            if queue.add_proof(job_id, "troubleshooter-fix", True, exit_code, output):
                return True
        return False

    # 1. Known problem: saved fix, no AI at all.
    known = memory.lookup(code)
    if known:
        if try_fix(known["fix"], 1):
            return {"source": "memory", "passed": True, "model": None,
                    "diagnosis": known["diagnosis"]}
        # The saved fix stopped working; fall through and pay for a diagnosis.

    # Legal jobs never reach any model, free or otherwise.
    if getattr(job, "legal", False):
        queue.block(job_id, LEGAL_REFUSAL, "a human or a paid lane must look")
        return {"source": "refused", "passed": False, "model": None,
                "diagnosis": LEGAL_REFUSAL}

    # 2 + 3. Cheap diagnosis, one fix, tested up to MAX_FIX_TRIES times.
    for name in MODEL_ORDER:
        if not _available(name, offline, testing):
            continue
        client = clients.get(name)
        if client is None:
            continue
        limit = GROQ_PROMPT_LIMIT if name == "groq" else None
        result = client(_prompt(job, code, error_text, log, limit))
        if not result:
            continue
        diagnosis, fix = result
        memory.save(code, diagnosis, fix, verified=False)
        if try_fix(fix, MAX_FIX_TRIES):
            memory.save(code, diagnosis, fix, verified=True)
            return {"source": "model", "passed": True, "model": name,
                    "diagnosis": diagnosis}
        break  # one cheap diagnosis per failure; then escalate

    # 4. One escalation to a stronger model, then the gate closes.
    if escalate_client is not None:
        result = escalate_client(_prompt(job, code, error_text, log))
        if result:
            diagnosis, fix = result
            memory.save(code, diagnosis, fix, verified=False)
            if try_fix(fix, 1):
                memory.save(code, diagnosis, fix, verified=True)
                return {"source": "escalated", "passed": True, "model": "stronger",
                        "diagnosis": diagnosis}

    reason = "troubleshooter could not fix %s: %s" % (code, error_text.strip().splitlines()[0][:120] if error_text.strip() else "no error text")
    queue.block(job_id, reason, "Micah to look, or hand the job to another lane")
    return {"source": "escalated" if escalate_client else "model",
            "passed": False, "model": None, "diagnosis": reason}
