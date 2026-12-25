"""Failover routing: a lane that keeps failing is paused for a while, and its waiting work moves on.

Circuit breaker, built on the phone's lane-health file (pauses only, see panel/register.py):
- Every step result is recorded per lane (worker and relay call record()).
- 3 failures in a row within 6 hours pause the lane for 2 hours. When the pause runs out the
  lane is tried again; if it fails again at once, the next pause doubles (up to 24 hours).
  A success closes the breaker and resets the count.
- Lanes Micah switched off, and pauses he asked for, are never touched here.

reroute_paused() (run by the lane watch) moves steps that wait on a paused or switched-off lane
to the first open lane down that lane's backup chain, so a pause never strands work.
"""

import json
import re
import time

from panel.hermes_link import common

FAIL_LIMIT = 3
WINDOW = 6 * 3600
COOLDOWN = 2 * 3600
MAX_COOLDOWN = 24 * 3600
SHORT_COOLDOWN = 30 * 60
PROBE_LEASE = 30 * 60

# Failure classes: what kind of failure it was decides what the breaker does.
# Z.ai (GLM) returns most of these as HTTP 429 with a business code in the body
# (docs.z.ai, "Errors - Overview", checked 2026-12-25): 1113 is insufficient
# balance, 1302 rate limit, 1305 overloaded, 1308/1310 usage limits, 1309/1314
# plan expired, and 1000-1005 (HTTP 401) are authentication. Splitting on the
# HTTP status alone would treat "no money" as "slow down", so the code wins.
_ZAI_CODES = {
    "1113": "balance",
    "1302": "rate_limit", "1305": "overloaded",
    "1308": "balance", "1310": "balance", "1316": "balance", "1317": "balance",
    "1318": "balance", "1319": "balance", "1320": "balance", "1321": "balance",
    "1309": "plan_expired", "1314": "plan_expired",
    "1000": "auth", "1001": "auth", "1003": "auth", "1005": "auth",
    "1311": "plan_expired", "1313": "auth", "1315": "auth",
}
_CODE_RE = re.compile(r"\b(1[0-3]\d{2})\b")
# Classes only Micah or a plan reset can fix: pause at once, for the long cooldown.
OWNER_CLASSES = {"auth", "balance", "plan_expired"}
# Classes that heal by themselves: pause briefly, not for hours.
SHORT_CLASSES = {"rate_limit", "overloaded"}


def classify_failure(why):
    """Name the kind of failure from the lane's own words (and any Z.ai code in them)."""
    text = str(why or "")
    for code in _CODE_RE.findall(text):
        if code in _ZAI_CODES:
            return _ZAI_CODES[code]
    low = text.lower()
    if "insufficient balance" in low or "out of credit" in low or "no resource package" in low \
            or "402" in low:
        return "balance"
    if "plan" in low and "expired" in low or "subscription" in low and "expired" in low:
        return "plan_expired"
    if "unauthorized" in low or "authentication" in low or "key refused" in low \
            or "login" in low or "401" in low or "403" in low:
        return "auth"
    if "rate limit" in low or "too many requests" in low or "429" in low:
        return "rate_limit"
    if "overloaded" in low or "capacity" in low or "503" in low:
        return "overloaded"
    if "timed out" in low or "timeout" in low or "deadline" in low:
        return "timeout"
    return "other"


def counts_path():
    return common.db_path().with_name("lane-breaker.json")


