"""Job, message and answer records + owner-rule pre-answers (spec step 3).

Message JSON: {"v":1,"job_id","msg_id","type","from_lane","at","title",
"body","options"?,"link"?,"expires_at"?,"rule_hint"?}
Answer JSON:  {"v":1,"msg_id","answer","note"?,"by":"owner"|"rule:<id>","at"}

"No answer = wait, never go ahead": anything that needs an answer blocks
until one arrives for its msg_id; a timeout raises a `problem` message
and the bot moves on.  Owner rules may pre-answer `approve` and `choose`
messages, but never money, terms, signing, sign-ins, account security,
or anything legal going to DeepSeek.
"""

import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from panel.ledger import Ledger

MESSAGE_TYPES = ("notify", "stream", "approve", "choose", "need_you",
                 "problem", "result", "heartbeat")

# The hard never-pre-approve list.  No owner rule can ever auto-answer
# a question in one of these areas.
NEVER_PRE_APPROVE = ("money", "terms", "signing", "signin", "security",
                     "legal_deepseek")

# message types that block the bot until an answer arrives
NEEDS_ANSWER = ("approve", "choose", "need_you", "problem")

WAITING = "waiting"


def now_iso():
    return datetime.now(timezone.utc).isoformat()


class RecordStore:
    """JSON-file records under one folder: jobs/, messages/, answers/."""

    def __init__(self, root, ledger=None):
        self.root = Path(root)
        self.ledger = ledger
        for name in ("jobs", "messages", "answers"):
            (self.root / name).mkdir(parents=True, exist_ok=True)

    # -- generic file records --------------------------------------------
    def _write(self, subdir, record):
        path = self.root / subdir / ("%s.json" % (record.get("id")
                                                  or record.get("msg_id")))
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
                               0o600), "w") as handle:
            handle.write(json.dumps(record, ensure_ascii=True, sort_keys=True))
        return path

    def _read(self, subdir, record_id):
        path = self.root / subdir / ("%s.json" % record_id)
        if not path.is_file():
            return None
        return json.loads(path.read_text())

    def _ledger_event(self, event, reference, kind=None):
        if self.ledger is not None:
            self.ledger.append(event=event, lane="recipe_http", kind=kind or "control",
                               privacy="public", error="none",
                               next_action="none", reference=reference)

    # -- jobs --------------------------------------------------------------
    def create_job(self, recipe, inputs, *, lane="recipe_http"):
        job = {
            "id": "job-" + uuid.uuid4().hex[:12],
            "recipe": recipe, "inputs": inputs, "status": "queued",
            "lane": lane, "created": now_iso(), "result": None,
            "check": None, "messages": [],
        }
        self._write("jobs", job)
        self._ledger_event("job_created", job["id"], kind="control")
        return job

    def get_job(self, job_id):
        return self._read("jobs", job_id)

    def save_job(self, job):
        self._write("jobs", job)

    # -- messages ------------------------------------------------------------
    def send_message(self, job_id, kind, title, body="", *, from_lane="recipe_http",
                     options=None, link=None, expires_at=None, rule_hint=None):
        if kind not in MESSAGE_TYPES:
            raise ValueError("unknown message type %r" % kind)
        message = {
            "v": 1, "job_id": job_id, "msg_id": "msg-" + uuid.uuid4().hex[:12],
            "type": kind, "from_lane": from_lane, "at": now_iso(),
            "title": title, "body": body,
        }
        if options is not None:
            message["options"] = options
        if link is not None:
            message["link"] = link
        if expires_at is not None:
            message["expires_at"] = expires_at
        if rule_hint is not None:
            message["rule_hint"] = rule_hint
        self._write("messages", message)
        self._ledger_event("message_%s" % kind, message["msg_id"])
        if job_id:
            job = self.get_job(job_id)
            if job is not None:
                job["messages"].append(message["msg_id"])
                self.save_job(job)
        return message

    def get_message(self, msg_id):
        return self._read("messages", msg_id)

    def open_messages(self):
        """Messages still waiting for an answer (the owner's inbox)."""
        open_types = set(NEEDS_ANSWER)
        out = []
        for path in sorted((self.root / "messages").glob("*.json")):
            message = json.loads(path.read_text())
            if message["type"] not in open_types:
                continue
            if self.get_answer(message["msg_id"]) is None:
                out.append(message)
        return out

    # -- answers ---------------------------------------------------------
    def answer(self, msg_id, answer, *, by="owner", note=None):
        message = self.get_message(msg_id)
        if message is None:
            raise KeyError("no message %r" % msg_id)
        record = {"v": 1, "msg_id": msg_id, "answer": answer, "by": by,
                  "at": now_iso()}
        if note is not None:
            record["note"] = note
        self._write("answers", record)
        self._ledger_event("message_answered", msg_id)
        return record

    def get_answer(self, msg_id):
        return self._read("answers", msg_id)

    # -- waiting -----------------------------------------------------------
    def wait_for_answer(self, msg_id, *, timeout_seconds=0, clock=None,
                        sleep=None):
        """Return the answer, or None while no answer exists.

        No answer is NEVER treated as consent: the caller waits or, past
        the deadline, raises a `problem` and moves on.
        """
        deadline = None
        if timeout_seconds:
            base = clock or (lambda: datetime.now(timezone.utc))
            deadline = base() + timedelta(seconds=timeout_seconds)
        while True:
            record = self.get_answer(msg_id)
            if record is not None:
                return record
            if deadline is None:
                return None
            base = clock or (lambda: datetime.now(timezone.utc))
            if base() >= deadline:
                return None
            if sleep is not None:
                sleep(0.05)


class OwnerRules:
    """Pre-answers from saved owner rules, with the hard never list."""

    def __init__(self, rules=None):
        # each rule: {"id", "when" (substring match on title/body),
        #             "answer", "area"}  -- area must not be never-approved
        self.rules = list(rules or [])

    def pre_answer(self, message):
        if message["type"] not in ("approve", "choose"):
            return None
        if message.get("rule_hint") in NEVER_PRE_APPROVE:
            return None
        text = "%s %s" % (message.get("title", ""), message.get("body", ""))
        lowered = text.lower()
        for area in NEVER_PRE_APPROVE:
            if area == "legal_deepseek" and "deepseek" in lowered and "legal" in lowered:
                return None
            if area != "legal_deepseek" and area in lowered:
                return None
        for rule in self.rules:
            if rule["when"].lower() in lowered:
                if rule.get("area") in NEVER_PRE_APPROVE:
                    continue
                return {"answer": rule["answer"], "by": "rule:%s" % rule["id"]}
        return None


def apply_answer_or_wait(store, message, *, rules=None, timeout_seconds=None):
    """Answer a message from the owner, a rule, or wait.  Returns
    (answer_record_or_None, problem_message_or_None)."""
    pre = (rules or OwnerRules()).pre_answer(message)
    if pre is not None:
        record = store.answer(message["msg_id"], pre["answer"], by=pre["by"])
        return record, None
    record = store.wait_for_answer(message["msg_id"],
                                   timeout_seconds=timeout_seconds or 0)
    if record is not None:
        return record, None
    problem = store.send_message(
        message["job_id"], "problem",
        "no answer for %s" % message["msg_id"],
        "waited without an answer; never proceeded without one",
        from_lane=message["from_lane"])
    return None, problem
