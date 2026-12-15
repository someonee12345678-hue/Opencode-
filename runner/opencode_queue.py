#!/usr/bin/env python3
"""Instant research queue: start the next oc-queue item as soon as a slot frees.

Staged with runner/opencode-queue.yml (apccs #418). Claude moves the workflow
into .github/workflows/ in a reviewed pull request (AGENTS.md rule 6); this
script stays in runner/ and the workflow runs it from there.

Selection is NOT copied here. The phone runner already decides the order
(oc-priority first, then oldest / queue position, skipping hold-legal,
waiting-lane inside its retry spacing, and muse-lane, and only for issues
where the Owner added oc-queue), so this script imports
PhoneRunner.list_queued_jobs from phone/phone_runner.py and uses its result
as-is. What this script adds is the part the phone loop was too slow for:
counting in-flight opencode runs, filling every free slot up to
MAX_QUEUE_IN_FLIGHT, and claiming each issue with oc-started before
commenting, so this workflow and the phone runner cannot start the same
issue twice.

The start comment must come from a personal token, not GITHUB_TOKEN:
events made with GITHUB_TOKEN do not start other workflows, and the
opencode workflow only starts for a comment by the Owner. secrets.OPENCODE
is the OpenCode API key (opencode.yml passes it as OPENCODE_API_KEY), not a
GitHub token, so this uses secrets.QUEUE_TOKEN instead.
"""

import json
import os
import subprocess
import sys
import tempfile

OWNER = "someonee12345678-hue"
REPO = "Opencode-"
WORKFLOW_FILE = "opencode.yml"
QUEUE_LABEL = "oc-queue"
STARTED_LABEL = "oc-started"
WAITING_LABEL = "waiting-lane"
MUSE_LANE_LABEL = "muse-lane"

MISSING_TOKEN_MESSAGE = (
    "Owner: add QUEUE_TOKEN at "
    "https://github.com/someonee12345678-hue/Opencode-/settings/secrets/actions/new "
    "(a fine-grained token with Issues: read and write on Opencode-)"
)


class QueueError(RuntimeError):
    pass


class GhClient:
    """GitHub calls through the gh CLI; GH_TOKEN in the environment is the
    personal QUEUE_TOKEN, so comments and labels are the Owner's.

    Counting Actions runs is the one call QUEUE_TOKEN cannot make (it is an
    Issues-only fine-grained token), so that call uses the workflow's own
    GITHUB_TOKEN, which the workflow grants actions: read."""

    def __init__(self, run=None, actions_token=None):
        self._run = run or self._subprocess_run
        self._actions_token = actions_token

    @staticmethod
    def _subprocess_run(args, env=None):
        return subprocess.run(
            ["gh"] + list(args),
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )

    def _gh(self, args, env=None):
        result = self._run(args, env=env) if env else self._run(args)
        if result.returncode != 0:
            # Never echo the token; gh errors do not contain it, but keep the
            # message to the first line either way.
            message = (result.stderr or result.stdout or "").strip().splitlines()
            raise QueueError(message[0] if message else "gh command failed")
        return result.stdout or ""

    def count_opencode_in_flight(self):
        env = None
        if self._actions_token:
            env = dict(os.environ, GH_TOKEN=self._actions_token)
        total = 0
        for status in ("queued", "in_progress"):
            output = self._gh(
                [
                    "api",
                    f"repos/{OWNER}/{REPO}/actions/workflows/{WORKFLOW_FILE}"
                    f"/runs?status={status}&per_page=1",
                ],
                env=env,
            )
            total += int(json.loads(output).get("total_count") or 0)
        return total

    def issue_labels(self, number):
        output = self._gh(
            [
                "api",
                f"repos/{OWNER}/{REPO}/issues/{number}/labels?per_page=100",
                "--paginate",
                "--jq",
                ".[].name",
            ]
        )
        return {line.strip().lower() for line in output.splitlines() if line.strip()}

    def claim(self, number, retry=False):
        args = [
            "issue",
            "edit",
            str(number),
            "--repo",
            f"{OWNER}/{REPO}",
            "--add-label",
            STARTED_LABEL,
        ]
        if not retry:
            # Taking oc-queue off in the same edit is what stops the phone
            # runner (which lists oc-queue issues) starting it too.
            args += ["--remove-label", QUEUE_LABEL]
        self._gh(args)

    def comment(self, number, body):
        self._gh(
            [
                "issue",
                "comment",
                str(number),
                "--repo",
                f"{OWNER}/{REPO}",
                "--body",
                body,
            ]
        )


