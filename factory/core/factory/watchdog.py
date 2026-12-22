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
        descriptor, temporary = tempfile.mkstemp(prefix=".lanes-", dir=directory)
        try:
            if os.name != "nt":
                os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(state, handle, allow_nan=False, sort_keys=True)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
            if os.name != "nt":
                directory_fd = os.open(directory, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
        finally:
            if os.path.exists(temporary):
                os.remove(temporary)

    def restore(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                state = json.load(handle)
        except FileNotFoundError:
            return False
        except (OverflowError, TypeError, ValueError):
            return False
        try:
            self.registry.restore(state)
        except (OverflowError, TypeError, ValueError):
            return False
        return True