def _load():
    try:
        return json.loads(counts_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(data):
    common.write_private(counts_path(), json.dumps(data, indent=1, sort_keys=True))


def _pause(data, lane, entry, why, cooldown, now, kind):
    from panel.hermes_link import watch
    until = now + cooldown
    watch.set_pause(lane, "%s (%s); trying again at %s" % (
        kind, (why or "no reason given")[:80], time.strftime("%H:%M", time.localtime(until))),
        source="breaker", until_ts=until)
    entry["fails"] = []
    entry["cooldown"] = min(max(cooldown * 2, COOLDOWN), MAX_COOLDOWN) \
        if kind.startswith("failed") else cooldown
    _save(data)
    common.notify("Lane paused", "%s: %s. Its backup takes over until %s."
                  % (lane, kind, time.strftime("%H:%M", time.localtime(until))))
    return "paused"


def arm_probe(lane):
    """A breaker pause ran out: the lane is half-open, one job may probe it."""
    data = _load()
    entry = data.setdefault(lane, {"fails": [], "cooldown": COOLDOWN})
    entry["probe_armed"] = True
    entry.pop("probe_since", None)
    _save(data)


def step_gate(lane, now=None):
    """May a step start on this lane now? 'open', 'probe' (the one half-open try), or 'closed'."""
    from panel.hermes_link import watch
    now = now or time.time()
    paused = watch.load_overrides().get("paused", {}).get(lane, {})
    if paused.get("source") == "breaker":
        until_ts = paused.get("until_ts")
        if isinstance(until_ts, (int, float)) and now < until_ts:
            return "closed"
    data = _load()
    entry = data.get(lane) or {}
    if entry.get("probe_armed"):
        since = entry.get("probe_since")
        if isinstance(since, (int, float)) and now - since < PROBE_LEASE:
            return "closed"  # the one probe job is already out
        entry["probe_since"] = now
        _save(data)
        return "probe"
    return "open"


def record(lane, ok, why="", now=None):
    """Record one step result for a lane. Returns 'paused' when this failure opened the breaker."""
    from panel.hermes_link import watch
    now = now or time.time()
    data = _load()
    entry = data.setdefault(lane, {"fails": [], "cooldown": COOLDOWN})
    if entry.get("probe_armed") or entry.get("probe_since"):
        # This result settles the half-open probe: one job decided the lane.
        entry.pop("probe_armed", None)
        entry.pop("probe_since", None)
        if ok:
            entry["fails"] = []
            entry["cooldown"] = COOLDOWN
            _save(data)
            watch.clear_pause(lane, source="breaker")
            return "ok"
        return _pause(data, lane, entry, why, min(int(entry.get("cooldown", COOLDOWN)), MAX_COOLDOWN),
                      now, "the half-open probe failed")
    if ok:
        entry["fails"] = []
        entry["cooldown"] = COOLDOWN
        _save(data)
        watch.clear_pause(lane, source="breaker")
        return "ok"
    kind = classify_failure(why)
    entry["class"] = kind
    paused = watch.load_overrides().get("paused", {}).get(lane, {})
    if paused and paused.get("source") != "breaker":
        _save(data)
        return "already-paused"
    if kind in OWNER_CLASSES:
        # No money, an expired plan or a broken login never heal by retrying:
        # pause at once for the long cooldown; Micah is told by the pause notice.
        return _pause(data, lane, entry, why, MAX_COOLDOWN, now,
                      "stopped at once: %s failure" % kind.replace("_", " "))
    entry["fails"] = [t for t in entry.get("fails", []) if now - t < WINDOW] + [now]
    if len(entry["fails"]) < FAIL_LIMIT:
        _save(data)
        return "counted"
    cooldown = min(int(entry.get("cooldown", COOLDOWN)), MAX_COOLDOWN)
    if kind in SHORT_CLASSES:
        cooldown = min(cooldown, SHORT_COOLDOWN)
    return _pause(data, lane, entry, why, cooldown, now,
                  "failed %d times in a row" % len(entry["fails"]))


def _open_backup(lane, lanes, legal):
    seen = {lane}
    name = (lanes.get(lane) or {}).get("backup")
    while name and name not in seen:
        seen.add(name)
        item = lanes.get(name)
        if item is None:
            return None
        if item["on"] and not (legal and (item.get("provider") == "deepseek"
                                          or name not in ("hermes", "hermes-backup"))):
            return name
        name = item.get("backup")
    if legal and lane != "hermes" and lanes.get("hermes", {}).get("on"):
        return "hermes"
    return None


def reroute_paused(store):
    """Move waiting steps off lanes that are paused or off. Returns 'job:from->to' lines."""
    lanes = common.lane_map()
    moved = []
    for record in store.list():
        if record["status"] not in ("queued", "running") or record["active_step"] >= len(record["steps"]):
            continue
        lane = record["step_lanes"].get(str(record["active_step"]))
        if not lane or lane == "router picks" or lanes.get(lane, {}).get("on", True):
            continue
        job = record["job"]
        legal = common.looks_legal(common.job_text(job), common.job_title(job))
        target = _open_backup(lane, lanes, legal)
        if not target:
            continue
        try:
            if store.reroute(job["id"], lane, target):
                moved.append("%s:%s->%s" % (job["id"], lane, target))
        except (PermissionError, ValueError):
            continue
    return moved
