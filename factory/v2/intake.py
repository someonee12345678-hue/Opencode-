"""Intake and the restate-and-confirm step (design steps 2 and 3).

Every source hands the same Job object to the one Queue, so nothing enters by a side door.
"""
from __future__ import annotations

import json
from pathlib import Path

from .core import FactoryError, Job, Queue


class Intake:
    def __init__(self, queue: Queue):
        self.queue = queue

    def from_text(self, goal: str, source: str, job_id: str | None = None) -> Job:
        """Chat, webhook or scheduled job: plain text becomes one queued job."""
        return self.queue.add(Job(goal, job_id=job_id, source=source))

    def from_folder(self, inbox: Path, source: str = "folder") -> list[str]:
        """One JSON file per job. Bad files are left alone and reported, never guessed."""
        added, bad = [], []
        for path in sorted(Path(inbox).glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                job = Job(str(data["text"]), job_id=str(data["id"]), source=source)
                self.queue.add(job)
            except (OSError, ValueError, KeyError, TypeError, FactoryError) as exc:
                bad.append(path.name + ": " + str(exc)[:120])
                continue
            path.unlink()
            added.append(job.id)
        return added + bad

    def restate(self, job_id: str) -> str:
        """The plain-words restatement Micah sees before approving. No order is started."""
        job = self.queue.get(job_id)
        if job.state != "queued":
            raise FactoryError("job already left the queue: " + job.state)
        return "You asked for: %s. Is this what you mean? Is that everything?" % job.goal

    def approve(self, job_id: str, owner: str) -> Job:
        return self.queue.approve(job_id, owner)

    def answer(self, job_id: str, owner: str, text: str) -> Job:
        """A 'no' adds the correction to the goal and asks again, once."""
        lowered = (text or "").strip().lower()
        if lowered in ("yes", "y", "ok", "okay", "correct", "that's all", "thats all"):
            return self.approve(job_id, owner)
        job = self.queue.get(job_id)
        if len(job.steps) >= 1:
            raise FactoryError("asked twice: answer yes to approve, or change the goal")
        self.queue.move(job_id, "queued", note=text[:200])
        return job
