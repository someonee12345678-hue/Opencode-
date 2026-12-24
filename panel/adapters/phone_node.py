"""Asynchronous private issue adapter; rerun the same job to reconcile it.

Construct PhoneNodeAdapter(lane, ledger, bridge=Bridge(...), state_dir=...).
All panel writers for a repository must share this durable local state directory.
receive_heartbeat(controller) passes the latest owner snapshot to the controller's
normal signature/replay verification; it never replaces that verifier. Configure
the controller's heartbeat_verifier to verify the worker's signed snapshot
using the same signing convention and separately provisioned secret.
"""

import hashlib
import json

from panel.adapters.base import Adapter, result
from phone.node.bridge import (BridgeConflict, BridgeError, HEARTBEAT, State, _author,
                               _heartbeat_comment, _json, _key, _number, encode_job)


class PhoneNodeAdapter(Adapter):
    def __init__(self, lane, ledger, *, bridge, state_dir):
        super().__init__(lane, ledger)
        self.bridge = bridge
        self.state = State(state_dir)

    def _matches(self, job, body):
        issues = self.bridge.client.list_issues(self.bridge.repo)
        if not isinstance(issues, list) or any(not isinstance(i, dict) for i in issues):
            raise BridgeError("invalid issues")
        key = _key(job["idempotency_key"])
        matches = []
        for issue in issues:
            if "pull_request" in issue:
                continue
            text = issue.get("body")
            lines = text.split("\n", 2) if isinstance(text, str) else []
            if len(lines) < 2 or not lines[1].startswith("TASK: "):
                continue
            try:
                same = _key(lines[1][6:]) == key
            except (ValueError, TypeError, AttributeError):
                continue
            if not same:
                continue
            if (not _author(issue, self.bridge.owner) or text != body
                    or issue.get("title") != "[Phone-Node] " + job["kind"]
                    or not _number(issue.get("number"))):
                raise BridgeError("issue conflict")
            matches.append(issue["number"])
        if len(matches) > 1:
            raise BridgeError("issue conflict")
        return matches

    @staticmethod
    def _finished(job, number, finished):
        if finished is None:
            return result(job, "queued", output={"issue": number})
        response = result(job, finished["status"],
                          output={"issue": number, "result": finished},
                          error="phone_job_failed" if finished["status"] == "failed" else None)
        if finished["status"] == "failed" and finished.get("retry_safe") is True:
            response["retry_safe"] = True
        return response

    def reconcile(self, job):
        """Only read an existing recorded issue and its result; never create one."""
        try:
            try:
                body = encode_job(job)
            except Exception:
                raise BridgeConflict("invalid job") from None
            digest = hashlib.sha256((self.bridge.repo.casefold() + "\0" + body).encode()).hexdigest()
            key = "issue:" + self.bridge.repo.casefold() + ":" + _key(job["idempotency_key"])
            with self.state.locked() as db:
                self.bridge._verify()
                record = db.execute("SELECT digest,number FROM intents WHERE key=?", (key,)).fetchone()
                if not record or record[0] != digest or not _number(record[1]):
                    raise BridgeConflict("issue reconciliation uncertain")
                issue = self.bridge._job_issue(record[1])
                if issue.get("body") != body or issue.get("title") != "[Phone-Node] " + job["kind"]:
                    raise BridgeConflict("issue reconciliation uncertain")
                return self._finished(job, record[1], self.bridge.result(record[1]))
        except BridgeConflict:
            return result(job, "uncertain", error="bridge_reconciliation_conflict")
        except Exception:
            return result(job, "queued", error="bridge_reconciliation_unavailable")

    def _run(self, job):
        try:
            body = encode_job(job)
        except Exception:
            return result(job, "failed", error="invalid_phone_job")
        digest = hashlib.sha256((self.bridge.repo.casefold() + "\0" + body).encode()).hexdigest()
        key = "issue:" + self.bridge.repo.casefold() + ":" + _key(job["idempotency_key"])
        pre_intent = False
        try:
            with self.state.locked() as db:
                record = db.execute("SELECT digest,number FROM intents WHERE key=?", (key,)).fetchone()
                pre_intent = record is None
                if record and record[0] != digest:
                    return result(job, "failed", error="idempotency_conflict")
                self.bridge._verify()
                try:
                    matches = self._matches(job, body)
                except BridgeError:
                    pre_intent = False
                    raise
                if matches:
                    pre_intent = False
                if record and record[1] is not None:
                    if matches != [record[1]]:
                        raise BridgeError("issue reconciliation uncertain")
                    number = record[1]
                elif matches:
                    number = matches[0]
                elif record:
                    raise BridgeError("issue creation uncertain")
                else:
                    pre_intent = False
                    db.execute("INSERT INTO intents(key,digest) VALUES(?,?)", (key, digest))
                    db.commit()
                    try:
                        self.bridge.client.create_issue(
                            self.bridge.repo, "[Phone-Node] " + job["kind"], body)
                    except Exception:
                        pass
                    matches = self._matches(job, body)
                    if len(matches) != 1:
                        raise BridgeError("issue creation uncertain")
                    number = matches[0]
                db.execute("INSERT OR REPLACE INTO intents(key,digest,number) VALUES(?,?,?)",
                           (key, digest, number))
                db.commit()
                return self._finished(job, number, self.bridge.result(number))
        except Exception:
            if pre_intent:
                response = result(job, "failed", error="bridge_unavailable")
                response["retry_safe"] = True
                return response
            return result(job, "uncertain", error="bridge_unavailable_or_uncertain")

    def receive_heartbeat(self, controller, *, skip_duplicate=False):
        try:
            bridge = self.bridge
            if bridge.heartbeat_issue is None:
                raise BridgeError("heartbeat not configured")
            key = "heartbeat-receiver:" + bridge.repo.casefold() + ":" + str(bridge.heartbeat_issue)
            with self.state.locked() as db:
                bridge._verify()
                bridge._issue(bridge.heartbeat_issue)
                record = db.execute("SELECT number FROM intents WHERE key=?", (key,)).fetchone()
                if record is None:
                    candidates = []
                    for comment in bridge._comments(bridge.heartbeat_issue):
                        body = comment.get("body")
                        if _author(comment, bridge.owner) and isinstance(body, str) and HEARTBEAT in body:
                            _heartbeat_comment(comment, bridge.repo, bridge.heartbeat_issue, bridge.owner)
                            candidates.append(comment)
                    if not candidates:
                        return False
                    if len(candidates) != 1:
                        raise BridgeError("conflicting heartbeats")
                    number = candidates[0]["id"]
                    db.execute("INSERT INTO intents(key,digest,number) VALUES(?,?,?)",
                               (key, "ready", number))
                    db.commit()
                    comment = candidates[0]
                else:
                    if not _number(record[0]):
                        raise BridgeError("invalid heartbeat record")
                    comment = bridge.client.get_comment(bridge.repo, record[0])
                    if not isinstance(comment, dict) or comment.get("id") != record[0]:
                        raise BridgeError("invalid heartbeat record")
                body = _heartbeat_comment(comment, bridge.repo, bridge.heartbeat_issue, bridge.owner)
            snapshot = json.loads(body[:-len("\n" + HEARTBEAT)])
            if not isinstance(snapshot, dict):
                raise BridgeError("invalid heartbeat")
            node_id = snapshot.get("node_id")
            sequence = snapshot.get("sequence")
            if not isinstance(node_id, str) or type(sequence) is not int:
                raise BridgeError("invalid heartbeat key")
            sync_key = "received-heartbeat:" + bridge.repo.casefold() + ":" + str(
                bridge.heartbeat_issue
            ) + ":" + node_id + ":" + str(sequence)
            canonical = json.dumps(snapshot, sort_keys=True, separators=(",", ":"),
                                   ensure_ascii=True, allow_nan=False)
            digest = hashlib.sha256(canonical.encode()).hexdigest()
            with self.state.locked() as db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS sync_receipts "
                    "(key TEXT PRIMARY KEY, digest TEXT NOT NULL, state TEXT NOT NULL)"
                )
                receipt = db.execute(
                    "SELECT digest,state FROM sync_receipts WHERE key=?", (sync_key,)
                ).fetchone()
                if receipt and receipt[0] != digest:
                    raise BridgeConflict("heartbeat idempotency conflict")
                if receipt and receipt[1] == "applied":
                    return False
                db.commit()

            def mark_applied():
                with self.state.locked() as db:
                    db.execute(
                        "INSERT OR IGNORE INTO sync_receipts VALUES(?,?, 'applied')",
                        (sync_key, digest),
                    )
                    receipt = db.execute(
                        "SELECT digest,state FROM sync_receipts WHERE key=?", (sync_key,)
                    ).fetchone()
                    if receipt != (digest, "applied"):
                        raise BridgeConflict("heartbeat idempotency conflict")
                    db.commit()

            if skip_duplicate and isinstance(node_id, str) and type(sequence) is int:
                previous = controller.db.execute(
                    "SELECT heartbeat,sequence FROM nodes WHERE id=?", (node_id,)
                ).fetchone()
                if previous is not None and sequence == previous[1]:
                    verifier = controller.heartbeat_verifier
                    if verifier is None or verifier(snapshot) is not True:
                        raise BridgeError("heartbeat not verified")
                    payload = {key: value for key, value in snapshot.items() if key != "signature"}
                    if json.loads(previous[0]) != payload:
                        raise BridgeError("conflicting heartbeat")
                    mark_applied()
                    return False
            controller.heartbeat(snapshot)
            mark_applied()
            return True
        except Exception:
            raise BridgeError("heartbeat unavailable or not verified") from None
