"""Single narrow gate: every job gets in line and receives an ETA."""

import time


class JobQueue:
    """Printer-queue model: one entrance, FIFO, position + ETA on entry.
    ETA = position x rolling average handling time (from the ledger).
    """

    def __init__(self, eta_seconds_per_job: float = 45.0):
        self._items = []
        self._eta = eta_seconds_per_job

    def enqueue(self, job: dict) -> dict:
        self._items.append(job)
        return self.ticket(job["id"])

    def ticket(self, job_id: str) -> dict:
        for position, job in enumerate(self._items, start=1):
            if job["id"] == job_id:
                return {
                    "id": job_id,
                    "position": position,
                    "eta_seconds": round(position * self._eta, 1),
                    "queued_at": job.setdefault("_queued", time.time()),
                }
        return {"id": job_id, "position": 0, "eta_seconds": 0}

    def pop(self) -> dict:
        return self._items.pop(0) if self._items else None

    def depth(self) -> int:
        return len(self._items)
