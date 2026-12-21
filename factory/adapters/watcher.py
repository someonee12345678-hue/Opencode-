"""Folder watcher: debounce, dedup by content hash, quarantine bad files."""

import hashlib
import json
import os
import time


class FolderWatcher:
    def __init__(
        self,
        inbox: str,
        processed: str,
        quarantine: str,
        debounce_seconds: float = 0.2,
    ):
        self._inbox = inbox
        self._processed = processed
        self._quarantine = quarantine
        self._debounce = debounce_seconds
        self._seen_hashes = set()
        for directory in (inbox, processed, quarantine):
            os.makedirs(directory, exist_ok=True)

    def scan(self) -> list:
        """Returns valid, previously-unseen jobs; handles the rest safely."""
        jobs = []
        for name in sorted(os.listdir(self._inbox)):
            path = os.path.join(self._inbox, name)
            if not os.path.isfile(path):
                continue
            if not self._settled(path):
                continue

            with open(path, "rb") as handle:
                raw = handle.read()
            digest = hashlib.sha256(raw).hexdigest()
            try:
                job = json.loads(raw.decode("utf-8"))
                if (
                    not isinstance(job, dict)
                    or "id" not in job
                    or "text" not in job
                ):
                    raise ValueError("missing id/text")
            except (ValueError, UnicodeDecodeError):
                self._move(
                    path,
                    os.path.join(self._quarantine, name),
                )
                continue

            if digest in self._seen_hashes:
                self._move(
                    path,
                    os.path.join(self._processed, name),
                )
                continue

            self._seen_hashes.add(digest)
            job["_hash"] = digest
            jobs.append(job)
            self._move(
                path,
                os.path.join(self._processed, name),
            )
        return jobs

    def _settled(self, path: str) -> bool:
        first = os.path.getmtime(path)
        time.sleep(self._debounce)
        return (
            first == os.path.getmtime(path)
            and os.path.getsize(path) > 0
        )

    @staticmethod
    def _move(src: str, dst: str) -> None:
        os.replace(src, dst)
