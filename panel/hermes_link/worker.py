"""Phone worker: takes job steps handed to Hermes (or its backup brain) and writes results back.

Runs in Termux. Every pass it asks the shared job record for a step assigned to
"hermes" and then "hermes-backup", runs it, saves the full answer to
~/hermes-jobs/<job>/<step>.md (private), and records a short result, a handoff
to another lane, or a stall. Only public jobs reach this worker; that rule is
enforced by the job store itself.
"""

import argparse
import os
import re
import subprocess
import sys
import time

from panel.hermes_link import common

LEASE_SECONDS = 1800
RUN_TIMEOUT = 1500
MAX_FAILS_PER_STEP = 2

INSTRUCTIONS = """You are doing one step of a shared job for Micah. Other bots may do the
other steps, so stay inside this step.

Job: {title}
Step: {step} (step {number} of {total})
{context}
What the job asks:
{text}

Earlier results on this job (one line each; the full answers are files in
~/hermes-jobs/{job_dir}/, read one back only if this step needs it):
{earlier}

Do this step now with your tools. Follow Micah's rules and the routing playbook in your
micah-autopilot skill. Do not ask Micah anything; if a risky command is refused, find
another way or explain. If another bot fits this step better, hand it over.
End your reply with exactly one of these lines:
RESULT: PASS - <one short line on what you did>
RESULT: FAIL - <one short line on what stopped you>
HANDOFF: <lane> - <why another bot should do this step>
Lanes you may hand to: {lanes}
"""

TAIL_RE = re.compile(
    r"^\s*(RESULT:\s*(PASS|FAIL)|HANDOFF:\s*([A-Za-z0-9_.-]+))\s*[-:]?\s*(.*)$",
    re.I | re.M)


def build_prompt(store, claim):
    record = store.get(claim["job"]["id"])
    job = claim["job"]
    ctx = claim.get("context") or {}
    context = ""
    if ctx.get("brief"):
        context += "Handoff note from the last bot: %s\n" % ctx["brief"][:2000]
    if ctx.get("next_step"):
        context += "Next thing to do: %s\n" % ctx["next_step"][:256]
    earlier = []
    for item in record["results"][-5:]:
        res = item.get("result") or {}
        earlier.append("- step %s by %s: %s %s" % (
            item.get("step"), item.get("lane"), res.get("status", ""),
            res.get("reason", "")))
    lanes = sorted(name for name, lane in common.lane_map().items()
                   if lane["on"] and name != claim["lane"])
    return INSTRUCTIONS.format(
        title=common.job_title(job), step=claim["step"],
        number=claim["step_index"] + 1, total=len(record["steps"]),
        context=context, text=common.job_text(job)[:6000] or "(no text)",
        earlier="\n".join(earlier) or "- none yet", lanes=", ".join(lanes),
        job_dir=re.sub(r"[^A-Za-z0-9_.-]", "_", job["id"]))


AUTOPILOT_SKILL = "micah-autopilot"


def hermes_argv(prompt, usage_file=None):
    """hermes -z with Micah's autopilot playbook preloaded when it is installed."""
    argv = ["hermes"]
    skill = os.path.expanduser("~/.hermes/skills/%s/SKILL.md" % AUTOPILOT_SKILL)
    if os.path.exists(skill):
        argv += ["-s", AUTOPILOT_SKILL]
    if usage_file:
        argv += ["--usage-file", str(usage_file)]
    return argv + ["-z", prompt]


def run_hermes(prompt):
    usage = common.jobs_dir() / ".usage" / ("%d-%d.json" % (time.time() * 1000, os.getpid()))
    proc = subprocess.run(hermes_argv(prompt, usage), capture_output=True, text=True,
                          timeout=RUN_TIMEOUT, stdin=subprocess.DEVNULL)
    return proc.returncode, (proc.stdout or "") + (
        "\n[stderr]\n" + proc.stderr[-2000:] if proc.returncode and proc.stderr else "")


def run_backup(prompt):
    path = os.path.expanduser(os.environ.get("HERMES_BACKUP_BRAIN",
                                             "~/hermes-brain/backup_brain.py"))
    sys.path.insert(0, os.path.dirname(path))
    import backup_brain  # noqa: E402  (Micah's backup brain, installed by hermes-brain-pkg)
    key = backup_brain.read_key()
    runner = backup_brain.Runner(ask=None, secret=key)  # unattended: risky commands refused
    answer, info = backup_brain.run_turn([{"role": "user", "content": prompt}],
                                         runner=runner, key=key)
    return (0 if info.get("lane") else 1), answer


