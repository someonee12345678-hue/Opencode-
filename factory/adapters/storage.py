"""Ledger (append-only) and failure-fingerprint store. JSON files in mock mode."""

import hashlib
import json
import os
import time


class Ledger:
    """Append-only job ledger. Every state change is one line, never rewritten."""

    def __init__(self, path: str):
        self._path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    def record(self, job_id: str, state: str, detail: str = "") -> None:
        entry = {
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "job": job_id,
            "state": state,
            "detail": detail,
        }
        with open(self._path, "a") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")

    def entries(self, job_id: str) -> list:
        if not os.path.exists(self._path):
            return []
        entries = []
        with open(self._path) as handle:
            for line in handle:
                if not line.strip():
                    continue
                entry = json.loads(line)
                if entry["job"] == job_id:
                    entries.append(entry)
        return entries

    def states(self, job_id: str) -> list:
        return [entry["state"] for entry in self.entries(job_id)]


class Fingerprints:
    """Failure fingerprints: sha256 of (error kind + first differing detail).
    Consulted before retrying a fix; updated after every outcome.
    """

    def __init__(self, path: str):
        self._path = path
        self._data = {}
        if os.path.exists(path):
            with open(path) as handle:
                self._data = json.load(handle)

    @staticmethod
    def key(error_text: str, context: str = "") -> str:
        first = (
            error_text.strip().splitlines()[0]
            if error_text.strip()
            else ""
        )
        return hashlib.sha256(
            (first + "|" + context).encode()
        ).hexdigest()[:16]

    def seen(self, fingerprint: str) -> dict:
        return self._data.get(fingerprint, {})

    def record(
        self,
        fingerprint: str,
        error_text: str,
        fix_attempt: str,
    ) -> None:
        self._data[fingerprint] = {
            "error": (
                error_text.strip().splitlines()[0]
                if error_text.strip()
                else ""
            ),
            "fix": fix_attempt,
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        self._save()

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._path) or ".", exist_ok=True)
        tmp = self._path + ".tmp"
        with open(tmp, "w") as handle:
            json.dump(self._data, handle, indent=2, sort_keys=True)
        os.replace(tmp, self._path)
