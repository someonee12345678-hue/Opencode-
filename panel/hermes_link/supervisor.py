"""One process for everything Hermes's link runs in the background on the phone.

It replaces three shell loops (the job worker, the GitHub relay and the scheduler backup), each
with its own child processes. Android stops Termux when an app keeps too many child processes
("signal 9"), so fewer is safer.

Every 30 seconds: take job steps handed to Hermes (worker). Every 2 minutes: relay steps to the
bots that work from GitHub. Every 10 minutes: if Hermes's own scheduler hasn't run the watch for
75 minutes, run the watch and the GitHub intake here instead.

Start: python -m panel.hermes_link.supervisor   (from the repository root)
"""

import argparse
import contextlib
import io
import sys
import time

from panel.hermes_link import common

WORKER_EVERY = 30
RELAY_EVERY = 120
BACKUP_EVERY = 600
SCHEDULER_LATE = 4500


def _say(log, *parts):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *parts, file=log, flush=True)


def _quietly(func, argv):
    """Run a module's main() in this process and keep what it prints."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            func(argv)
        except SystemExit:
            pass
    return out.getvalue().strip()


def scheduler_late(now=None):
    try:
        last = float((common.jobs_dir() / ".watch-last").read_text(encoding="utf-8").strip() or 0)
    except (OSError, ValueError):
        last = 0
    return (now or time.time()) - last > SCHEDULER_LATE


def tick(state, store, gh, log, now=None):
    """One pass; ``state`` remembers when each part last ran."""
    from panel.hermes_link import github_relay, worker
    now = now or time.time()
    try:
        for what in worker.run_once(store):
            _say(log, "worker:", what)
    except Exception as exc:
        _say(log, "worker error:", exc)
    if now - state.get("relay", 0) >= RELAY_EVERY:
        state["relay"] = now
        try:
            for what in github_relay.run_once(store, gh):
                _say(log, "relay:", what)
        except Exception as exc:
            _say(log, "relay error:", exc)
    if now - state.get("backup", now) >= BACKUP_EVERY:
        state["backup"] = now
        if scheduler_late(now):
            from panel.hermes_link import intake, watch
            for name, func, argv in (("watch", watch.main, ["--scheduler-down"]),
                                     ("intake", intake.main, ["--quiet"])):
                try:
                    said = _quietly(func, argv)
                    if said:
                        _say(log, name + ":", said)
                except Exception as exc:
                    _say(log, name, "error:", exc)
    state.setdefault("backup", now)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Hermes link: worker, relay and scheduler backup in one process")
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args(argv)
    from panel.hermes_link.github_relay import GitHub
    store, gh, state = common.open_store(), GitHub(), {}
    log = sys.stdout
    with contextlib.suppress(Exception):
        from panel.hermes_link import rules_sync
        rules_sync.sync()
    while True:
        tick(state, store, gh, log)
        if a.once:
            return 0
        time.sleep(WORKER_EVERY)


if __name__ == "__main__":
    sys.exit(main())
