"""Watchdog recovery, persistence, and healthy-lane behavior."""

import json

from factory.watchdog import Watchdog


class Registry:
    def __init__(self):
        self.lanes = {
            "phone": {"heartbeat": 10, "timeout": 5, "dead": False},
            "local": {"heartbeat": 12, "timeout": 5, "dead": False},
        }
        self.claims = {"phone": ("job-1", "lease-1")}
        self.requeued = []

    def expire(self, now):
        dead = []
        for name, lane in self.lanes.items():
            if not lane["dead"] and now - lane["heartbeat"] > lane["timeout"]:
                lane["dead"] = True
                dead.append(name)
        return dead

    def requeue_lane(self, name, queue):
        claim = self.claims.pop(name, None)
        if claim is None:
            return 0
        job_id, token = claim
        queue.requeue(job_id, token)
        self.requeued.append(job_id)
        return 1

    def snapshot(self):
        return {"lanes": self.lanes}

    def restore(self, state):
        self.lanes = state["lanes"]


class Queue:
    def __init__(self):
        self.requeued = []

    def requeue(self, job_id, token):
        self.requeued.append((job_id, token))
        return True


def test_dead_lane_job_is_requeued(tmp_path):
    registry, queue = Registry(), Queue()
    watchdog = Watchdog(registry, tmp_path / "lanes.json", queue)

    assert watchdog.check(now=16) == 1
    assert queue.requeued == [("job-1", "lease-1")]
    assert registry.lanes["phone"]["dead"] is True


def test_lane_state_persists_and_restores_after_restart(tmp_path):
    path = tmp_path / "lanes.json"
    registry = Registry()
    original = Watchdog(registry, path)
    assert original.check(now=11) == 0

    restored_registry = Registry()
    restored_registry.lanes["phone"]["heartbeat"] = 0
    restored = Watchdog(restored_registry, path)
    assert restored.restore()
    assert restored_registry.lanes == registry.lanes
    assert json.loads(path.read_text())["lanes"]["phone"]["heartbeat"] == 10


def test_healthy_lane_is_untouched(tmp_path):
    registry, queue = Registry(), Queue()
    watchdog = Watchdog(registry, tmp_path / "lanes.json", queue)

    assert watchdog.check(now=14) == 0
    assert registry.lanes["local"]["dead"] is False
    assert queue.requeued == []


def test_damaged_state_file_restores_last_good_copy(tmp_path):
    # H7: a damaged state file must not lose the lane states — the last-good
    # copy written by persist() is restored, dead lanes stay dead.
    path = tmp_path / "lanes.json"
    registry, queue = Registry(), Queue()
    watchdog = Watchdog(registry, path, queue)
    assert watchdog.check(now=16) == 1  # phone lane dies and state persists
    assert registry.lanes["phone"]["dead"] is True

    path.write_text("{ damaged", encoding="utf-8")
    restored_registry = Registry()
    restored_registry.lanes["phone"]["dead"] = False
    restored = Watchdog(restored_registry, path, queue)
    assert restored.restore()
    assert restored_registry.lanes["phone"]["dead"] is True


def test_damaged_state_and_backup_fails_closed(tmp_path):
    # No good copy anywhere: restore reports failure and no lane is revived.
    path = tmp_path / "lanes.json"
    path.write_text("{ damaged", encoding="utf-8")
    registry = Registry()
    watchdog = Watchdog(registry, path, Queue())
    assert watchdog.restore() is False