def _skip_reason(item, labels):
    """Why this queued item must not start now, or None to start it.

    The labels are re-read immediately before claiming: they may have
    changed since list_queued_jobs ran (the phone runner, or the Owner,
    may have got there first)."""
    if STARTED_LABEL in labels:
        return f"{STARTED_LABEL} is already there (the lock)"
    if any(label.startswith("hold-") for label in labels):
        return "a hold-* label is on it"
    if MUSE_LANE_LABEL in labels:
        return f"{MUSE_LANE_LABEL} is on it"
    if "retry_prompt" in item:
        # A waiting-lane retry whose spacing has passed; list_queued_jobs
        # only returns it then, with the original prompt to repost.
        return None
    if WAITING_LABEL in labels:
        return f"{WAITING_LABEL} is on it (inside its retry spacing)"
    if QUEUE_LABEL not in labels:
        return f"{QUEUE_LABEL} is no longer on it"
    return None


def dispatch(client, queued, in_flight, max_in_flight, start_prompt, log=print):
    """Start queued items until MAX_QUEUE_IN_FLIGHT opencode runs are going.

    `queued` is PhoneRunner.list_queued_jobs() output, already in dispatch
    order (oc-priority first). Returns the issue numbers started."""
    slots = max_in_flight - in_flight
    if slots <= 0:
        log(
            f"queue: {in_flight} opencode run(s) in flight, "
            f"limit is {max_in_flight}; starting none"
        )
        return []
    started = []
    for item in queued:
        if len(started) >= slots:
            break
        number = int(item["number"])
        labels = client.issue_labels(number)
        reason = _skip_reason(item, labels)
        if reason:
            log(f"queue: skipping #{number}: {reason}")
            continue
        retry = "retry_prompt" in item
        # Claim first, comment second: oc-started (and oc-queue coming off)
        # is the lock both this workflow and the phone runner respect.
        client.claim(number, retry=retry)
        if STARTED_LABEL not in client.issue_labels(number):
            raise QueueError(
                f"queue: #{number} was claimed but {STARTED_LABEL} "
                "is not on it; not commenting"
            )
        client.comment(number, item["retry_prompt"] if retry else start_prompt)
        started.append(number)
        log(f"queue: started #{number} ({item.get('title', '')})")
    if not started:
        log("queue: nothing eligible to start")
    return started


def _phone_selection():
    """Import the phone runner's selection; do not copy it."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    phone_dir = os.path.join(repo_root, "phone")
    if phone_dir not in sys.path:
        sys.path.insert(0, phone_dir)
    import phone_runner

    runner = phone_runner.PhoneRunner(
        home=tempfile.mkdtemp(prefix="opencode-queue-"),
        own_commit="opencode-queue",
    )
    return (
        runner.list_queued_jobs(),
        phone_runner.MAX_QUEUE_IN_FLIGHT,
        phone_runner.QUEUE_PROMPT,
    )


def main(env=None, client=None, selection=None, log=print):
    env = os.environ if env is None else env
    if not (env.get("QUEUE_TOKEN") or "").strip():
        # End with the Owner instruction, and fail the run so the missing
        # token is visible instead of the queue silently never starting.
        summary = env.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as handle:
                handle.write(MISSING_TOKEN_MESSAGE + "\n")
        log(MISSING_TOKEN_MESSAGE)
        return 1
    client = client or GhClient(actions_token=env.get("GITHUB_TOKEN"))
    queued, max_in_flight, start_prompt = (selection or _phone_selection)()
    in_flight = client.count_opencode_in_flight()
    dispatch(client, queued, in_flight, max_in_flight, start_prompt, log=log)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except QueueError as error:
        print(f"queue: {error}", file=sys.stderr)
        sys.exit(1)
