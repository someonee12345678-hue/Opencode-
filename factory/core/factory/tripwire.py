"""B30 part `tripwire`: fake keys that catch leaks and hijacked bots.

A few obviously fake key strings (honeytokens) are planted where a leak
or hidden instructions would reach: research inputs, the phone's
handoff folder, and a decoy config file in each public repo. The format
is made up — ``tripwire-decoy-<word>-<4 digits>-not-a-real-key`` — so
no real provider uses it and GitHub's secret scanning is not set off.

If any code is ever handed one of these strings as a credential, that
means the planted file leaked into a place it should never reach, or a
bot was steered into using it. The factory pipeline, the panel router
and the Hermes pickup hook all scan for the decoys: on a hit they
refuse the call, stop the job, and post an alert on a new GitHub issue
labelled ``tripwire``. Detection is inside our own code only — no
sign-ups, no outside alert service.

This module is the canonical list. The phone-side pickup hook carries
a copy of the same strings (it cannot import this package); a test
keeps the two lists equal.
"""

import re
import subprocess

DECOY_KEYS = (
    "tripwire-decoy-alpha-0001-not-a-real-key",
    "tripwire-decoy-bravo-0002-not-a-real-key",
    "tripwire-decoy-charlie-0003-not-a-real-key",
)

_DECOY_PATTERN = re.compile(r"tripwire-decoy-[a-z]+-\d{4}-not-a-real-key")

ALERT_LABEL = "tripwire"
ALERT_REPO = "someonee12345678-hue/Opencode-"


class TripwireTriggered(Exception):
    """A decoy key was about to be used. The job must stop."""

    def __init__(self, hits, where=""):
        self.hits = list(hits)
        self.where = where
        super().__init__(
            "tripwire: decoy key used"
            + (f" in {where}" if where else "")
            + f": {self.hits[0]}"
        )


def find_decoys(value):
    """Return the sorted set of decoy strings found anywhere in `value`.

    Scans strings, and recurses into dicts (keys and values), lists,
    tuples and sets. Anything else is ignored. The family pattern also
    catches a re-typed variant with a different word or number.
    """
    hits = set()
    if isinstance(value, str):
        for decoy in DECOY_KEYS:
            if decoy in value:
                hits.add(decoy)
        hits.update(_DECOY_PATTERN.findall(value))
    elif isinstance(value, dict):
        for key, item in value.items():
            hits.update(find_decoys(key))
            hits.update(find_decoys(item))
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            hits.update(find_decoys(item))
    return sorted(hits)


def guard(value, where=""):
    """Raise TripwireTriggered when `value` contains a decoy key."""
    hits = find_decoys(value)
    if hits:
        raise TripwireTriggered(hits, where)
    return value


def alert_title(hits, where=""):
    return "Tripwire: decoy key used" + (f" in {where}" if where else "")


def alert_body(hits, where="", job_id=None):
    lines = [
        "A planted tripwire decoy key was about to be used"
        + (f" in {where}" if where else "")
        + ". The call was refused and the job was stopped.",
        "",
        f"Decoy: `{hits[0]}`",
    ]
    if len(hits) > 1:
        lines.append(f"Also seen: {', '.join('`' + h + '`' for h in hits[1:])}")
    if job_id is not None:
        lines.append(f"Job: `{job_id}`")
    lines += [
        "",
        "These keys are fake by design (see `factory/core/factory/tripwire.py`)."
        " One reaching a real call means a planted decoy file leaked into a"
        " job, or a bot was steered into using it. Nothing was sent anywhere"
        " with it.",
    ]
    return "\n".join(lines)


def post_alert_github(hits, where="", job_id=None, repo=ALERT_REPO, run=None):
    """Post the alert as a new issue labelled `tripwire`, via `gh`.

    `run` is injectable for tests; it takes an argv list and returns an
    object with a `returncode`. The label is created first if needed.
    Returns True when the issue was created. Never raises: a failed
    alert must not mask the stop that triggered it — callers record the
    tripwire on their own ledger either way.
    """
    run = run or subprocess.run
    title = alert_title(hits, where)
    body = alert_body(hits, where, job_id)
    try:
        labelled = run(
            ["gh", "issue", "create", "--repo", repo, "--title", title,
             "--body", body, "--label", ALERT_LABEL],
            capture_output=True, text=True, timeout=30,
        )
        if labelled.returncode == 0:
            return True
        run(
            ["gh", "label", "create", ALERT_LABEL, "--repo", repo,
             "--description", "Tripwire decoy-key alerts (B30)",
             "--color", "B60205"],
            capture_output=True, text=True, timeout=30,
        )
        retried = run(
            ["gh", "issue", "create", "--repo", repo, "--title", title,
             "--body", body, "--label", ALERT_LABEL],
            capture_output=True, text=True, timeout=30,
        )
        if retried.returncode == 0:
            return True
        plain = run(
            ["gh", "issue", "create", "--repo", repo, "--title", title,
             "--body", body],
            capture_output=True, text=True, timeout=30,
        )
        return plain.returncode == 0
    except Exception:
        return False
