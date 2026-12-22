"""Local, durable orchestration around the offline panel router."""

import fcntl
import json
import os
import re
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from panel.envelope import PHONE_HEARTBEAT_FIELDS, validate, validate_phone_heartbeat_fields
from panel.critics import critic_author
from panel.ledger import Ledger
from panel.register import LaneScoreStore, default_lane_score_path, load_register
from panel.router import Router
from panel.usage import GitHubUsage


HEARTBEAT_SECONDS = 30
SILENCE_SECONDS = 90
STALL_SECONDS = 24 * 60 * 60
RETENTION_DAYS = 30
DESTRUCTIVE = frozenset({"delete_profile", "delete_model"})
CONTROL_ACTIONS = DESTRUCTIVE | frozenset({
    "start_model", "stop_model", "restart_model", "pause_queue", "set_quiet_hours",
    "cap_context", "cap_threads", "switch_model_slot",
})
SAFE_LABEL = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
_FLOW_REQUESTER = re.compile(r"Flow ([A-Za-z0-9][A-Za-z0-9_-]{0,63})\Z")
_UNKNOWN = "unknown — not recorded"


def _approval_requester(value, privacy):
    if privacy == "kid":
        return _UNKNOWN
    if value == "Panel API":
        return value
    if isinstance(value, str) and _FLOW_REQUESTER.fullmatch(value):
        return value
    return _UNKNOWN


def _approval_effect(kind, privacy, action, requester):
    if privacy == "kid":
        return "Run the approved job."
    if action in CONTROL_ACTIONS:
        return f"Run the {action} control action."
    if requester.startswith("Flow "):
        return "Run the approved flow task."
    return f"Run the approved {kind} job."


def _now():
    return datetime.now(timezone.utc)


def _stamp(value):
    if value.tzinfo is None:
        raise ValueError("time must include a timezone")
    return value.astimezone(timezone.utc).isoformat()


def _label(value):
    if not isinstance(value, str) or not SAFE_LABEL.fullmatch(value):
        raise ValueError("invalid telemetry label")
    return value


def send_heartbeats(collect, sign, send, stop):
    """Send immediately and every 30 seconds until the supplied event is set."""
    while not stop.is_set():
        heartbeat = dict(collect())
        if "signature" in heartbeat:
            raise ValueError("collector must not supply a signature")
        heartbeat["signature"] = sign(heartbeat)
        send(heartbeat)
        if stop.wait(HEARTBEAT_SECONDS):
            break