RUNNERS = {"hermes": run_hermes, "hermes-backup": run_backup}

# ---- factory checks on the phone ----
CHECK_STEP = "phone-checks"
PUSH_STEP = "push-fix"  # PR rescue: push the fix commits to the bot's branch (pr_rescue.push_fix)
# A step assigned to lane "factory" runs the job's own deterministic checks here:
# each check is a fixed program list (no shell), from a short allow-list, inside
# Micah's home folder, plus a scan for keys in every file the job touched.
CHECK_PROGRAMS = {
    ("python", "-m", "pytest"), ("python", "-m", "py_compile"), ("python3", "-m", "pytest"),
    ("python3", "-m", "py_compile"), ("node", "--check"), ("ruff", "check"),
}


def _check_allowed(argv):
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
        return False
    if any(a in ("-c", "-e", "--eval") or ";" in a or "|" in a or "`" in a or "$(" in a for a in argv):
        return False
    if tuple(argv[:3]) in CHECK_PROGRAMS or tuple(argv[:2]) in CHECK_PROGRAMS:
        return True
    # python <file>.py where the file is in Micah's job or repo folders
    if argv[0] in ("python", "python3") and len(argv) >= 2 and argv[1].endswith(".py"):
        path = os.path.realpath(os.path.expanduser(argv[1]))
        roots = [os.path.realpath(str(common.jobs_dir())), os.path.realpath(os.path.expanduser("~/repos"))]
        return any(path.startswith(r + os.sep) for r in roots)
    return False


def run_factory_checks(store, claim):
    job = claim["job"]
    record = store.get(job["id"])
    checks = job.get("checks") or []
    lines, ok = [], True
    if not checks:
        ok, lines = False, ["the job lists no checks to run"]
    for check in checks[:10]:
        argv = [os.path.expanduser(a) for a in (check.get("argv") or [])]
        if not _check_allowed(argv):
            ok = False
            lines.append("refused check %s (not on the allow-list)" % " ".join(argv)[:120])
            continue
        try:
            proc = subprocess.run(argv, cwd=os.path.expanduser(check.get("cwd") or "~"),
                                  capture_output=True, text=True, timeout=600,
                                  stdin=subprocess.DEVNULL)
            out = (proc.stdout or "") + (proc.stderr or "")
            passed = proc.returncode == 0 and (not check.get("expect") or check["expect"] in out)
        except Exception as exc:
            passed, out = False, str(exc)
        ok = ok and passed
        lines.append("%s %s" % ("ok" if passed else "FAILED", " ".join(argv)[:120]))
    touched = []
    for c in record["checkpoints"]:
        touched += (c.get("context") or {}).get("files_touched", [])
    for path in sorted(set(touched)):
        try:
            if common.has_secret(open(os.path.expanduser(path), encoding="utf-8", errors="replace").read()):
                ok = False
                lines.append("FAILED key-looking text in %s" % os.path.basename(path))
        except OSError:
            pass
    text = "\n".join(lines) + "\nRESULT: %s - %s" % (
        "PASS" if ok else "FAIL", "factory checks passed" if ok else "; ".join(
            l for l in lines if not l.startswith("ok"))[:300])
    return (0 if ok else 1), text


def parse_tail(text):
    matches = list(TAIL_RE.finditer(text or ""))
    if not matches:
        return "fail", None, "no RESULT line in the answer"
    m = matches[-1]
    why = (m.group(4) or "").strip()[:480]
    if m.group(3):
        return "handoff", m.group(3), why
    return ("pass" if m.group(2).upper() == "PASS" else "fail"), None, why


def fails_on_step(record, index):
    return sum(1 for c in record["checkpoints"]
               if c.get("step") == index
               and str((c.get("context") or {}).get("brief", "")).startswith("FAILED"))


