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
import time

from panel.hermes_link import common

FAIL_LIMIT = 3
WINDOW = 6 * 3600
COOLDOWN = 2 * 3600
MAX_COOLDOWN = 24 * 3600


def counts_path():
    return common.db_path().with_name("lane-breaker.json")


def _load():
    try:
        return json.loads(counts_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(data):
    common.write_private(counts_path(), json.dumps(data, indent=1, sort_keys=True))


def record(lane, ok, why="", now=None):
    """Record one step result for a lane. Returns 'paused' when this failure opened the breaker."""
    from panel.hermes_link import watch
    now = now or time.time()
    data = _load()
    entry = data.setdefault(lane, {"fails": [], "cooldown": COOLDOWN})
    if ok:
        entry["fails"] = []
        entry["cooldown"] = COOLDOWN
        _save(data)
        watch.clear_pause(lane, source="breaker")
        return "ok"
    entry["fails"] = [t for t in entry.get("fails", []) if now - t < WINDOW] + [now]
    if len(entry["fails"]) < FAIL_LIMIT:
        _save(data)
        return "counted"
    paused = watch.load_overrides().get("paused", {}).get(lane, {})
    if paused and paused.get("source") != "breaker":
        _save(data)
        return "already-paused"
    cooldown = min(int(entry.get("cooldown", COOLDOWN)), MAX_COOLDOWN)
    until = now + cooldown
    watch.set_pause(lane, "failed %d times in a row (%s); trying again at %s" % (
        len(entry["fails"]), (why or "no reason given")[:80], time.strftime("%H:%M", time.localtime(until))),
        source="breaker", until_ts=until)
    entry["fails"] = []
    entry["cooldown"] = min(cooldown * 2, MAX_COOLDOWN)
    _save(data)
    common.notify("Lane paused", "%s failed %d times in a row; its backup takes over until %s."
                  % (lane, FAIL_LIMIT, time.strftime("%H:%M", time.localtime(until))))
    return "paused"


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