class Controller:
    """A single-controller local queue. Callbacks are trusted integration boundaries."""

    def __init__(self, state_dir, *, lanes=None, status_path=None,
                 heartbeat_verifier=None, approval_verifier=None, completion_verifier=None,
                 usage_sources=None, notifier=None, clock=_now, meters=None):
        self.state_dir = Path(state_dir).expanduser().resolve()
        if self.state_dir.is_relative_to(Path(__file__).resolve().parent.parent):
            raise ValueError("state directory must be outside the repository")
        self.state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.state_dir.stat().st_mode & 0o077:
            raise ValueError("state directory must be private")
        self.status_path = Path(status_path) if status_path else Path(__file__).with_name("status.md")
        self.clock = clock
        self.heartbeat_verifier = heartbeat_verifier
        self.approval_verifier = approval_verifier
        self.completion_verifier = completion_verifier
        self.usage_sources = usage_sources or {}
        github = GitHubUsage(clock=clock)
        self.meters = meters if meters is not None else {
            "copilot-agent": github.copilot, "muse": github.muse,
        }
        self.notifier = notifier
        self._notified_stalls = set()
        self.lanes = list(load_register() if lanes is None else lanes)
        self.lock = (self.state_dir / "controller.lock").open("a")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.lock.close()
            raise RuntimeError("another controller owns this state directory") from None
        self.db = sqlite3.connect(self.state_dir / "controller.sqlite3")
        os.chmod(self.state_dir / "controller.sqlite3", 0o600)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE NOT NULL,
                envelope TEXT NOT NULL, state TEXT NOT NULL, lane TEXT,
                created TEXT NOT NULL, progress TEXT NOT NULL,
                approved INTEGER NOT NULL DEFAULT 0, result TEXT,
                requested_by TEXT, approval_effect TEXT
            );
            CREATE TABLE IF NOT EXISTS nodes (
                id TEXT PRIMARY KEY, heartbeat TEXT NOT NULL, seen TEXT NOT NULL,
                progress TEXT NOT NULL, progress_version INTEGER NOT NULL,
                sequence INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS expected_nodes (
                id TEXT PRIMARY KEY, registered TEXT NOT NULL
            );
        """)
        job_columns = {row[1] for row in self.db.execute("PRAGMA table_info(jobs)")}
        if "requested_by" not in job_columns:
            self.db.execute("ALTER TABLE jobs ADD COLUMN requested_by TEXT")
        if "approval_effect" not in job_columns:
            self.db.execute("ALTER TABLE jobs ADD COLUMN approval_effect TEXT")
        self.db.commit()
        self.score_store = LaneScoreStore(default_lane_score_path())
        self.router = Router(
            self.lanes,
            Ledger(self.state_dir / "routing.jsonl"),
            score_store=self.score_store,
        )
        # A crash while executing has an unknown outcome; never replay a write silently.
        with self.db:
            self.db.execute("UPDATE jobs SET state='uncertain' WHERE state='running'")
            self.db.execute("UPDATE jobs SET state='queued' WHERE state='selected'")

    def close(self):
        self.db.close()
        self.lock.close()

    def submit(self, job, *, requested_by=None):
        validate(job)
        author = critic_author(job)
        if author is not None and author not in self.router.by_name:
            raise ValueError("unknown critic author lane")
        # Private content remains on its node; only references and control metadata travel.
        private_fields = {"action", "author_lane", "subject"} if author else {"action"}
        if job["privacy"] != "public" and set(job["payload"]) - private_fields:
            raise ValueError("private jobs must use a payload reference")
        if author and job["privacy"] != "public" and not job["payload_ref"]:
            raise ValueError("private critic jobs require a payload reference")
        action = job["payload"].get("action")
        if action is not None and not isinstance(action, str):
            raise ValueError("invalid action")
        if job["kind"] == "control" and action not in CONTROL_ACTIONS:
            raise ValueError("control jobs require a known action")
        if action in DESTRUCTIVE and job["kind"] != "control":
            raise ValueError("destructive actions must be signed control jobs")
        hold = action in DESTRUCTIVE or job["approval"] != "none"
        requester = _approval_requester(requested_by, job["privacy"]) if hold else None
        effect = _approval_effect(job["kind"], job["privacy"], action, requester) if hold else None
        now = _stamp(self.clock())
        with self.db:
            try:
                self.db.execute(
                    "INSERT INTO jobs(id,idempotency_key,envelope,state,created,progress,"
                    "requested_by,approval_effect) VALUES(?,?,?,?,?,?,?,?)",
                    (job["id"], job["idempotency_key"], json.dumps(job, allow_nan=False),
                     "approval" if hold else "queued", now, now, requester, effect),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("duplicate job or idempotency key") from exc
        return "approval" if hold else "queued"

    def approvals(self):
        return [row[0] for row in self.db.execute(
            "SELECT id FROM jobs WHERE state='approval' ORDER BY created, id"
        )]

    def approval_items(self):
        """Return approval metadata without exposing job payloads."""
        rows = self.db.execute(
            "SELECT id,envelope,created,requested_by,approval_effect "
            "FROM jobs WHERE state='approval' ORDER BY created,id"
        ).fetchall()
        return self.approval_items_from_rows(rows)

    @staticmethod
    def approval_items_from_rows(rows):
        """Normalize persisted approval rows for read-only API display."""
        items = []
        for job_id, encoded, created, requested_by, approval_effect in rows:
            try:
                envelope = json.loads(encoded)
                privacy = envelope["privacy"]
                payload = envelope.get("payload")
                action = payload.get("action") if isinstance(payload, dict) else None
                if privacy not in {"kid", "micah", "public"}:
                    continue
                requester = _approval_requester(requested_by, privacy)
                effect = _approval_effect(envelope["kind"], privacy, action, requester)
                if approval_effect != effect:
                    effect = _UNKNOWN
            except (TypeError, ValueError, KeyError, AttributeError):
                continue
            items.append({
                "id": job_id,
                "kind": envelope["kind"],
                "privacy": privacy,
                "status": "pending",
                "requested_at": created,
                "requested_by": requester,
                "approval_effect": effect,
                "approval_source": "controller",
            })
        return items

    def decide(self, job_id, *, approve, proof):
        if not isinstance(approve, bool):
            raise ValueError("approval decision must be boolean")
        if self.approval_verifier is None or self.approval_verifier(job_id, proof) is not True:
            raise PermissionError("owner approval not verified")
        with self.db:
            cursor = self.db.execute(
                "UPDATE jobs SET state=?, approved=?, progress=? WHERE id=? AND state='approval'",
                ("queued" if approve else "denied", int(approve), _stamp(self.clock()), job_id),
            )
        if cursor.rowcount != 1:
            raise ValueError("job is not awaiting approval")

    def jobs(self):
        return [dict(zip(("id", "state", "lane", "progress"), row)) for row in self.db.execute(
            "SELECT id,state,lane,progress FROM jobs ORDER BY created,id"
        )]

    @staticmethod
    def _stall_key(item):
        return item.get("type"), item.get("id"), item.get("job_id")

    def _notify_stalls(self, items):
        if self.notifier is None:
            return
        new_items = [item for item in items if self._stall_key(item) not in self._notified_stalls]
        if new_items:
            self.notifier(new_items)
            self._notified_stalls.update(self._stall_key(item) for item in new_items)

    def _clear_job_stall_notice(self, job_id):
        self._notified_stalls = {
            key for key in self._notified_stalls
            if not (key[0] in {"lane", "phone_reconciliation"} and key[2] == job_id)
        }

    def finish(self, job_id, *, succeeded, proof):
        if not isinstance(succeeded, bool):
            raise ValueError("completion must be boolean")
        if self.completion_verifier is None or self.completion_verifier(job_id, proof) is not True:
            raise PermissionError("completion not verified")
        with self.db:
            cursor = self.db.execute(
                "UPDATE jobs SET state=?,progress=? WHERE id=? AND state IN "
                "('selected','manual','uncertain')",
                ("done" if succeeded else "failed", _stamp(self.clock()), job_id),
            )
        if cursor.rowcount != 1:
            raise ValueError("job is not awaiting completion")
        self._clear_job_stall_notice(job_id)

    def progress(self, job_id, *, proof):
        if self.completion_verifier is None or self.completion_verifier(job_id, proof) is not True:
            raise PermissionError("progress not verified")
        with self.db:
            cursor = self.db.execute(
                "UPDATE jobs SET progress=? WHERE id=? AND state IN ('selected','manual')",
                (_stamp(self.clock()), job_id),
            )
        if cursor.rowcount != 1:
            raise ValueError("job is not awaiting completion")
        self._clear_job_stall_notice(job_id)

    def run_queue(self, *, execute=None, allowance=None, verify_signature=None, legal=True,
                  reconcile=None):
        rows = self.db.execute(
            "SELECT id,envelope,approved,lane,result FROM jobs WHERE state IN ('queued','blocked') "
            "ORDER BY json_extract(envelope,'$.priority') DESC, created, id"
        ).fetchall()
        readings = {}

        def meter(name):
            if name not in readings and name in self.meters:
                try:
                    readings[name] = self.meters[name]().get("warning", "unknown")
                except Exception:
                    readings[name] = "unknown"
            return readings.get(name, "unknown")

        for job_id, encoded, approved, previous_lane, previous_reason in rows:
            nodes = self.nodes()
            job = json.loads(encoded)
            author = critic_author(job)
            available_lanes = [
                lane for lane in self.lanes
                if lane["target"] not in {"laptop", "phone"}
                or nodes.get(lane.get("node_id", lane["target"]), {}).get("status") in {"green", "amber"}
                or lane["name"] == author
            ]
            router = Router(
                available_lanes,
                self.router.ledger,
                score_store=self.score_store,
            )
            with self.db:
                cursor = self.db.execute(
                    "UPDATE jobs SET state='running' WHERE id=? AND state IN ('queued','blocked')",
                    (job_id,),
                )
            if cursor.rowcount != 1:
                continue
            pinned = (previous_lane == "phone" or any(
                lane["name"] == previous_lane and lane.get("provider") == "phone-node"
                for lane in self.lanes
            ))
            try:
                reconciled = None
                if pinned:
                    reconciled = ({"status": "queued", "error": "bridge_reconciliation_unavailable"}
                                  if reconcile is None
                                  else reconcile(previous_lane, job))
                    if not isinstance(reconciled, dict):
                        raise ValueError("invalid reconciliation")
                    status = reconciled.get("status")
                    if status not in {"queued", "done", "failed", "uncertain"}:
                        raise ValueError("invalid reconciliation")
                    if status == "failed" and reconciled.get("retry_safe") is True:
                        available_lanes = [lane for lane in available_lanes
                                           if lane["name"] != previous_lane]
                        router = Router(available_lanes, self.router.ledger)
                    else:
                        if status == "failed":
                            status = "uncertain"
                        result = {"status": status, "lane": previous_lane}
                        if status == "uncertain":
                            result["reason"] = "phone_reconciliation_uncertain"
                        elif (status == "queued"
                              and reconciled.get("error") == "bridge_reconciliation_unavailable"):
                            result["reason"] = "bridge_reconciliation_unavailable"
                if not pinned or (reconciled.get("status") == "failed"
                                  and reconciled.get("retry_safe") is True):
                    result = router.route(
                        job, execute=execute, allowance=allowance, legal=legal,
                        approved_by=job["approval"] if approved else None,
                        verify_signature=verify_signature, reconcile_failures=True, meter=meter,
                    )
            except Exception:
                # The executor may have run before an error: require explicit reconciliation.
                if pinned:
                    result = {"status": "uncertain", "lane": previous_lane,
                              "reason": "phone_reconciliation_uncertain"}
                else:
                    with self.db:
                        self.db.execute("UPDATE jobs SET state='uncertain' WHERE id=?", (job_id,))
                    continue
            status = result["status"]
            state = {"stalled": "blocked", "needs_approval": "approval"}.get(status, status)
            if status == "selected" and execute is None:
                state = "queued"
                selected_lane = result.get("lane")
                if selected_lane == "phone" or any(
                    lane["name"] == selected_lane and lane.get("provider") == "phone-node"
                    for lane in self.lanes
                ):
                    result["lane"] = None
            # Do not persist executor output; it may contain private content.
            with self.db:
                self.db.execute(
                    "UPDATE jobs SET state=?,lane=?,progress=CASE WHEN ? IN ('blocked','queued') "
                    "THEN progress ELSE ? END,result=? WHERE id=?",
                    (state, result.get("lane"), state, _stamp(self.clock()),
                     result.get("reason"), job_id),
                )
            if status == "done" and job["kind"] == "scrape":
                self.router.ledger.append(
                    event="scrape_result", lane=result.get("lane"), kind="scrape",
                    privacy=job["privacy"], error=None, next_action="recorded",
                    reference=job_id,
                )
            reason = result.get("reason")
            if reason in {"phone_reconciliation_uncertain", "bridge_reconciliation_unavailable"}:
                if reason != previous_reason:
                    self._clear_job_stall_notice(job_id)
                    self.router.ledger.append(
                        event="phone_reconciliation", lane=previous_lane, kind=job["kind"],
                        privacy=job["privacy"], error=reason, next_action="reconcile",
                        reference=job_id,
                    )
                    self._notify_stalls([{"type": "phone_reconciliation", "id": previous_lane,
                                          "job_id": job_id, "error": reason}])
            elif status == "stalled":
                self._notify_stalls([{
                    "type": "lane",
                    "id": result.get("lane") or job_id,
                    "job_id": job_id,
                }])
            else:
                self._clear_job_stall_notice(job_id)

    def heartbeat(self, heartbeat):
        """Accept only a verified, monotonic heartbeat; receipt time determines freshness."""
        if self.heartbeat_verifier is None or self.heartbeat_verifier(heartbeat) is not True:
            raise PermissionError("heartbeat not verified")
        required = {"node_id", "model_id", "tier", "queue_depth", "current_job",
                    "power", "disk", "ram", "last_error", "allowance_state",
                    "sequence", "progress_version", "signature"}
        if (not isinstance(heartbeat, dict) or not required <= set(heartbeat)
                or set(heartbeat) - required - PHONE_HEARTBEAT_FIELDS):
            raise ValueError("invalid heartbeat fields")
        validate_phone_heartbeat_fields(heartbeat)
        if (not isinstance(heartbeat["signature"], str)
                or not 1 <= len(heartbeat["signature"]) <= 4096):
            raise ValueError("invalid heartbeat signature")
        for field in ("node_id", "model_id", "tier", "power", "disk", "ram",
                      "last_error", "allowance_state", "current_job"):
            if heartbeat[field] is not None:
                _label(heartbeat[field])
        _label(heartbeat["node_id"])
        for field in ("sequence", "progress_version", "queue_depth"):
            if type(heartbeat[field]) is not int or heartbeat[field] < 0:
                raise ValueError("invalid heartbeat counter")
        now = _stamp(self.clock())
        with self.db:
            previous = self.db.execute(
                "SELECT sequence,progress_version,progress FROM nodes WHERE id=?",
                (heartbeat["node_id"],),
            ).fetchone()
            if previous and (heartbeat["sequence"] <= previous[0]
                             or heartbeat["progress_version"] < previous[1]):
                raise ValueError("stale heartbeat")
            progress = now if previous is None or heartbeat["progress_version"] > previous[1] else previous[2]
            self.db.execute(
                "INSERT OR REPLACE INTO nodes VALUES(?,?,?,?,?,?)",
                (heartbeat["node_id"], json.dumps({key: value for key, value in heartbeat.items()
                                                   if key != "signature"}), now, progress,
                 heartbeat["progress_version"], heartbeat["sequence"]),
            )
        if previous is None or heartbeat["progress_version"] > previous[1]:
            self._notified_stalls.discard(("node", heartbeat["node_id"], None))

    def expect_node(self, node_id):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO expected_nodes VALUES(?,?)",
                            (_label(node_id), _stamp(self.clock())))

    def nodes(self, expected=()):
        now = self.clock()
        nodes = {}
        for node_id, encoded, seen in self.db.execute("SELECT id,heartbeat,seen FROM nodes"):
            age = (now - datetime.fromisoformat(seen)).total_seconds()
            heartbeat = json.loads(encoded)
            status = "grey"
            if 0 <= age < SILENCE_SECONDS:
                status = "amber" if heartbeat["last_error"] is not None else "green"
            nodes[node_id] = {"heartbeat": heartbeat, "last_seen": seen, "status": status}
        for node_id in expected:
            nodes.setdefault(_label(node_id), {"heartbeat": None, "last_seen": None, "status": "grey"})
        for (node_id,) in self.db.execute("SELECT id FROM expected_nodes"):
            nodes.setdefault(node_id, {"heartbeat": None, "last_seen": None, "status": "grey"})
        return nodes

    def stalled(self):
        cutoff = _stamp(self.clock() - timedelta(seconds=STALL_SECONDS))
        jobs = [{"type": "lane", "id": lane or job_id, "job_id": job_id}
                for job_id, lane in self.db.execute(
                    "SELECT id,lane FROM jobs WHERE state IN "
                    "('queued','blocked','selected','manual','running','uncertain') AND progress<=?",
                    (cutoff,))]
        nodes = [{"type": "node", "id": node_id} for (node_id,) in self.db.execute(
            "SELECT id FROM nodes WHERE progress<=?", (cutoff,))]
        nodes.extend({"type": "node", "id": node_id} for (node_id,) in self.db.execute(
            "SELECT expected_nodes.id FROM expected_nodes LEFT JOIN nodes "
            "ON nodes.id=expected_nodes.id WHERE nodes.id IS NULL AND registered<=?", (cutoff,)))
        return jobs + nodes

    def write_usage(self):
        lines = ["# Lane usage", "", "| Lane | Used | Left |", "| --- | ---: | ---: |"]
        for lane in self.lanes:
            name = _label(lane["name"])
            used = left = "unknown"
            source = self.usage_sources.get(name)
            if source is not None:
                try:
                    reading = source()
                    if type(reading.get("used")) is int and reading["used"] >= 0:
                        used = str(reading["used"])
                    if type(reading.get("left")) is int and reading["left"] >= 0:
                        left = str(reading["left"])
                except Exception:
                    pass
            lines.append(f"| {name} | {used} | {left} |")
        self.status_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def prune(self):
        cutoff = _stamp(self.clock() - timedelta(days=RETENTION_DAYS))
        with self.db:
            self.db.execute(
                "UPDATE jobs SET envelope='{}',result=NULL WHERE state IN ('done','denied','failed') "
                "AND progress<=? AND envelope!='{}'", (cutoff,),
            )

    def run_once(self, **routing):
        self.run_queue(**routing)
        self.prune()
        self.write_usage()
        stalled = self.stalled()
        self._notify_stalls(stalled)
        return stalled


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Run the local panel controller")
    parser.add_argument("--state-dir", required=True, help="private persistent directory outside the repository")
    parser.add_argument("--once", action="store_true", help="run one maintenance cycle")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.once and not args.worker:
        stop = threading.Event()
        child = None

        def terminate_worker():
            if child is not None and child.poll() is None:
                try:
                    child.terminate()
                except ProcessLookupError:
                    pass

        def shutdown(_signum, _frame):
            stop.set()
            terminate_worker()

        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)
        while not stop.is_set():
            child = subprocess.Popen([sys.executable, "-m", "panel.controller", "--worker",
                                      "--state-dir", args.state_dir])
            if stop.is_set():
                terminate_worker()
            child.wait()
            if stop.wait(HEARTBEAT_SECONDS):
                break
    else:
        controller = Controller(args.state_dir)
        try:
            while True:
                controller.run_once()
                if args.once:
                    break
                time.sleep(HEARTBEAT_SECONDS)
        finally:
            controller.close()


if __name__ == "__main__":
    main()
