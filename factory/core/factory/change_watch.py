"""Daily source snapshots and measured lane retest receipts."""

import fcntl
import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree


class _PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.main = []
        self.body = []
        self.in_main = False
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.in_main = True
        if tag in {"script", "style", "head", "nav", "footer", "header"}:
            self.hidden.append(tag)

    def handle_endtag(self, tag):
        if tag == "main":
            self.in_main = False
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()

    def handle_data(self, data):
        if not self.hidden:
            self.body.append(data)
            if self.in_main:
                self.main.append(data)


def source_digest(kind, content):
    if not isinstance(content, str) or len(content) > 1_000_000:
        raise ValueError("invalid watch response")
    if kind in {"rss", "atom"}:
        if "<!DOCTYPE" in content.upper() or "<!ENTITY" in content.upper():
            raise ValueError("unsupported feed declarations")
        root = ElementTree.fromstring(content)
        expected = {"rss"} if kind == "rss" else {"feed"}
        if root.tag.rsplit("}", 1)[-1] not in expected:
            raise ValueError("unexpected feed root")
        item_tag = "item" if kind == "rss" else "entry"
        entries = [ElementTree.tostring(item, encoding="unicode") for item in root.iter()
                   if item.tag.rsplit("}", 1)[-1] == item_tag]
        normalized = json.dumps(sorted(entries), ensure_ascii=False)
    elif kind == "github_releases":
        releases = json.loads(content)
        if not isinstance(releases, list) or any(not isinstance(row, dict)
                                                 or not isinstance(row.get("tag_name"), str)
                                                 for row in releases):
            raise ValueError("invalid release list")
        normalized = json.dumps(sorted(
            (row["tag_name"], str(row.get("name") or ""), str(row.get("body") or ""),
             str(row.get("published_at") or "")) for row in releases
        ), ensure_ascii=False)
    elif kind in {"page", "status", "changelog"}:
        parser = _PageText()
        parser.feed(content)
        parser.close()
        normalized = " ".join(" ".join(parser.main or parser.body).split())
        if not normalized:
            raise ValueError("empty main text")
    else:
        raise ValueError("unknown watch source kind")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class ChangeWatcher:
    """Use a local writable register and trusted, injected fetch and queue adapters."""

    def __init__(self, register_path, fetch, enqueue):
        self.path = Path(register_path)
        self.fetch = fetch
        self.enqueue = enqueue

    @contextmanager
    def _locked(self):
        with self.path.with_suffix(self.path.suffix + ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if self.path.is_symlink():
                raise ValueError("register cannot be a symlink")
            yield json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, data):
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                             delete=False) as output:
                temporary = Path(output.name)
                json.dump(data, output, ensure_ascii=False, indent=2, allow_nan=False)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def run_nightly(self, today=None):
        today = today or datetime.now(timezone.utc).date()
        if type(today) is not date:
            raise ValueError("expected UTC date")
        day = today.isoformat()
        with self._locked() as data:
            state = data.setdefault("change_watch_state", {"snapshots": {}, "jobs": {}, "latest": {}})
            changed = False
            for lane in data["lanes"]:
                name = lane["name"]
                for source in lane.get("watch", []):
                    kind, url = source["kind"], source["url"]
                    address = urlsplit(url)
                    if (address.scheme != "https" or not address.hostname
                            or address.username is not None or address.password is not None):
                        raise ValueError("watch sources require a public HTTPS URL")
                    key = json.dumps([name, kind, url], separators=(",", ":"))
                    previous = state["snapshots"].get(key)
                    if previous and previous["day"] >= day:
                        continue
                    digest = source_digest(kind, self.fetch(url))
                    state["snapshots"][key] = {"day": day, "digest": digest}
                    changed = True
                    if previous and previous["digest"] != digest:
                        lane["tested"] = "untested"
                        # A limit retest does not re-certify model abilities.
                        # Retire pre-change capability evidence before any
                        # successful limit receipt can mark the lane tested.
                        profile = lane.get("capability_profile")
                        if isinstance(profile, dict):
                            profile["measured"] = {}
                        job_id = "lane-retest-" + hashlib.sha256(
                            f"{name}\n{day}".encode("utf-8")).hexdigest()[:24]
                        state["latest"][name] = job_id
                        state["jobs"].setdefault(job_id, {"lane": name, "status": "pending"})
            if changed:
                self._save(data)
            queued = []
            for job_id, receipt in state["jobs"].items():
                if receipt["status"] != "pending":
                    continue
                self.enqueue({
                    "id": job_id, "target": "generic", "origin": "lane-change-watch",
                    "text": f"Measure the request and token limits of lane {receipt['lane']} "
                            "using approved synthetic fixtures. Record only verified measurements.",
                    "watch_lane": receipt["lane"],
                })
                receipt["status"] = "queued"
                self._save(data)
                queued.append(job_id)
            return queued

    def record_result(self, job_id, limits):
        """Apply only a trusted measurement for the current retest of a lane."""
        from panel.register import validate_limits_v2

        validate_limits_v2(limits)
        if not limits or any(entry["source"] != f"measured: {job_id}" for entry in limits):
            raise ValueError("measured retest evidence required")
        with self._locked() as data:
            state = data.get("change_watch_state", {})
            receipt = state.get("jobs", {}).get(job_id)
            if receipt is None or receipt["status"] == "pending":
                raise ValueError("unknown or unqueued retest")
            if state["latest"].get(receipt["lane"]) != job_id:
                raise ValueError("stale retest")
            if receipt["status"] == "recorded":
                if receipt["limits"] != limits:
                    raise ValueError("retest already recorded")
                return
            lane = next(row for row in data["lanes"] if row["name"] == receipt["lane"])
            lane.setdefault("limits_v2", []).extend(limits)
            lane["tested"] = "tested"
            receipt.update(status="recorded", limits=limits)
            self._save(data)
