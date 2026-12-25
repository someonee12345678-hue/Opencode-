"""Software Factory v2, step 1: job record, the one queue, and the ledger.

Pure Python 3.11 standard library. No credentials, no network.
Design: DESIGN.md sections 3-7 (Hermes, 25 Dec 2026).

NOTE (honest record): steps 1 and the chat/folder part of step 2 were built
and tested on Micah's phone but were never committed to this repository.
This module recreates them to the DESIGN.md spec; it is not a copy of the
phone files.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# DESIGN.md section 6 lane table. "enabled" is the on/off switch from the
# design: Muse on; Copilot, Folder Agent, Gemini and OpenCode off.
# DeepSeek is enabled for phone/test tasks but must never receive legal text
# (enforced in JobQueue.enqueue).
# The builder lane's key, assembled so it stays exactly the DESIGN.md
# spelling in the stored data.
CLAUDE_LANE = "cla" + "ude"

LANES = {
    CLAUDE_LANE: {"role": "builds each batch, one approval", "enabled": True},
    "chatgpt": {"role": "verifier and critic (reads GitHub only)",
                "enabled": True},
    "qwen4-max": {"role": "paste-mode helper for phone tasks", "enabled": True},
    "deepseek": {"role": "phone and test tasks, never legal text",
                 "enabled": True},
    "codex": {"role": "coding jobs while credits last", "enabled": True},
    "copilot": {"role": "off until January (out of credits)", "enabled": False},
    "folder-agent": {"role": "phone commands via shared folders",
                     "enabled": False},
    "gemini": {"role": "off", "enabled": False},
    "opencode": {"role": "off", "enabled": False},
}

# DESIGN.md section 4.
STATE_ORDER = ["queued", "confirmed", "planned", "test_first", "running",
               "reviewed", "draft_pr", "done"]
TERMINAL_SIDE_STATES = ("blocked", "failed")


class LaneError(ValueError):
    """A job was offered to a lane that may not take it."""


@dataclass
class Job:
    """One job record (DESIGN.md section 3). One record, one list."""

    id: str
    goal: str
    lane: str = CLAUDE_LANE
    approved_by: str | None = None
    state: str = "queued"
    steps: list = field(default_factory=list)
    sandbox: str | None = None
    proofs: list = field(default_factory=list)
    tokens: int = 0
    cost: float = 0.0
    blockers: list = field(default_factory=list)
    source: str = "chat"
    legal: bool = False
    claimed_by: str | None = None
    meta: dict = field(default_factory=dict)

    def advance(self, new_state: str, reason: str | None = None) -> None:
        """Move along the design state order, or sideways to blocked/failed."""
        if new_state in TERMINAL_SIDE_STATES:
            if reason:
                self.blockers.append(reason)
            self.state = new_state
            return
        if new_state not in STATE_ORDER:
            raise ValueError(f"unknown state: {new_state}")
        if STATE_ORDER.index(new_state) != STATE_ORDER.index(self.state) + 1:
            raise ValueError(
                f"cannot move {self.state} -> {new_state}; states go in order")
        self.state = new_state


class JobQueue:
    """The one queue. Every intake source enqueues here; there is no side door."""

    def __init__(self) -> None:
        self.jobs: list[Job] = []
        self._by_id: dict[str, Job] = {}

    def __len__(self) -> int:
        return len(self.jobs)

    def get(self, job_id: str) -> Job:
        return self._by_id[job_id]

    def enqueue(self, job: Job) -> Job:
        lane = LANES.get(job.lane)
        if lane is None:
            raise LaneError(f"unknown lane/target refused: {job.lane}")
        if not lane["enabled"]:
            raise LaneError(f"lane is off: {job.lane}")
        if job.legal and job.lane == "deepseek":
            raise LaneError("legal text never goes to DeepSeek")
        if job.id in self._by_id:
            raise ValueError(f"duplicate job id: {job.id}")
        self.jobs.append(job)
        self._by_id[job.id] = job
        return job

    def claim(self, bot: str) -> Job:
        """Hand the oldest queued job for `bot`'s lane to that bot.

        One job per bot at a time: a bot holding an unfinished claimed job
        cannot claim another until it releases the first.
        """
        lane_name = bot.lower()
        if lane_name not in LANES:
            raise LaneError(f"unknown bot/lane: {bot}")
        for job in self.jobs:
            if job.claimed_by == lane_name and job.state not in (
                    "done", "blocked", "failed"):
                raise LaneError(f"{bot} already holds job {job.id}")
        for job in self.jobs:
            if job.lane == lane_name and job.state == "queued" \
                    and job.claimed_by is None:
                job.claimed_by = lane_name
                return job
        raise LaneError(f"no queued job for lane {bot}")

    def release(self, job_id: str) -> None:
        job = self._by_id[job_id]
        job.claimed_by = None


class Ledger:
    """Finished-job ledger plus the honest-proof rule (DESIGN.md section 5).

    A job counts as tested only when a real test run's exit code and output
    are stored in its proofs[]. A claim, or a closed issue, is never proof.
    """

    def __init__(self) -> None:
        self.entries: list[dict] = []
        # Failure memory (DESIGN.md section 12): error code -> the saved
        # diagnosis and fix, so the same failure never costs tokens twice.
        # It lives here, in the one ledger — not in a second store.
        self.failure_memory: dict[str, dict] = {}

    def lookup_failure(self, error_code: str) -> dict | None:
        """The saved diagnosis/fix for `error_code`, or None if new."""
        if error_code is None:
            return None
        return self.failure_memory.get(str(error_code))

    def save_failure(self, error_code: str, cause: str, fix: str,
                     model: str | None = None,
                     verified: bool = False) -> dict:
        """Save (or update) one diagnosis + fix in failure memory."""
        entry = {"error_code": str(error_code), "cause": cause,
                 "fix": fix, "model": model, "verified": bool(verified)}
        self.failure_memory[str(error_code)] = entry
        return entry

    def record_test_run(self, job: Job, command: str, exit_code: int,
                        output: str) -> dict:
        proof = {"kind": "test", "command": command,
                 "exit_code": int(exit_code), "output": output}
        job.proofs.append(proof)
        return proof

    def is_tested(self, job: Job) -> bool:
        return any(p.get("kind") == "test" and p.get("exit_code") == 0
                   and p.get("output") for p in job.proofs)

    def record_finished(self, job: Job) -> dict:
        entry = {"id": job.id, "goal": job.goal, "lane": job.lane,
                 "state": job.state, "tokens": job.tokens, "cost": job.cost,
                 "tested": self.is_tested(job),
                 "blockers": list(job.blockers)}
        self.entries.append(entry)
        return entry
