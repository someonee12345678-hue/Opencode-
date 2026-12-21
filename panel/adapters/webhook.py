"""Signed webhook transport and authenticated callback correlation."""

import hashlib
import hmac
import json
import os
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from panel.adapters.base import Adapter, result
from panel.adapters.openai_http import _NoRedirect


def _signature(secret, body):
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def _send(url, body, headers, timeout):
    request = Request(url, data=body, headers=headers, method="POST")
    with build_opener(_NoRedirect()).open(request, timeout=timeout) as response:
        if not 200 <= response.status < 300:
            raise ValueError("webhook rejected")


class WebhookAdapter(Adapter):
    def __init__(self, lane, ledger, *, url, secret_env, send=_send,
                 attempts=3, backoff=0.5, timeout=30, sleep=time.sleep):
        super().__init__(lane, ledger)
        endpoint = urlsplit(url)
        if (not endpoint.hostname or endpoint.username is not None or endpoint.password is not None
                or endpoint.query or endpoint.fragment or not (
                    endpoint.scheme == "https"
                    or (endpoint.scheme == "http" and endpoint.hostname == "localhost"))):
            raise ValueError("use HTTPS or localhost HTTP for the endpoint")
        secret = os.environ.get(secret_env)
        if not secret:
            raise ValueError("webhook secret is required")
        if not isinstance(attempts, int) or isinstance(attempts, bool) or not 1 <= attempts <= 10:
            raise ValueError("invalid attempts")
        self.url, self.secret = url, secret.encode("utf-8")
        self.send, self.attempts, self.backoff, self.timeout, self.sleep = (
            send, attempts, backoff, timeout, sleep)
        self._lock = threading.RLock()
        self._jobs = {}

    def _run(self, job):
        if job["payload_ref"] is not None:
            raise ValueError("references must be resolved by the caller")
        body = json.dumps(job, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        key = job["idempotency_key"]
        with self._lock:
            previous = self._jobs.get(key)
            if previous:
                if previous["body"] != body:
                    raise ValueError("idempotency conflict")
                return previous["result"]
            entry = {"body": body, "id": job["id"], "kind": job["kind"],
                     "privacy": job["privacy"], "result": result(job, "queued"),
                     "callback": None}
            self._jobs[key] = entry
        headers = {"Content-Type": "application/json", "Idempotency-Key": key,
                   "X-Adapter-Signature": _signature(self.secret, body)}
        try:
            for attempt in range(self.attempts):
                try:
                    self.send(self.url, body, headers, self.timeout)
                    break
                except (HTTPError, URLError, TimeoutError, OSError) as exc:
                    if (isinstance(exc, HTTPError) and exc.code < 500 and exc.code != 429
                            or attempt + 1 == self.attempts):
                        raise
                    self.sleep(self.backoff * 2 ** attempt)
        except Exception as exc:
            with self._lock:
                if entry["callback"] is not None:
                    return entry["result"]
                if isinstance(exc, HTTPError) and 400 <= exc.code < 500 and exc.code != 429:
                    entry["result"] = result(job, "failed", error="adapter_failed")
                    raise
                entry["result"] = result(job, "uncertain", error="execution_uncertain")
                self.ledger.append(event="adapter_failed", lane=self.lane, kind=job["kind"],
                                   privacy=job["privacy"], error="execution_uncertain",
                                   next_action="reconcile")
                return entry["result"]
        with self._lock:
            return entry["result"]

    def callback(self, body, signature):
        if not isinstance(signature, str) or not hmac.compare_digest(
                _signature(self.secret, body).encode(), signature.encode("utf-8")):
            raise PermissionError("invalid signature")
        message = json.loads(body)
        if (not isinstance(message, dict) or set(message) != {"id", "idempotency_key", "status", "output"}
                or message["status"] not in {"done", "failed"}
                or not isinstance(message["output"], dict)):
            raise ValueError("invalid callback")
        with self._lock:
            entry = self._jobs.get(message["idempotency_key"])
            if entry is None or entry["id"] != message["id"]:
                raise ValueError("unknown job")
            if entry["callback"] is not None:
                if entry["callback"] != message:
                    raise ValueError("conflicting callback")
                return
            if message["status"] == "failed":
                self.ledger.append(event="adapter_failed", lane=self.lane, kind=entry["kind"],
                                   privacy=entry["privacy"], error="adapter_failed",
                                   next_action="backup")
            entry["callback"] = message
            entry["result"] = result({"id": entry["id"]}, message["status"],
                                     output=message["output"] if message["status"] == "done" else {},
                                     error="adapter_failed" if message["status"] == "failed" else None)
