"""Step-result cache for reruns (B30 ``reruns``).

Each pipeline step's result is stored keyed by a hash of everything that
feeds the step: the job text and spec, the step text, the verified code the
step builds on, the files in scope, the lane, and the effective settings
(step checks, best-of-n, platform). On a retry or a rerun, a stored result
whose hash still matches is reused and only the steps whose input changed
run again.

A result is stored only when its checks passed, and a stored entry whose
checks did not pass is never reused: a failed step always reruns. Failure
fingerprints are a separate store and are untouched by this module.

``seconds`` and ``tokens`` on an entry are what producing the result cost
the first time (tokens are a deterministic estimate: characters / 4,
rounded up, over the prompt and reply of the successful attempt). Reusing
an entry therefore saves exactly those amounts, which the pipeline records
on the ledger per job.
"""

import hashlib
import json
import math
import time

from .adapters.storage import FileLock, _replace_json


def estimate_tokens(*texts):
    """Deterministic token estimate: ceil(total characters / 4)."""
    total = sum(len(text or "") for text in texts)
    return int(math.ceil(total / 4)) if total else 0


def step_input_hash(inputs):
    """SHA-256 (truncated) of the canonical JSON of a step's inputs."""
    canonical = json.dumps(inputs, sort_keys=True, default=str,
                           allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]


def build_step_inputs(*, job, step, step_number, code_before, lane,
                      step_checks, best_of_n, platform):
    """Assemble the hashed inputs for one step from the job and settings.

    ``code_before`` chains the steps: when an earlier step's result changes,
    every later step's input hash changes with it, so only genuinely
    unchanged steps are reused.
    """
    spec = job.get("spec") if isinstance(job.get("spec"), dict) else {}
    files_in_scope = (
        job.get("files_in_scope")
        or spec.get("files_in_scope")
        or job.get("_changed_paths")
        or job.get("files")
        or []
    )
    return {
        "job_text": job.get("text", ""),
        "spec": job.get("spec"),
        "step": step,
        "step_number": step_number,
        "code_before": code_before,
        "files_in_scope": list(files_in_scope),
        "lane": lane,
        "settings": {
            "step_checks": step_checks,
            "best_of_n": best_of_n,
            "platform": platform,
            "kind": job.get("kind"),
        },
    }


class StepResultCache:
    """Step results keyed by input hash.

    With a ``path`` the cache is a durable JSON document updated atomically
    under a file lock (the same primitives as the failure fingerprints);
    without one it lives in memory for the life of the pipeline.
    """

    def __init__(self, path=None):
        self._path = str(path) if path else None
        self._lock = FileLock(self._path + ".lock") if self._path else None
        self._memory = {}

    def _load(self):
        if self._path is None:
            return dict(self._memory)
        import os

        if not os.path.exists(self._path):
            return {}
        with open(self._path, encoding="utf-8") as handle:
            data = json.loads(handle.read())
        if not isinstance(data, dict):
            raise ValueError("invalid step result cache")
        return data

    def _save(self, data):
        if self._path is None:
            self._memory = dict(data)
        else:
            _replace_json(self._path, data)

    def get(self, input_hash):
        """Return the stored entry for ``input_hash``, or ``None``.

        Entries whose checks did not pass are never returned, even if one
        was written into the store by hand: a failed step always reruns.
        """
        if self._lock is not None:
            with self._lock.hold():
                entry = self._load().get(input_hash)
        else:
            entry = self._memory.get(input_hash)
        if not isinstance(entry, dict):
            return None
        checks = entry.get("checks")
        if entry.get("passed") is not True or not isinstance(checks, dict) \
                or checks.get("ok") is not True:
            return None
        if not isinstance(entry.get("code"), str) or not entry["code"]:
            return None
        return entry

    def put(self, input_hash, *, code, checks, seconds, tokens):
        """Store a step result. Refuses results whose checks did not pass."""
        if not isinstance(checks, dict) or checks.get("ok") is not True:
            return False
        entry = {
            "code": code,
            "checks": checks,
            "passed": True,
            "seconds": float(seconds),
            "tokens": int(tokens),
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        if self._lock is not None:
            with self._lock.hold():
                data = self._load()
                data[input_hash] = entry
                self._save(data)
        else:
            self._memory[input_hash] = entry
        return True

    def snapshot(self):
        if self._lock is not None:
            with self._lock.hold():
                return self._load()
        return dict(self._memory)
