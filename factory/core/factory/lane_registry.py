"""Resource-aware lane registration, heartbeats, and fenced queue claims."""

import math
import threading
import time


class LaneAwareQueue:
    def __init__(self, queue):
        self._queue = queue

    def enqueue(self, job, lane=None):
        if lane is None and isinstance(job, dict):
            resources = job.get("required_resources")
            if isinstance(resources, list) and len(resources) == 1:
                resource = resources[0]
                if resource in ("local", "github", "phone"):
                    lane = resource
                elif resource == "browser":
                    lane = "local"
            elif (job.get("origin") == "github"
                  and str(job.get("target", "")).lower()
                  in ("qwen", "qwen4", "qwen-4")):
                lane = "phone"
        return self._queue.enqueue(job, lane=lane)

    def __getattr__(self, name):
        return getattr(self._queue, name)


class LaneRegistry:
    def __init__(self):
        self._lanes = {}
        self._claims = {}
        self._lock = threading.RLock()

    def register(self, name, resources, timeout=60.0, *, queue_lane=None, now=None):
        if not isinstance(name, str) or not name:
            raise ValueError("lane name must be a nonempty string")
        if (not isinstance(resources, (list, tuple, set, frozenset))
                or not resources
                or any(not isinstance(resource, str) or not resource
                       for resource in resources)):
            raise ValueError("lane resources must be nonempty strings")
        if (not isinstance(timeout, (int, float)) or not math.isfinite(timeout)
                or timeout <= 0):
            raise ValueError("lane timeout must be finite and positive")
        if queue_lane is None:
            queue_lanes = [name]
        elif isinstance(queue_lane, str):
            queue_lanes = [queue_lane]
        elif (isinstance(queue_lane, (list, tuple, set, frozenset))
              and queue_lane
              and all(isinstance(item, str) and item for item in queue_lane)):
            queue_lanes = list(queue_lane)
        else:
            raise ValueError("queue lanes must be nonempty strings")
        with self._lock:
            if name in self._claims:
                raise ValueError("lane still owns a live claim")
            self._lanes[name] = {
                "resources": sorted(set(resources)),
                "timeout": float(timeout),
                "heartbeat": time.time() if now is None else float(now),
                "dead": False,
                "queue_lanes": sorted(set(queue_lanes)),
            }
            return self._public_lane(self._lanes[name])

    def heartbeat(self, name, now=None):
        with self._lock:
            lane = self._lanes.get(name)
            if lane is None or lane["dead"]:
                return False
            lane["heartbeat"] = time.time() if now is None else float(now)
            return True

    def expire(self, now=None):
        now = time.time() if now is None else now
        dead = []
        with self._lock:
            for name, lane in self._lanes.items():
                if not lane["dead"] and now - lane["heartbeat"] > lane["timeout"]:
                    lane["dead"] = True
                    dead.append(name)
        return dead

    def requeue_lane(self, name, queue=None):
        with self._lock:
            claim = self._claims.get(name)
            if claim is None:
                return 0
            if queue is None:
                return 0
            accepted = queue.requeue(
                claim["job"]["id"], claim["lease_token"],
            )
            self._claims.pop(name, None)
            return int(bool(accepted))

    def snapshot(self):
        with self._lock:
            return {
                "version": 1,
                "lanes": {
                    name: self._public_lane(lane)
                    for name, lane in self._lanes.items()
                },
            }

    def restore(self, state):
        if not isinstance(state, dict) or state.get("version") != 1:
            raise ValueError("unsupported lane registry state")
        lanes = state.get("lanes")
        if not isinstance(lanes, dict):
            raise ValueError("invalid lane registry state")
        restored = {}
        for name, lane in lanes.items():
            if (not isinstance(name, str) or not name or not isinstance(lane, dict)
                    or not isinstance(lane.get("resources"), list)
                    or not lane["resources"]
                    or any(not isinstance(item, str) or not item
                           for item in lane["resources"])
                    or not isinstance(lane.get("heartbeat"), (int, float))
                    or not math.isfinite(lane["heartbeat"])
                    or not isinstance(lane.get("timeout"), (int, float))
                    or not math.isfinite(lane["timeout"])
                    or lane["timeout"] <= 0
                    or type(lane.get("dead")) is not bool):
                raise ValueError("invalid lane registry state")
            queue_lanes = lane.get("queue_lanes", lane.get("queue_lane"))
            if isinstance(queue_lanes, str):
                queue_lanes = [queue_lanes]
            if (not isinstance(queue_lanes, list) or not queue_lanes
                    or any(not isinstance(item, str) or not item
                           for item in queue_lanes)):
                raise ValueError("invalid lane registry state")
            restored[name] = {
                "resources": sorted(set(lane["resources"])),
                "heartbeat": float(lane["heartbeat"]),
                "timeout": float(lane["timeout"]),
                "dead": lane["dead"],
                "queue_lanes": sorted(set(queue_lanes)),
            }
        with self._lock:
            self._lanes = restored
            self._claims.clear()

    def claim(self, queue, lease_seconds=60.0, eligible=None):
        with self._lock:
            def can_route(job):
                if eligible is not None and not eligible(job):
                    return False
                return self._matching_lane(job) is not None

            claim = queue.claim(lease_seconds, eligible=can_route)
            if claim is None:
                return None
            name = self._matching_lane(claim["job"])
            if name is None:
                queue.requeue(claim["job"]["id"], claim["lease_token"])
                return None
            self._claims[name] = claim
            claim["registry_lane"] = name
            return claim

    def release(self, name, job_id, lease_token):
        with self._lock:
            claim = self._claims.get(name)
            if (claim is None or claim["job"]["id"] != job_id
                    or claim["lease_token"] != lease_token):
                return False
            self._claims.pop(name, None)
            return True

    def lane(self, name):
        with self._lock:
            lane = self._lanes.get(name)
            return None if lane is None else self._public_lane(lane)

    def lanes(self):
        with self._lock:
            return {
                name: self._public_lane(lane)
                for name, lane in self._lanes.items()
            }

    def _matching_lane(self, job):
        requirements = self._requirements(job)
        if requirements is None:
            return None
        queue_lane = self._queue_lane(job)
        explicit_resources = job.get("required_resources") is not None
        for name, lane in self._lanes.items():
            if (lane["dead"] or name in self._claims
                    or (not explicit_resources and queue_lane not in lane["queue_lanes"])
                    or not requirements.issubset(lane["resources"])):
                continue
            return name
        return None

    @staticmethod
    def _requirements(job):
        required = job.get("required_resources")
        if required is not None:
            if (not isinstance(required, list) or not required
                    or any(not isinstance(item, str) or not item for item in required)):
                return None
            return set(required)
        target = str(job.get("target", "generic")).lower()
        if target in ("qwen", "qwen4", "qwen-4"):
            return {"phone"}
        if job.get("origin") == "github" or target == "github":
            return {"github"}
        return {"local"} if target == "generic" else {"phone"}

    @staticmethod
    def _queue_lane(job):
        target = str(job.get("target", "generic")).lower()
        if job.get("origin") == "github" or target == "github":
            return "github"
        return "local" if target == "generic" else "phone"

    @staticmethod
    def _public_lane(lane):
        return {
            "resources": list(lane["resources"]),
            "timeout": lane["timeout"],
            "heartbeat": lane["heartbeat"],
            "dead": lane["dead"],
            "queue_lanes": list(lane["queue_lanes"]),
        }
