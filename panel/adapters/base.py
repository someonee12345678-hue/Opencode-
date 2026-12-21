"""Common result and failure handling for tool surfaces."""

from panel.envelope import validate


def result(job, status, *, output=None, model=None, usage=None, error=None):
    return {
        "id": job["id"], "status": status, "output": output or {},
        "output_ref": None, "model": model, "usage": usage or {},
        "not_checked": ["output_quality"], "error": error,
    }


class Adapter:
    def __init__(self, lane, ledger):
        self.lane = lane
        self.ledger = ledger

    def run(self, job):
        try:
            validate(job)
            return self._run(job)
        except Exception:
            kind = job.get("kind") if isinstance(job, dict) else None
            privacy = job.get("privacy") if isinstance(job, dict) else None
            if privacy not in {"kid", "micah", "public"}:
                privacy = "unknown"
            if kind not in {"chat", "code", "scrape", "health", "control", "report"}:
                kind = None
            self.ledger.append(event="adapter_failed", lane=self.lane, kind=kind,
                               privacy=privacy, error="adapter_failed", next_action="backup")
            return {
                "id": job.get("id") if isinstance(job, dict) else None,
                "status": "failed", "output": {}, "output_ref": None,
                "model": None, "usage": {}, "not_checked": ["output_quality"],
                "error": "adapter_failed",
            }

    def _run(self, job):
        raise NotImplementedError
