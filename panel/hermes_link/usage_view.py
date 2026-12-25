"""`hermes-usage`: one view of every metered service Micah's bots use.

Prints a short table and saves it to ~/hermes-jobs/USAGE.md (the daily scheduler job
refreshes it at 6 AM). Readings that can't be fetched say "can't read" with the page
where Micah can see them himself; nothing is guessed. The GitHub sign-in is borrowed
from `gh auth token` for the reading only and is never saved or printed.
"""

import argparse
import glob
import json
import os
import subprocess
import sys
import time

from panel.hermes_link import common

LINKS = {
    "chatgpt": "https://chatgpt.com/codex/settings/usage",
    "copilot": "https://github.com/settings/copilot",
    "github": "https://github.com/settings/billing/usage",
    "oathbreaker": "https://oathbreaker.ai",
    "muse": "https://github.com/someonee12345678-hue/Opencode-/issues?q=label%3Afor-muse",
}
WARN_AT = 0.8


def usage_dir():
    path = common.jobs_dir() / ".usage"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def hermes_totals(now=None):
    """Sum the per-run usage files the worker asks Hermes to write (-z --usage-file)."""
    now = now or time.time()
    day_start = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
    month_start = time.mktime(time.localtime(now)[:2] + (1, 0, 0, 0, 0, 0, -1))
    totals = {"today": {"tokens": 0, "calls": 0, "usd": 0.0, "runs": 0, "input": 0, "cached": 0,
                         "aux_tokens": 0, "aux_calls": 0},
              "month": {"tokens": 0, "calls": 0, "usd": 0.0, "runs": 0, "input": 0, "cached": 0,
                        "aux_tokens": 0, "aux_calls": 0}}
    for path in glob.glob(str(usage_dir() / "*.json")):
        try:
            stamp = os.path.getmtime(path)
            data = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        # Hermes writes total_including_auxiliary next to the main-session totals:
        # the auxiliary block is the helper models (compression, titles, vision).
        # Count the full figure, and keep the auxiliary share visible on its own.
        incl = data.get("total_including_auxiliary") or {}
        aux = data.get("auxiliary") or {}
        tokens = incl.get("total_tokens", data.get("total_tokens"))
        calls = incl.get("api_calls", data.get("api_calls"))
        for name, start in (("today", day_start), ("month", month_start)):
            if stamp >= start:
                bucket = totals[name]
                bucket["runs"] += 1
                bucket["tokens"] += int(tokens or 0)
                bucket["calls"] += int(calls or 0)
                bucket["input"] += int(data.get("input_tokens") or 0)
                bucket["cached"] += int(data.get("cache_read_tokens") or 0)
                bucket["aux_tokens"] += int(aux.get("total_tokens") or 0)
                bucket["aux_calls"] += int(aux.get("api_calls") or 0)
                try:
                    bucket["usd"] += float(data.get("estimated_cost_usd") or 0)
                except (TypeError, ValueError):
                    pass
    return totals


def verified_successes(store, now=None):
    """Jobs finished this month whose success was verified, not just claimed.

    Verified means the record holds a check that really ran and passed (a test
    result recorded by the factory checks or a test command), or a result that
    says a pull request merged. A model's own PASS line never counts.
    """
    now = now or time.time()
    month_start = time.mktime(time.localtime(now)[:2] + (1, 0, 0, 0, 0, 0, -1))
    count = 0
    for record in store.list():
        passed = False
        for entry in record.get("tests", []):
            result = entry.get("result")
            if result is True or (isinstance(result, dict) and result.get("ok") is True):
                passed = True
        if not passed:
            for item in record.get("results", []):
                reason = str((item.get("result") or {}).get("reason", "")).lower()
                if "merged" in reason and "pull request" in reason:
                    passed = True
        if not passed:
            continue
        done_at = max([item.get("at", 0) for item in record.get("results", [])] or [0])
        if done_at >= month_start:
            count += 1
    return count


def phone_work(store, now=None):
    now = now or time.time()
    day_start = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
    per_lane, open_jobs, stalled = {}, 0, 0
    for record in store.list():
        if record["status"] in ("queued", "running", "waiting"):
            open_jobs += 1
        if record["status"] == "stalled":
            stalled += 1
        for item in record["results"]:
            if (item.get("at") or record["updated"]) >= day_start:
                lane = per_lane.setdefault(item.get("lane") or "?", {"steps": 0, "seconds": 0})
                lane["steps"] += 1
                lane["seconds"] += int(((item.get("cost") or {}).get("seconds")) or 0)
    return {"lanes": per_lane, "open": open_jobs, "stalled": stalled}


def github_readings(token):
    from panel.usage import GitHubUsage
    reader = GitHubUsage(token=token)
    return {"copilot": reader.copilot(), "muse": reader.muse()}


def gh_token():
    try:
        out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=20,
                             stdin=subprocess.DEVNULL)
        return out.stdout.strip() or None
    except Exception:
        return None


