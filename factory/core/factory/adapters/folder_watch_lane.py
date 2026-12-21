"""The factory's single folder-watch gate."""

from .watcher import FolderWatcher


class FolderWatchLane:
    def __init__(self, config, queue, ledger):
        watch = config.get("watcher", {})
        self._watcher = FolderWatcher(
            watch.get("inbox", "data/inbox"),
            watch.get("processed", "data/processed"),
            watch.get("quarantine", "data/quarantine"),
            watch.get("debounce_seconds", 0.2),
        )
        self._queue = queue
        self._ledger = ledger

    def poll_once(self):
        taken = 0
        for job in self._watcher.scan():
            job.setdefault("target", "generic")
            ticket = self._queue.enqueue(job)
            self._ledger.record(
                job["id"],
                "queued",
                "folder gate, position %d, eta %.1fs"
                % (
                    ticket["position"],
                    ticket["eta_seconds"],
                ),
            )
            taken += 1
        return taken
