"""Cooperative controls shared by the panel and running factory jobs."""

import threading
import time


class JobControls:
    def __init__(self):
        self._condition = threading.Condition()
        self._jobs = {}

    def start(self, job_id):
        with self._condition:
            if job_id in self._jobs:
                raise ValueError("job already running")
            self._jobs[job_id] = {"paused": False, "notes": []}

    def finish(self, job_id):
        with self._condition:
            self._jobs.pop(job_id, None)
            self._condition.notify_all()

    def status(self, job_id):
        with self._condition:
            job = self._jobs.get(job_id)
            return {"paused": job["paused"]} if job is not None else None

    def control(self, job_id, action, note=None):
        if not isinstance(action, str) or action not in {"pause", "resume", "steer"}:
            return None, "invalid_request"
        if action == "steer":
            if not isinstance(note, str) or not note.strip() or len(note) > 500:
                return None, "invalid_request"
        elif note is not None:
            return None, "invalid_request"
        with self._condition:
            job = self._jobs.get(job_id)
            if job is None:
                return None, "not_found"
            if action == "pause":
                if job["paused"]:
                    return None, "conflict"
                job["paused"] = True
            elif action == "resume":
                if not job["paused"]:
                    return None, "conflict"
                job["paused"] = False
                self._condition.notify_all()
            else:
                if len(job["notes"]) >= 20:
                    return None, "conflict"
                job["notes"].append(note)
            return {"job_id": job_id, "paused": job["paused"]}, None

    def checkpoint(self, job_id, remaining_seconds):
        deadline = time.monotonic() + max(0, remaining_seconds)
        with self._condition:
            job = self._jobs.get(job_id)
            if job is None:
                raise RuntimeError("job is not running")
            while True:
                if self._jobs.get(job_id) is not job:
                    raise RuntimeError("job is not running")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("job time budget exceeded")
                if not job["paused"]:
                    notes = "\n".join(job["notes"])
                    job["notes"].clear()
                    return notes
                self._condition.wait(remaining)