def paused_lanes():
    from panel.hermes_link.watch import load_overrides
    return load_overrides().get("paused", {})


def _known(value):
    return value not in (None, "unknown")


def build(store, readings=None, now=None):
    now = now or time.time()
    hermes = hermes_totals(now)
    work = phone_work(store, now)
    if readings is None:
        token = gh_token()
        readings = github_readings(token) if token else {}
    rows, warnings = [], []
    t, m = hermes["today"], hermes["month"]
    rows.append(("Hermes (Oathbreaker)", "%d runs, %s tokens today; %s tokens this month%s" % (
        t["runs"], format(t["tokens"], ","), format(m["tokens"], ","),
        (", about $%.2f" % m["usd"]) if m["usd"] else ""), LINKS["oathbreaker"]))
    if m["aux_tokens"]:
        share = m["aux_tokens"] / float(m["tokens"]) if m["tokens"] else 0
        rows.append(("Hermes helper models", "%s of this month's %s tokens (about %d%%) were helper "
                     "models: compression, titles and vision" % (
                         format(m["aux_tokens"], ","), format(m["tokens"], ","), round(share * 100)), None))
    if m["input"]:
        rate = m["cached"] / float(m["input"] + m["cached"]) if (m["input"] + m["cached"]) else 0
        rows.append(("Hermes prompt cache", "about %d%% of this month's input tokens came from the cache "
                     "(higher is cheaper; switching models mid-chat resets it)" % round(rate * 100), None))
        if m["cached"] == 0:
            warnings.append("Hermes prompt cache read 0 tokens this month although %s input tokens "
                            "were billed; the cache is not being hit (a model switch mid-session "
                            "resets it)." % format(m["input"], ","))
    muse = readings.get("muse") or {}
    if _known(muse.get("used")):
        rows.append(("Muse", "%s of about 200,000,000 tokens used (%s today)" % (
            format(muse["used"], ","), format(muse.get("tokens_today", 0), ",")), LINKS["muse"]))
        if muse["used"] >= 200_000_000 * WARN_AT:
            warnings.append("Muse has used over 80 percent of its tokens.")
    else:
        rows.append(("Muse", "can't read right now", LINKS["muse"]))
    copilot = readings.get("copilot") or {}
    paused = paused_lanes()
    copilot_note = ("paused: %s" % paused["copilot-agent"]["why"]) if "copilot-agent" in paused else ""
    if _known(copilot.get("used")):
        rows.append(("Copilot", ("%s premium requests this month. %s" % (copilot["used"], copilot_note)).strip(), LINKS["copilot"]))
    else:
        rows.append(("Copilot", copilot_note or "can't read right now", LINKS["copilot"]))
    codex = ("Codex paused: %s. " % paused["codex"]["why"]) if "codex" in paused else ""
    rows.append(("ChatGPT and Codex", codex + "ChatGPT gives no reading outside its own page", LINKS["chatgpt"]))
    rows.append(("GitHub Actions", "Opencode- and uclrcde are public, so their runs are free; private repos use your monthly minutes",
                 LINKS["github"]))
    rows.append(("DeepSeek web", "free (never gets legal work)", None))
    lanes = ", ".join("%s %d steps" % (name, v["steps"]) for name, v in sorted(work["lanes"].items())) or "no steps today"
    rows.append(("Phone job record", "%s; %d open, %d stalled" % (lanes, work["open"], work["stalled"]), None))
    verified = verified_successes(store, now)
    if verified:
        rows.append(("Cost per verified success", "about %s tokens each over %d verified job%s this month "
                     "(total %s tokens; retries, helper models and escalations are all counted in the total)" % (
                         format(m["tokens"] // verified, ","), verified, "s" if verified != 1 else "",
                         format(m["tokens"], ",")), None))
    else:
        rows.append(("Cost per verified success", "no job this month has a verified success yet "
                     "(verified = a check ran and passed, or a pull request merged)", None))
    if paused:
        rows.append(("Paused lanes", "; ".join("%s (%s)" % (n, e.get("why", "")) for n, e in sorted(paused.items())), None))
    return rows, warnings


def render(rows, warnings):
    lines = ["# Usage, %s" % time.strftime("%Y-%m-%d %H:%M"), ""]
    lines += ["- **%s:** %s%s" % (name, text, (" (%s)" % link) if link else "") for name, text, link in rows]
    if warnings:
        lines += ["", "Warnings:"] + ["- " + w for w in warnings]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Usage of every metered service")
    ap.add_argument("--quiet", action="store_true", help="save USAGE.md; print only warnings")
    a = ap.parse_args(argv)
    rows, warnings = build(common.open_store())
    text = render(rows, warnings)
    common.write_private(common.jobs_dir() / "USAGE.md", text)
    if a.quiet:
        for w in warnings:
            print(w)
        if warnings:
            common.notify("Hermes usage warning", " ".join(warnings)[:300])
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
