"""Shared helpers for the Hermes link: the job store path, lanes and safety checks."""

import json
import os
import re
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from panel.jobs import JobStore, load_register  # noqa: E402

HOME = Path(os.path.expanduser("~"))
# Lanes that run on the phone and that this link may act as.
LOCAL_LANES = ("hermes", "hermes-backup")
# Lanes reached through GitHub issues in this repository, with the label each one watches.
GITHUB_LANES = {"chatgpt": "chatgpt-job", "muse": "for-muse"}

LEGAL_RE = re.compile(
    r"\b(uclrcde|legal|lawsuit|litigant|court|judge|statute|plaintiff|defendant|"
    r"affidavit|tribunal|case law|caselaw|custody|parenting order)\b", re.I)
SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|(?i:api[_-]?key|password|token)\s*[:=]\s*\S{8,})")


def db_path():
    value = os.environ.get("OPENCODE_JOBS_DB")
    if value:
        return Path(value).expanduser()
    return HOME / ".local" / "state" / "opencode-jobs" / "jobs.sqlite3"


def open_store(path=None):
    return JobStore(path or db_path())


def jobs_dir():
    path = Path(os.environ.get("HERMES_JOBS_DIR", HOME / "hermes-jobs")).expanduser()
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def lane_map():
    return {item["name"]: item for item in load_register()}


def lane_on(name):
    lane = lane_map().get(name)
    return bool(lane and lane["on"])


def looks_legal(*texts):
    return any(isinstance(t, str) and LEGAL_RE.search(t) for t in texts)


def has_secret(*texts):
    return any(isinstance(t, str) and SECRET_RE.search(t) for t in texts)


def job_text(job):
    payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    text = job.get("text") or payload.get("text") or ""
    return text if isinstance(text, str) else ""


def job_title(job):
    title = job.get("title") or job_text(job).strip().splitlines()[:1]
    if isinstance(title, list):
        title = title[0] if title else job.get("id", "job")
    return str(title)[:80]


def write_private(path, text):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def notify(title, text):
    """Tell Micah at once on the phone; also leave a line in the stall log."""
    line = "%s  %s: %s\n" % (time.strftime("%Y-%m-%d %H:%M"), title, text)
    log = jobs_dir() / "STALLED.log"
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(line)
    try:
        import subprocess
        subprocess.run(["termux-notification", "--title", title, "--content", text[:200]],
                       timeout=10, check=False, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    except Exception:
        pass


def summary(record):
    steps = record["steps"]
    index = record["active_step"]
    current = steps[index]["name"] if index < len(steps) else None
    last = record["results"][-1] if record["results"] else None
    return {
        "id": record["job"].get("id"),
        "title": job_title(record["job"]),
        "status": record["status"],
        "step": current,
        "step_lane": record["step_lanes"].get(str(index)) if current else None,
        "steps": ["%s:%s" % (s["name"], record["step_lanes"].get(str(i), "router picks"))
                  for i, s in enumerate(steps)],
        "last_result": last and {"step": last["step"], "lane": last["lane"],
                                 "result": last["result"]},
        "open_help": len([h for h in record.get("help_events", [])
                          if h.get("status") == "open"]),
    }


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def last_decision(record):
    decisions = record.get("decisions") or []
    last = decisions[-1] if decisions else ""
    return last if isinstance(last, str) else json.dumps(last)[:300]
