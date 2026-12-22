"""Opt-in, single-process phone queue poller; no listener.

Run ``python -m panel.phone_service --config PATH --state-dir DIR [--once]``.
DIR is a private, persistent controller directory outside the repository and
should be dedicated to this phone-only controller. The CLI has no fallback
executor and no queue-submission listener; it holds the controller's exclusive
lock. It does not provide full router backup.

For submissions and actual backup execution, integrate PhoneService into the
single process that owns a Controller: submit with controller.submit(...),
construct its PhoneNodeAdapter, and call PhoneService.tick() periodically.
Pass both fallback_executor(lane, job) and fallback_allowance(lane) to enable
explicitly configured other lanes on that Controller. Without both, other
executors fail closed. The caller must supply live allowances for those lanes.
Previously queued phone jobs are reconciled read-only before any fallback,
regardless of heartbeat freshness or current allowance.

Configuration JSON:
  bridge: {repo, owner, token_env, state_dir, heartbeat_issue}
  heartbeat_key_env: name of an environment variable holding the shared key
  allowance_file: path to the externally maintained JSON budget snapshot
  poll_seconds: optional positive number, at most 3600 (default 30)

The key is UTF-8 encoded and must be at least 32 bytes. A trusted external
meter must refresh the allowance file as
  {"as_of":"<ISO timestamp>", "expires_at":"<ISO timestamp>",
   "lanes":{"phone":{"daily_token_budget":N, "daily_request_budget":N,
     "used_tokens":N, "used_requests":N, "projected_tokens":N, "reserve_tokens":N}}}
Every N is a nonnegative integer. Timestamps must include time zones, as_of
must be in the current UTC day and no more than five minutes old, and the
snapshot must not have expired. A snapshot can authorize at most one distinct
job, recorded durably before any submission; the same job may be reconciled.
The external meter is responsible for current usage and atomic file updates.
"""

import argparse
import hashlib
import json
import math
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from panel.adapters.phone_node import PhoneNodeAdapter
from panel.controller import Controller
from panel.register import load_register
from phone.node.bridge import Bridge
from phone.node.heartbeat import verify_heartbeat


_FIELDS = frozenset({"daily_token_budget", "daily_request_budget", "used_tokens",
                     "used_requests", "projected_tokens", "reserve_tokens"})
_MAX_AGE = timedelta(minutes=5)


def _object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate key")
        value[key] = item
    return value


