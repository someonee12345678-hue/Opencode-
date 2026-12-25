"""Persist lane liveness and recover leases held by dead lanes."""

import json
import os
import tempfile
import time


class Watchdog:
    def __init__(self, lane_registry, path, queue=None):
        self.registry = lane_registry
        self.path = os.path.abspath(os.fspath(path))
        self.queue = queue

    def check(self, now=None):
        dead = self.registry.expire(now=time.time() if now is None else now)
        recovered = 0
        for lane in dead:
            recovered += self.registry.requeue_lane(lane, self.queue)
        self.persist()
        return recovered

    def persist(self):
        state = self.registry.snapshot()
        directory = os.path.dirname(self.path)
        os.makedirs(directory, mode=0o700, exist_ok=True)
        self._write_state(self.path, state)
        # H7: keep a last-good copy beside the state file. If the state file
        # is later damaged, restore() falls back to this copy instead of
        # losing every lane's paused/dead state and reviving lanes as on.
        self._write_state(self.path + ".bak", state)

    @staticmethod
    def _write_state(path, state):
        directory = os.path.dirname(path)
        descriptor, temporary = tempfile.mkstemp(prefix=".lanes-", dir=directory)
        try:
            if os.name != "nt":
                os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(state, handle, allow_nan=False, sort_keys=True)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
            if os.name != "nt":
                directory_fd = os.open(directory, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
        finally:
            if os.path.exists(temporary):
                os.remove(temporary)

    def _load_state(self, path):
        try:
            with open(path, encoding="utf-8") as handle:
                state = json.load(handle)
        except (OSError, OverflowError, TypeError, ValueError):
            return None
        try:
            self.registry.restore(state)
        except (OverflowError, TypeError, ValueError):
            return None
        return state

    def restore(self):
        if self._load_state(self.path) is not None:
            return True
        # Damaged (or missing) state file: try the last-good copy before
        # giving up. If neither copy is good, the registry stays empty —
        # no lane is reported alive — never silently switched back on.
        return self._load_state(self.path + ".bak") is not None
