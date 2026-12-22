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
from phone.node.bridge import (BridgeError, HEARTBEAT, State, _author, _json,
                               _key, _number, encode_job)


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

    def _run(self, job):
        try:
            body = encode_job(job)
        except Exception:
            return result(job, "failed", error="invalid_phone_job")
        digest = hashlib.sha256((self.bridge.repo.casefold() + "\0" + body).encode()).hexdigest()
        key = "issue:" + self.bridge.repo.casefold() + ":" + _key(job["idempotency_key"])
        try:
            with self.state.locked() as db:
                self.bridge._verify()
                record = db.execute("SELECT digest,number FROM intents WHERE key=?", (key,)).fetchone()
                if record and record[0] != digest:
                    return result(job, "failed", error="idempotency_conflict")
                matches = self._matches(job, body)
                if record and record[1] is not None:
                    if matches != [record[1]]:
                        raise BridgeError("issue reconciliation uncertain")
                    number = record[1]
                elif matches:
                    number = matches[0]
                elif record:
                    raise BridgeError("issue creation uncertain")
                else:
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
                finished = self.bridge.result(number)
                if finished is None:
                    return result(job, "queued", output={"issue": number})
                response = result(job, finished["status"],
                                  output={"issue": number, "result": finished},
                                  error="phone_job_failed" if finished["status"] == "failed" else None)
                if finished["status"] == "failed" and finished.get("retry_safe") is True:
                    response["retry_safe"] = True
                return response
        except Exception:
            return result(job, "uncertain", error="bridge_unavailable_or_uncertain")

    def receive_heartbeat(self, controller, *, skip_duplicate=False):
        try:
            bridge = self.bridge
            if bridge.heartbeat_issue is None:
                raise BridgeError("heartbeat not configured")
            bridge._verify()
            bridge._issue(bridge.heartbeat_issue)
            candidates = []
            for comment in bridge._comments(bridge.heartbeat_issue):
                body = comment.get("body")
                if not _author(comment, bridge.owner) or not isinstance(body, str):
                    continue
                if HEARTBEAT in body and not body.endswith("\n" + HEARTBEAT):
                    raise BridgeError("invalid heartbeat marker")
                if body.endswith("\n" + HEARTBEAT):
                    if not _number(comment.get("id")):
                        raise BridgeError("invalid heartbeat")
                    candidates.append(comment)
            if not candidates:
                return False
            if len({comment["id"] for comment in candidates}) != len(candidates):
                raise BridgeError("conflicting heartbeats")
            latest = max(candidates, key=lambda comment: comment["id"])
            snapshot = json.loads(latest["body"][:-len("\n" + HEARTBEAT)])
            if not isinstance(snapshot, dict):
                raise BridgeError("invalid heartbeat")
            node_id = snapshot.get("node_id")
            sequence = snapshot.get("sequence")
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
                    return False
            controller.heartbeat(snapshot)
            return True
        except Exception:
            raise BridgeError("heartbeat unavailable or not verified") from None