def _timestamp(value):
    if not isinstance(value, str):
        raise ValueError("invalid timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("invalid timestamp")
    return parsed.astimezone(timezone.utc)


def read_allowance(path, now=None):
    """Return (observation time, phone budget), or None for any unusable file."""
    try:
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None or now.utcoffset() is None:
            return None
        now = now.astimezone(timezone.utc)
        with Path(path).expanduser().open("r", encoding="utf-8") as handle:
            raw = handle.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            return None
        data = json.loads(raw, object_pairs_hook=_object)
        if not isinstance(data, dict) or set(data) != {"as_of", "expires_at", "lanes"}:
            return None
        observed, expires = _timestamp(data["as_of"]), _timestamp(data["expires_at"])
        if (observed > now or now - observed > _MAX_AGE or now >= expires
                or observed.date() != now.date() or expires <= observed):
            return None
        lanes = data["lanes"]
        if not isinstance(lanes, dict):
            return None
        budget = lanes.get("phone")
        if (not isinstance(budget, dict) or set(budget) != _FIELDS
                or any(type(value) is not int or value < 0 for value in budget.values())):
            return None
        return observed.isoformat(), budget.copy()
    except (OSError, ValueError, TypeError, OverflowError):
        return None


class PhoneService:
    def __init__(self, controller, adapter, allowance_file, *, clock=None,
                 fallback_executor=None, fallback_allowance=None):
        self.controller = controller
        self.adapter = adapter
        self.allowance_file = allowance_file
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.fallback_executor = fallback_executor
        self.fallback_allowance = fallback_allowance
        controller.db.execute("CREATE TABLE IF NOT EXISTS phone_budget_claims "
                              "(observation TEXT PRIMARY KEY, job_digest TEXT NOT NULL)")
        controller.db.commit()

    def tick(self):
        heartbeat_ok = True
        try:
            self.adapter.receive_heartbeat(self.controller, skip_duplicate=True)
        except Exception:
            heartbeat_ok = False
            print("phone service: heartbeat unavailable", file=sys.stderr)
        reading = read_allowance(self.allowance_file, self.clock())
        used = False

        def allowance(lane):
            nonlocal used
            if lane.get("name") != "phone":
                if self.fallback_executor is None or self.fallback_allowance is None:
                    return None
                return self.fallback_allowance(lane)
            if reading is None or used or not heartbeat_ok:
                return None
            used = True
            return dict(reading[1])

        def execute(lane, job):
            if lane.get("name") != "phone":
                if self.fallback_executor is None or self.fallback_allowance is None:
                    return {"status": "uncertain", "error": "executor_unavailable"}
                try:
                    answer = self.fallback_executor(lane, job)
                    if not isinstance(answer, dict) or answer.get("status") not in {
                        "queued", "done", "failed", "uncertain"
                    }:
                        raise ValueError("invalid fallback result")
                    return answer
                except Exception:
                    return {"status": "uncertain", "error": "executor_unavailable"}
            if lane.get("provider") != "phone-node":
                return {"status": "uncertain", "error": "executor_unavailable"}
            if reading is None or not used:
                return {"status": "uncertain", "error": "allowance_unavailable"}
            try:
                canonical = json.dumps(job, sort_keys=True, separators=(",", ":"),
                                       ensure_ascii=True, allow_nan=False)
                digest = hashlib.sha256((self.adapter.bridge.repo.casefold() + "\0"
                                         + canonical).encode()).hexdigest()
                db = self.controller.db
                with db:
                    db.execute("INSERT OR IGNORE INTO phone_budget_claims VALUES(?,?)",
                               (reading[0], digest))
                    existing = db.execute(
                        "SELECT job_digest FROM phone_budget_claims WHERE observation=?",
                        (reading[0],)).fetchone()
                if existing is None or existing[0] != digest:
                    return {"status": "failed", "error": "allowance_already_used",
                            "retry_safe": True}
                return self.adapter.run(job)
            except Exception:
                return {"status": "uncertain", "error": "phone_executor_unavailable"}

        def reconcile(lane, job):
            if lane != "phone":
                return {"status": "uncertain", "error": "executor_unavailable"}
            try:
                return self.adapter.reconcile(job)
            except Exception:
                return {"status": "uncertain", "error": "bridge_unavailable_or_uncertain"}

        self.controller.run_once(execute=execute, allowance=allowance, legal=True,
                                 reconcile=reconcile)
        return reading is not None and heartbeat_ok


def _config(path):
    with Path(path).expanduser().open("r", encoding="utf-8") as handle:
        config = json.load(handle, object_pairs_hook=_object)
    if not isinstance(config, dict):
        raise ValueError("invalid configuration")
    name = config["heartbeat_key_env"]
    if not isinstance(name, str) or not name:
        raise ValueError("invalid configuration")
    key = os.environ.get(name, "").encode("utf-8")
    if len(key) < 32 or not isinstance(config["allowance_file"], str) or not config["allowance_file"]:
        raise ValueError("invalid configuration")
    interval = config.get("poll_seconds", 30)
    if (type(interval) not in (int, float) or not math.isfinite(interval)
            or not 0 < interval <= 3600):
        raise ValueError("invalid configuration")
    if not isinstance(config.get("bridge"), dict) or not config["bridge"].get("heartbeat_issue"):
        raise ValueError("invalid configuration")
    return config, key, interval


def main(argv=None):
    parser = argparse.ArgumentParser(description="Poll the configured private phone bridge")
    parser.add_argument("--config", required=True)
    parser.add_argument("--state-dir", required=True)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    controller = None
    try:
        config, key, interval = _config(args.config)
        phone = [lane for lane in load_register() if lane["name"] == "phone"]
        if (len(phone) != 1 or phone[0].get("provider") != "phone-node"
                or phone[0].get("target") != "phone" or phone[0].get("on") is not True
                or phone[0].get("automatic") is not True or phone[0].get("owner_only", False)):
            raise ValueError("phone lane unavailable")
        bridge = Bridge.from_config(config["bridge"])
        controller = Controller(args.state_dir, lanes=phone,
                                status_path=Path(args.state_dir).expanduser() / "status.md",
                                heartbeat_verifier=lambda heartbeat: verify_heartbeat(heartbeat, key))
        adapter = PhoneNodeAdapter("phone", controller.router.ledger, bridge=bridge,
                                   state_dir=controller.state_dir / "phone-bridge")
        service = PhoneService(controller, adapter, config["allowance_file"])
        print("phone service: phone-only; no fallback or submission listener", file=sys.stderr)
        while True:
            try:
                available = service.tick()
                if not available:
                    print("phone service: heartbeat or allowance unavailable", file=sys.stderr)
            except Exception:
                print("phone service: cycle failed", file=sys.stderr)
                if args.once:
                    return 1
                time.sleep(interval)
                continue
            if args.once:
                return 0 if available else 1
            time.sleep(interval)
    except KeyboardInterrupt:
        return 0
    except Exception:
        print("phone service: configuration or cycle failed", file=sys.stderr)
        return 1
    finally:
        if controller is not None:
            controller.close()


if __name__ == "__main__":
    sys.exit(main())
