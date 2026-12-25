"""Software Factory v2, step 2 (existing part): chat + folder-inbox intake,
plus the restate-and-confirm step and the one approval (DESIGN.md sections
1-3, build order steps 2-3).

Recreated to spec — see the note in core.py. Pure stdlib, no credentials.
"""
from __future__ import annotations

import json
from pathlib import Path

from .core import CLAUDE_LANE, Job, JobQueue

_JOB_EXTENSIONS = (".txt", ".md", ".json")


class Intake:
    """Chat and folder sources, both handing jobs to the one queue."""

    def __init__(self, queue: JobQueue) -> None:
        self.queue = queue
        self._counter = 0
        self._seen_folder_files: set[str] = set()

    def _next_id(self, source: str) -> str:
        self._counter += 1
        return f"{source}-{self._counter:04d}"

    # -- chat -------------------------------------------------------------
    def submit_chat(self, text: str, lane: str = CLAUDE_LANE,
                    legal: bool = False) -> Job:
        goal = (text or "").strip()
        if not goal:
            raise ValueError("empty job text refused")
        job = Job(id=self._next_id("chat"), goal=goal, lane=lane,
                  legal=legal, source="chat")
        return self.queue.enqueue(job)

    # -- folder inbox -----------------------------------------------------
    def submit_folder(self, folder) -> list[Job]:
        """Each .txt/.md/.json file in the folder is one job, queued once.

        Re-scans never double-queue: a file path already seen is skipped.
        Unreadable or malformed files are skipped, never queued half-read.
        """
        folder = Path(folder)
        jobs: list[Job] = []
        for path in sorted(folder.iterdir()):
            if not path.is_file() or path.suffix.lower() not in _JOB_EXTENSIONS:
                continue
            key = str(path.resolve())
            if key in self._seen_folder_files:
                continue
            try:
                raw = path.read_text(encoding="utf-8")
                if path.suffix.lower() == ".json":
                    data = json.loads(raw)
                    goal = str(data["goal"]).strip()
                    lane = str(data.get("lane", CLAUDE_LANE))
                    legal = bool(data.get("legal", False))
                else:
                    goal, lane, legal = raw.strip(), CLAUDE_LANE, False
                if not goal:
                    continue
            except (OSError, ValueError, KeyError, TypeError):
                continue
            self._seen_folder_files.add(key)
            job = Job(id=self._next_id("folder"), goal=goal, lane=lane,
                      legal=legal, source="folder",
                      meta={"file": path.name})
            jobs.append(self.queue.enqueue(job))
        return jobs

    # -- restate + confirm (the one question, the one approval) -----------
    def restate(self, job: Job) -> str:
        return (f"You asked for: {job.goal}\n"
                "Is this what you mean? Is that everything?")

    def confirm(self, job_id: str, approved_by: str) -> Job:
        """The single approval; it covers the whole job (DESIGN.md section 1)."""
        job = self.queue.get(job_id)
        if job.approved_by is not None:
            raise ValueError(
                f"job {job_id} already approved by {job.approved_by}; "
                "one approval covers the whole job")
        job.approved_by = approved_by
        job.advance("confirmed")
        return job