def handle(store, claim, runner=None):
    """Run one claimed step. Returns a short word for what happened."""
    lane = claim["lane"]
    job_id = claim["job"]["id"]
    token = claim["lease_token"]
    index = claim["step_index"]
    prompt = build_prompt(store, claim)
    run = runner or RUNNERS.get(lane)
    started = time.time()
    try:
        if lane == "factory" and claim["step"] == PUSH_STEP:
            from panel.hermes_link import pr_rescue
            code, text = pr_rescue.push_fix(claim["job"])
        elif lane == "factory":
            code, text = run_factory_checks(store, claim)
        else:
            code, text = run(prompt)
    except subprocess.TimeoutExpired:
        code, text = 1, "RESULT: FAIL - the step ran past %d seconds" % RUN_TIMEOUT
    except Exception as exc:  # never let one job stop the worker
        code, text = 1, "RESULT: FAIL - %s" % str(exc)[:300]
    out = common.jobs_dir() / re.sub(r"[^A-Za-z0-9_.-]", "_", job_id) / (
        "%02d-%s-%s.md" % (index, re.sub(r"[^A-Za-z0-9_.-]", "_", claim["step"]), lane))
    common.write_private(out, text)
    kind, target, why = parse_tail(text)
    if code != 0 and kind == "pass":
        kind, why = "fail", "the run ended with an error"
    seconds = int(time.time() - started)
    record = store.get(job_id)
    steps = record["steps"]
    next_name = steps[index + 1]["name"] if index + 1 < len(steps) else None
    base = {"files_touched": [str(out)], "next_step": next_name}

    if kind == "handoff":
        if target in common.lane_map() and common.lane_on(target) and target != lane:
            store.checkpoint(job_id, token, dict(base, brief="Handed over by %s: %s" % (lane, why),
                                                 next_step=claim["step"]),
                             release=True, next_lane=target)
            return "handoff:" + target
        kind, why = "fail", "asked to hand to %s, which is not an open lane" % target

    if lane != "factory":  # failing tests are the code's fault, not the lane's
        try:
            from panel.hermes_link import breaker
            breaker.record(lane, kind == "pass", why)
        except Exception:
            pass

    if kind == "pass":
        store.checkpoint(job_id, token, dict(base, brief="%s did %s: %s" % (lane, claim["step"], why),
                                             last_test_result=True))
        store.result(job_id, token, {"status": "done", "reason": why or "done", "passed": True},
                     cost={"seconds": seconds})
        return "pass"

    # Failed: hand the step to the lane's backup once, then stop and tell Micah.
    previous = fails_on_step(record, index)
    backup = common.lane_map().get(lane, {}).get("backup")
    note = "FAILED on %s: %s" % (lane, why)
    if previous + 1 < MAX_FAILS_PER_STEP and backup and common.lane_on(backup):
        store.checkpoint(job_id, token, dict(base, brief=note, next_step=claim["step"]),
                         release=True, next_lane=backup)
        return "backup:" + backup
    store.checkpoint(job_id, token, dict(base, brief=note, next_step=claim["step"]), release=True)
    store.update(job_id, status="stalled", decision="stalled at step %s: %s" % (claim["step"], why))
    common.notify("Job stalled", "%s, step %s: %s" % (common.job_title(claim["job"]), claim["step"], why))
    return "stalled"


def run_once(store, lanes=common.LOCAL_LANES + ("factory",), runners=None):
    done = []
    for lane in lanes:
        # The phone only runs factory steps named "phone-checks"; other factory steps stay
        # with the factory server.
        for step in ((CHECK_STEP, PUSH_STEP) if lane == "factory" else (None,)):
            try:
                claim = store.claim(lane, lease_seconds=LEASE_SECONDS, step=step)
            except PermissionError:
                done.append("not-eligible:" + lane)
                break
            if claim:
                done.append(handle(store, claim, (runners or {}).get(lane)))
                break
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description="Take job steps handed to Hermes")
    ap.add_argument("--once", action="store_true", help="one pass, then exit")
    ap.add_argument("--every", type=int, default=30, help="seconds between passes")
    a = ap.parse_args(argv)
    store = common.open_store()
    while True:
        try:
            for what in run_once(store):
                print(time.strftime("%H:%M:%S"), what, flush=True)
        except Exception as exc:
            print(time.strftime("%H:%M:%S"), "worker error:", exc, flush=True)
        if a.once:
            return 0
        time.sleep(max(5, a.every))


if __name__ == "__main__":
    sys.exit(main())
