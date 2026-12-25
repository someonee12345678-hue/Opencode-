# The phone runner

This is a small program for your phone. It runs in Termux, asks GitHub for work every few minutes, and does the jobs on a fixed list. A `shell` job can run a command, but only for an account on the phone's allowlist, only in the private `workflows` repository, and only while shell is switched on in the Folder Agent app.

## Phone node for night jobs

The separate `phone/node` worker uses a configured private issue bridge; it
does not change or control the phone runner. Configure Termux:API, Git, Aider,
a trusted local OpenAI-compatible model, httpx and Trafilatura on the phone.
For example, install `httpx==0.29.0` and `trafilatura==2.4.0` in the worker's
Python environment and `aider-chat==0.86.2` in a separate environment. Review
compatibility with the phone before relying on an overnight run.

Create a private JSON configuration outside the checkout with these fields:

```json
{
  "state_dir": "/path/to/private/phone-state",
  "environment_file": "/path/to/private/environment.json",
  "night_start": "23:00",
  "night_end": "07:00",
  "model_id": "local-model",
  "heartbeat_key_env": "PHONE_HEARTBEAT_KEY",
  "bridge": {
    "repo": "OWNER/PRIVATE_REPO",
    "owner": "OWNER",
    "token_env": "PHONE_BRIDGE_CREDENTIAL",
    "state_dir": "/path/to/private/phone-bridge-state",
    "heartbeat_issue": 1
  },
  "coding": {
    "repos": {"project": "/path/to/allowlisted/checkout"},
    "work_root": "/path/to/private/work",
    "aider": "/path/to/aider",
    "model": "openai/local-model",
    "api_base": "http://localhost:8000/v1",
    "timeout": 600,
    "memory_mb": 2048
  },
  "sites": {"example.org": {"delay_s": 3}}
}
```

Replace all placeholders. Each state/work directory must be private and
persistent; the work directory must already exist with mode 0700. The issue
for heartbeat comments must already exist, be owner-authored and reside in
the configured private bridge. Provide the bridge credential and the same
independently generated heartbeat signing key to phone and panel through
their environments, never in the configuration file. For scheduled starts,
put only the named environment variables and their values in the separate
private `environment_file` JSON object, outside the checkout, owned by the
phone user and mode 0600. The installer checks this file and the scheduled
worker reads it directly. The signing key must be at least 32 bytes. If the
local model needs a credential, set `coding.api_key_env` to
the name of its environment variable. The model endpoint is restricted to
localhost. Only allowlist repositories and sites that are safe for this job.

From the checkout, run `python -m phone.node.night_jobs --config
/path/to/private/config.json install` once. Android's persisted Termux job
then starts the gate periodically when charging and on an unmetered network.
The scheduler job ID defaults to 41; set `scheduler_job_id` to an unused
positive integer if another Termux job already uses it.
The worker also checks Wi-Fi, battery temperature and charge, and the local
night window; it holds a wake lock only while running. Keep Termux and its
API companion installed and permitted to run in the background. Hardware and
Android scheduling behavior still require an on-device check.

The panel-side service must poll the bridge and use the same heartbeat key;
see `panel/adapters/README.md`. Only public inline jobs are accepted. A code
payload specifies `repo` (the configured alias), `prompt`, and `files` (an
explicit list). Aider runs on an isolated snapshot and returns a bounded patch
for human review; it does not push, merge, or open a pull request. A scrape
payload specifies `url`; the worker obeys its site's robots rules and rate
limit and stops on a bot check. Each scrape runs in a supervised subprocess
with a two-minute default limit (`scrape_timeout`, at most 300 seconds).
Use it through the worker, not by calling the scraper module directly. Never
add a site without checking its terms.
On an interrupted or ambiguous operation, the result marker and durable
local state are reconciled before any further action; uncertain work needs
review rather than a blind retry.

The worker persists each signed heartbeat before sending it, and retries the
same sequence and signature after a restart or connection failure. While one
is pending, newer readings wait; this bounds the heartbeat backlog. Finished
results are stored under the job's idempotency key and replayed independently
of the pending-job listing. A matching remote result is acknowledged without
reposting. A different or conflicting remote result is retained locally and
reported as `result_conflict` for owner review, not overwritten or re-executed.
The existing bridge can leave an ambiguous publication blocked even after
connectivity returns; inspect the private bridge and state before any manual
recovery. Do not remove pending state merely to force a retry. These files can
contain job output, so keep the state directory private and persistent.
This is not end-to-end idempotency-key delivery: the job UUID identifies the
local result record, while bridge publication uses its issue identity; the
heartbeat uses its signed node/sequence and the bridge's heartbeat issue.
Neither write sends a receiver-enforced idempotency key. A failure after the
bridge records its intent but before a remote write can leave replay blocked
even when nothing was published. Automatic recovery from that ambiguity
requires a receiver/bridge protocol that supports idempotent writes.

## What it does

- It watches `someonee12345678-hue/workflows` for open issues labelled `phone-job`. Other jobs must be opened by you; a `shell` job may be opened by an account on the phone's allowlist.
- The first line of the issue must be `JOB: <type>`, followed by `KEY: value` lines.
- It does one job at a time, then comments the result and closes the issue.
- The job types are `sync`, `test`, `status`, `merge`, `apply`, `bridge-build`, `bridge-update`, `omniroute-update`, `omniroute-telemetry`, `mission-update`, `harvest` and `shell`. Anything else gets the comment `unknown job type` and is closed.
- `sync` with `REPO` clones that repository into `~/repos/<name>`, or pulls it if it is already there.
- `test` with `REPO` syncs first, then runs that repository's fixed test command. For `apccs` and `uclrcde` that is `python3 tools/run_all_tests.py`. For `Opencode-` that is `python3 -m unittest discover -s research/library/tests && python3 phone/crush/test_install_text.py && python3 -m unittest discover -s phone/harvest/tests && python3 phone/test_phone_runner.py`. That command is fixed: nothing written in the issue changes it. The comment is 40 lines or fewer.
- `status` takes no other fields. It comments whether the DeepSeek bridge worker is running (a process whose command line holds `deepseek-github-bridge/bridge.py`), the short commit of `~/repos/Opencode-`, of `origin/main` (what GitHub has, from the sweep's fetch) and of the running runner's own code, the last `runner update` line from `~/phone-runner.log` (or `Runner updates: none yet`), review failures and the auto-merges from the last 24 hours (number, title and time), the worker's heartbeat (its age, `failure_streak` and last OK time, read from `bridge-status.json` in the worker's `--input` folder, which is `~/storage/shared/code_requests` by default), the watchdog's last restart and its reason, whether shell jobs are on or off with the allowed accounts (from `bot-access.json`), the last 20 lines of `~/bridge.log` and the last 5 lines of `~/phone-shell-audit.log`. The runner shortens the bridge-log tail when space is tight. Apart from the heartbeat fields, it reads only `~/bridge.log`, `~/phone-shell-audit.log`, `bot-access.json` and the auto-merge state, and it redacts anything that looks like a secret: `ghp_…`, `gho_…`, `ghs_…`, `github_pat_…`, `nvapi-…`, `sk-…`, `Bearer …`, `token=…` and `key=…` values, and any run of 32 or more letters, digits, `_` or `-`. IP addresses become `[ip]`. It never prints environment variables, `auth.json`, or any file other than those. The comment is 40 lines or fewer.
- `merge` with `REPO` and `PR` merges that one pull request if every merge rule passes.
- `apply` with `REPO`, `PATCH`, `BRANCH` and `TITLE` delivers a patch that OpenCode wrote in `Opencode-` to one of `apccs`, `uclrcde`, `workflows` or `deepseek-phone-bridge`. It reads the patch from `Opencode-` `origin/main`, creates `phone/<BRANCH>` from the target's `origin/main`, applies and commits the patch, runs the target's tests when it has a fixed test command, pushes only that new branch and opens a normal pull request. It then comments the pull request link on the job issue and closes it.
- `bridge-build` takes no other fields. It opens one issue in `deepseek-phone-bridge` titled exactly `[Build-APK]` with body exactly `PHONE-BRIDGE-BUILD-APK/1`, and refuses if an open `[Build-APK]` issue already exists. It then comments the new issue's link on the job issue and closes it.
- `harvest` takes an optional `LIMIT: <n>` (default 5, at most 300). It makes the newest checkout of `Opencode-` and runs `phone/harvest/harvest.py --limit <n> --force`, for an on-demand test during the day. It comments the harvest summary. The night run itself needs no issue: see The night harvest below.
- `bridge-update` takes no other fields, except `BUILD: yes` to build the APK as well. It pulls the bridge worker checkout in `~/deepseek-github-bridge` (a checkout of `someonee12345678-hue/deepseek-phone-bridge`) and restarts the worker, so the next Folder Agent APK build uses the new code instead of the commit the worker started on. It refuses if that checkout has a change to a tracked file (an untracked file is not a change to the bridge code), if its `origin` is not `someonee12345678-hue/deepseek-phone-bridge`, or if `origin/main` is not a fast-forward of the checkout. It then finds the running worker (a process whose command line holds `deepseek-github-bridge/bridge.py`, read from `/proc` the same way `status` reads it), stops it with `SIGTERM` and, if it is still alive after 10 seconds, with `SIGKILL`, and starts it again with exactly the same arguments, detached, with its output appended to `~/bridge.log`. If no worker was running, it starts it with the fixed command `python ~/deepseek-github-bridge/bridge.py --repo someonee12345678-hue/deepseek-phone-bridge --owner someonee12345678-hue --enable-apk-build`. It comments the old and the new short commit, the new pid with its age and the commit the worker started on. With `BUILD: yes` it then opens the same `[Build-APK]` request as `bridge-build`.
- The bridge watchdog runs on every poll (about every 2 minutes). It finds the worker the same way `status` and `bridge-update` do and reads its heartbeat. It starts the worker with the fixed command if none is running. It restarts the worker the same way `bridge-update` does, without a `git pull`, when the heartbeat is more than 10 minutes old, when the heartbeat's `pid` is not a running process, or when `failure_streak` is 3 or more and the last OK was more than 10 minutes ago while the runner's own GitHub call in that poll succeeded. A running worker with no heartbeat file is left alone (an older worker does not write one). It restarts at most once every 10 minutes. After 3 restarts within an hour it stops and writes one line to `~/phone-runner.log` and `~/bridge.log`. Every restart is logged with the local time and the reason in both logs. The STOP file and a STOP issue pause the watchdog too.
- `mission-update` takes no fields. It installs or fast-forwards `~/repos/apccs` and starts Mission Control if the server is down or its commit changed. It reports the commit change, PID and configured loopback URL. `status` includes Mission Control, and the watchdog restarts it after a crash. The job works with the Termux shell toggle off.
- When `~/repos/Opencode-/phone/phone_runner.py` differs from the code the runner started with and no job is running, the runner first checks the new code: it runs `python3 -m py_compile phone/phone_runner.py` and then `python3 phone/test_phone_runner.py` from the checkout, each with a 120 second timeout. Only when both pass does it log the change and re-execute itself, so a merged runner change takes effect without you restarting it. This only happens when the runner was started from that checkout. If a check fails, the runner retries the checks once. If they fail again, the runner keeps running the old code, writes one line to `~/phone-runner.log` (`runner update skipped: new code failed its check at <commit>`), and never tries that same file again: it remembers the file's hash in `~/phone-runner-watchdog.json`.
- Every 30-minute sweep first pulls `~/repos/Opencode-`, so the runner picks up its own merged code without a job. If the pull fails (network, local changes, not fast-forward) it logs one line and carries on with the rest of the sweep.
- Every 30 minutes it also checks every open pull request in `apccs`, `uclrcde`, `workflows`, `Opencode-` and `deepseek-phone-bridge`, oldest first, and merges each one that passes the merge rules. A `harvest/` pull request in `Opencode-` is merged the same way after `phone/harvest/check_harvest.py` passes, without waiting for a `Ready to merge.` comment. An `opencode/issue*` pull request in `Opencode-` can also merge without that comment through the auto-merge path below. If GitHub reports a merge state of `UNKNOWN`, it waits 5 seconds and reads the pull request again, up to 3 times.
- It only ever touches those five repositories.

## The shell job

A `shell` job lets an account Micah allows run a command in Termux. Access is controlled on the phone and recorded, not by trusting a bot to behave.

- It is accepted only when the issue is in the private `someonee12345678-hue/workflows` repository, has the `phone-job` label, shell is switched on, and the issue author is on the allowlist. A shell job in the public `Opencode-` repository is always refused.
- The on/off switch and the allowlist are set in the Folder Agent app, which writes `bot-access.json` into the shared folder the bridge uses (`~/storage/shared/code_requests/`, or the worker's `--input` folder). For example: `{"schema":1,"shell_enabled":true,"allowed_authors":["someonee12345678-hue"],"updated_at":"…","updated_by":"Folder Agent app"}`. The runner reads it before every shell job. If the file is missing, shell is on and only the owner may use it. If it is unreadable or invalid JSON, shell is off (fail safe) and the runner writes one log line. If `allowed_authors` is missing, only the owner may use it. If `allowed_authors` is an empty list, only the owner may use it too: the way to switch shell off is `shell_enabled: false`, not an empty list.
- The body is `JOB: shell`, then optional `CWD` (default `~`), `TIMEOUT` (default 300 seconds, at most 1800), `BACKGROUND` (`yes` runs it detached with `nohup`), a required one-line `WHY` of at most 200 characters, and one fenced code block marked `sh` with the script. The script runs with `bash -lc`. A job with no `WHY` is refused, and the refusal is logged. Nothing may follow the code block, except exactly the two lines the tool Claude opens issues with adds after every body (`---` and `_Generated by [Claude Code](https://claude.ai/code)_`).
- The result comment has the exit code, the duration and the last 60 KB of output. The full output is in `~/phone-shell-logs/<issue>.log`. Before the result is posted or written to that log, the runner redacts GitHub tokens (`gh*_` and `github_pat_`), the values of environment variables whose names contain `KEY`, `TOKEN` or `SECRET`, IPv4 and IPv6 addresses, and email addresses. A token whose prefix ends a line and whose body starts on the next line is redacted too, so it cannot be put back together. The names of those environment variables and of `KEY`, `TOKEN` and `SECRET` values are matched whatever their case (`my_key=…`, `Api_Token: …`). A background command's output is redacted the same way before it reaches its log.
- The runner never writes through a symlink. `~/phone-shell-logs/<issue>.log`, `~/phone-shell-audit.log`, `bot-access-log.jsonl` and `~/phone-shell-background.json` are refused when the file or any folder above it is a symlink, and they are opened without following a symlink. A refused write leaves the file it pointed at untouched and writes one line to the runner's log. A shell job whose log path is a symlink is refused before it runs.
- Every job adds a line to `~/phone-shell-audit.log`: local time, issue, author, the script's SHA-256, the working directory, the exit code and the duration. `status` shows the last 5 lines.
- The runner also writes `bot-access-log.jsonl` in the same shared folder and keeps the last 1,000 lines. It records `granted` when a job starts (time, issue, author, why, cwd, script SHA-256 and the first 120 characters of the script, redacted), `finished` (time, issue, author, exit code and duration) and `refused` (time, issue, author and the reason: not allowed, shell off, no WHY, wrong repo, bad format or unsafe path). A background job records `granted` when it starts, and `finished` with the reason `stopped` when it is killed. The Folder Agent app shows these entries and can notify when a bot is granted access.
- It runs one shell job at a time, behind the other jobs. A foreground job that passes its timeout is killed together with its whole process group.
- `BACKGROUND: yes` starts the script detached with `nohup` and replies at once with the pid and the log path. The runner writes the pid and its process group to `~/phone-shell-background.json`. When STOP is set, when the runner exits, and when the app switches shell off, it kills every process group in that file with `SIGKILL` and clears the file, so no background job keeps running after the stop.
- `shell_enabled: false` turns off only shell jobs; they get the comment `shell is switched off in the Folder Agent app`, and any background job still running is killed. The STOP file and a STOP issue still stop everything. There is no `~/SHELL-OFF` file and no allowlist file in the home folder.

## Retired queue

The phone leaves `oc-queue` unused. It skips urgent and waiting jobs too. It no longer polls the disabled OpenCode workflow, replays old commands, changes queue labels or reports dispatches in `status`.

## The auto-merge path

This part is only for `Opencode-` pull requests whose branch starts with `opencode/issue`. It lets them merge without your `Ready to merge.` comment, but only when all of these are true:

- The body does not contain `Generated with [Claude Code]`. Claude's work always waits for you.
- It changes no control file: `.github/workflows/`, `runner/`, `AGENTS.md`, `TASK.md`, `opencode.json`, `phone/phone_runner.py`, `bot-access*`, `JOB: shell` code, or any file whose name contains `secret`, `token` or `auth`.
- A `PR tests` check or status succeeded on its newest commit. Every other reported check must also be green, but a passing check from some other workflow is not enough, so a bot's own claim is never enough.
- It is ready for review, comes from this repository and merges cleanly. STOP and the hold labels still block it.
- Work that needs review requires an independent pass for the current commit. The existing notes-only exception checks the complete file list, including both sides of renames. Card and harvest pull requests have separate checks.

### Who reviews a bot pull request

The runner records the first known `Author lane:` in an owner comment headed `AUTO-MERGE LANE RECORD`. A missing or unknown author blocks automatic review. The runner skips the author when it chooses a reviewer. Codex connector reviews and owner-posted ChatGPT and Muse reviews are separate lanes.

1. When CI passes, the phone posts an `AUTO-MERGE REVIEW REQUEST` with `@codex review`. Only the ChatGPT Codex connector's `codex-review-state:v1` summary counts. Its `code_review` must be completed for the full current commit SHA. A boolean `has_unresolved_findings` of `false` passes and `true` fails. The phone checks the edit time because the connector can update a previous summary in place.
2. If Codex is unavailable, asks for an environment or returns no valid verdict within three hours, the phone adds `for-chatgpt` and posts a ChatGPT review request. Codex-authored changes start here. ChatGPT-authored changes skip this step.
3. If ChatGPT's request fails, the reviewer declines or its three-hour deadline passes, the phone replaces `for-chatgpt` with `for-muse` and requests Muse. Muse gets its own three-hour deadline. If Muse is unavailable or also times out, or no independent reviewer remains, the phone posts one `AUTO-MERGE HANDOFF` mentioning Micah.

Between the regular 30-minute sweeps, the phone checks pending reviews on each poll (normally every two minutes). These checks can request a backup or post a handoff. Merging still requires the full sweep and its checks. Requests and verdicts from retired lanes cannot authorize a merge.

For ChatGPT or Muse, post the answer through the owner account within the latest request's window. GitHub can verify the account only. Include the request comment's numeric ID, the full commit SHA, the lane (`chatgpt` or `muse`) and exactly one verdict in a comment or submitted review.

```text
Review request: <id>
Review head: <sha>
Review lane: chatgpt
REVIEW VERDICT: PASS
```

For `REVIEW VERDICT: FAIL`, include the findings. A failed review gives Codex or ChatGPT one fix round; Muse never fixes. Both Codex and ChatGPT tasks use the `for-chatgpt` inbox. The comment identifies the fixer. The runner excludes both the original author and the fixer from the next review. A second failure or three hours without a fix goes to Micah.

The runner merges at most eight pull requests a day on this path. It checks that the reviewed commit is still current at merge time, posts both lanes and a Revert link, and records the merge in `~/phone-merge-log.txt`. Control files still need Micah's merge.

## The card lane

**Automatic card batches are on by default.** Set `PHONE_CARD_BATCHES=0` in the runner's environment to turn them off. No phone action is needed for the default.

Each sweep checks for an existing paper or abstract card job. An open batch blocks another even after a writer claims it. This covers manual jobs such as [#536](https://github.com/someonee12345678-hue/Opencode-/issues/536) and [#541](https://github.com/someonee12345678-hue/Opencode-/issues/541), including jobs whose routing label was replaced by a taken label.

After the nightly harvest succeeds or the phone merges that night's harvest branch, the phone reads `research/library/status.csv` from the synced checkout. When the lane is free and any rows have tier `unread`, it opens one `for-chatgpt` issue covering **all** of them in one draft pull request. It checks closed issues and saves the date after a successful creation, so an early close or a restart cannot start a second batch that Vancouver day. A failed creation can retry on the next sweep. STOP still pauses the lane.

An assignee, taken label, owner or Codex reply, or linked pull request shows someone has taken the batch. On the first sweep after 24 hours without pickup, the phone posts one `PAPER CARD HANDOFF` mentioning Micah. This check runs even if the next harvest has yet to succeed.

The runner checks incoming card pull requests even when automatic batches are off.

- A pull request that changes only files under `research/library/cards/` plus `research/library/status.csv` is a card pull request. The runner checks out that pull request's branch in `~/repos/Opencode-`, runs `research/library/tools/check_cards.py`, and goes back to `main` in a `finally`.
- If the check passes, it comments `Card check passed (check_cards.py).` and merges. It does not need a `Ready to merge.` comment and does not wait for Claude or ChatGPT. STOP, a `hold` label, a dirty merge state, a failed check and a fork still stop it.
- If the check fails, it comments the failure lines once and leaves the pull request alone.

## Other jobs

`tools/muse_feeder.py` routes queued research, builds, apccs handoffs and new research-map bundles to `for-chatgpt` first. An explicit failure or three working hours without pickup or a result triggers a notice to Micah on the feeder ledger. A Muse review with no pickup also gets one notice after three working hours, unless the phone has already handed it off. The feeder counts working hours from 09:00 to 22:00 in Vancouver. The job stays visible in the inbox and the ledger records the handoff to Micah. Only explicitly queued checker jobs start on DeepSeek. The old ledger name and usage records are retained for compatibility. The phone handles card deadlines separately.

## The night harvest

The research library harvest runs once a night, even when automatic card batches are off.

- Between 01:00 and 06:00 America/Vancouver, at most once per night, the runner starts `phone/harvest/harvest.py` in `~/repos/Opencode-` if the STOP file is not there. A failed run is not marked done, so the next poll in the same night tries again.
- It finds new papers through free APIs only: arXiv (at most one request every 3 seconds), OpenAlex (polite pool), Semantic Scholar (no key needed; the optional `S2_API_KEY` on the phone is used if set) and the Hugging Face daily papers board.
- `HARVEST_MAILTO`, if set on the phone, is the contact address for OpenAlex's polite pool. It is read from the environment only; no email address, key or token is ever written into this repository.
- It fetches metadata only. Nothing downloads a PDF. It never bulk-fetches SSRN, CanLII or CORE, and it never touches Google Scholar.
- Filtering uses no AI: the date window, the library's seven topics (the same rules as `research/arxiv/recon.py`), and de-duplication by arXiv ID, DOI and title hash. A seen ledger in `research/arxiv/2026/seen_ids.txt` stops the same paper being processed twice.
- At most 300 new papers and 50 MB are allowed per night. A checkpoint in `~/.harvest/checkpoint.json` lets a cut-off run carry on where it stopped.
- If Termux:API is installed, the summary records battery percent, charging and Wi-Fi, and the run stops when the battery is under 30% and not charging. Without Termux:API it runs anyway and says `battery/network unknown`.
- If the `phone/llm` server is already running on 127.0.0.1:8099, the shortlist gets a suggested topic from it. If it is not running, or it answers slowly or badly, the suggestions are skipped and the harvest carries on.
- New rows are appended to `research/arxiv/2026/index.csv` and `research/library/status.csv` (tier `unread`), with the seen ledger, on a branch `harvest/<date>`. It opens one draft pull request per night whose body is the morning summary: counts by source and topic, skipped, errors and the guard readings.
- The 30-minute sweep merges that pull request after `phone/harvest/check_harvest.py` passes. The check only allows appended rows, valid columns, new IDs, tier `unread`, unchanged existing rows and the grown seen ledger.

## Install it

Paste this one line into Termux:

```
gh repo clone someonee12345678-hue/Opencode- ~/repos/Opencode- && bash ~/repos/Opencode-/phone/install.sh
```

If you already cloned it, run `bash ~/repos/Opencode-/phone/install.sh` instead. The installer asks for nothing else. It checks that `gh` is signed in, makes `~/repos`, and starts the runner in the background with the screen wake lock on. Its log is `~/phone-runner.log`.

A merged change to `phone/phone_runner.py` now reaches the phone by itself: the runner re-executes after the checkout updates. To load any other change (for example `install.sh`), stop the old copy first (see Stop it), then update the checkout and run the installer again:

```
git -C ~/repos/Opencode- pull --ff-only && bash ~/repos/Opencode-/phone/install.sh
```

If `~/repos/Opencode-` is missing, paste the install line above instead.

## Share a ChatGPT answer back

ChatGPT's answers to wake jobs come back by sharing: in the ChatGPT app, share the answer's text to Termux. One install line sets up the two Termux hooks that receive it:

```
bash ~/repos/Opencode-/phone/chatgpt_share/install.sh
```

The installer checks that `python`, `gh` and `termux-api` are installed and that `gh` is signed in, copies the receiver to `~/.local/share/chatgpt-share/`, and installs `~/bin/termux-file-editor` and `~/bin/termux-url-opener` hooks that hand off to it. A hook that was already there is never overwritten: it is moved to `~/bin/.<name>.before-chatgpt-share` and the new hook chains to it. The installer is safe to run twice. When an answer's text is shared, the receiver takes the issue from the answer's result marker (or from the current `.wake/job.json` on `chatgpt/wake`, adding a marker), checks the issue — open, opened by you, labelled `chatgpt-job`, never labelled `legal` — and posts the answer as one comment on it through your existing `gh` sign-in. A shared link is never fetched; a notification asks you to share the text instead. Every share gets one notification with the outcome and one line in `~/.local/state/chatgpt-share/log`.

## Stop it

Use any one of these three:

1. `touch ~/STOP-phone-runner`
2. Open an issue in `someonee12345678-hue/workflows` titled `STOP`.
3. `pkill -f phone_runner.py`

To start it again after stopping, run the install line again. If you used the STOP file, delete it first: `rm ~/STOP-phone-runner`. If you used a STOP issue, close that issue.

## What it will never do

- It will never run a `shell` command unless the issue is in the private `workflows` repository, has the `phone-job` label, shell is switched on in the Folder Agent app and the author is on the phone's allowlist. Every other job still reads only `JOB`, `REPO`, `PR`, `PATCH`, `BRANCH`, `TITLE`, `LIMIT` and `BUILD`.
- It will never accept a shell job from the public `Opencode-` repository.
- It will never touch a repository outside the five named above.
- It will never apply a patch to `Opencode-`, from anything other than a committed `patches/*.patch` on `Opencode-` `origin/main`, or from a patch that touches `.github/`, a path outside the repository, or a symlink.
- It will never push `main`, force-push, or push anything except a new `phone/<BRANCH>` branch or the night harvest's `harvest/<date>` branch.
- It will never print or log a token in a shell result, the audit log or the access log.
- It will never write a shell log, the audit log, the access log or the background job file through a symlink, and it will never leave a background shell job running after STOP, after the runner exits or after the app switches shell off.
- The night harvest will never write an email address, key or token into the repository, download a PDF, or fetch SSRN, CanLII, CORE or Google Scholar.
- It will never print environment variables, `auth.json`, or any file other than `~/bridge.log`, `~/phone-shell-audit.log`, `bot-access.json` and the heartbeat fields named above.
- The bridge watchdog will never run `git pull`; only a `bridge-update` job updates the bridge checkout.
- It will never merge a pull request unless every merge rule for its path passes.
- It will never merge a pull request from a fork, with a `hold` label, with unfinished or failed checks, or without your `Ready to merge.` comment, except through the auto-merge path above. That path still needs real CI and an independent `REVIEW VERDICT: PASS` from a different lane, and it never touches a control file.
- It will never re-execute runner code that does not compile or does not pass its own tests.
- It will never approve its own work. Claude-written pull requests always wait for you, and an auto-merged pull request needs an independent review from a different lane.
- It will never run two copies at once. A lock file stops that.

## OmniRoute

`JOB: omniroute-update` installs the pinned OmniRoute npm release using Termux packages and starts a loopback-only headless service. It runs without root or the shell-job toggle. The runner keeps the service alive after the first update. The service log contains the last 300 runner lifecycle events and is readable only by the phone user. See the [Termux install guide](https://github.com/cheaper-inference/OmniRoute/blob/main/docs/guides/TERMUX_GUIDE.md).

OmniRoute's dashboard returns 404 in headless mode. To connect accounts on the phone, pause the runner with its STOP file, stop the managed OmniRoute process using the first field of `~/.omniroute-runner/omniroute.pid`, and start `OMNIROUTE_SERVER_HOST=localhost omniroute serve --no-open` in Termux. Open `http://localhost:20128/dashboard` on the phone. Connect NVIDIA, Groq, SambaNova, OpenCode Zen, and Codex OAuth there. Leave any provider marked `tos: avoid` and all browser-scraping providers disabled. End the dashboard session with Ctrl-C and remove the STOP file to resume headless service. The runner and the dashboard use OmniRoute's same default data directory. See the [headless guide](https://github.com/cheaper-inference/OmniRoute/blob/v3.8.55/docs/guides/HEADLESS.md).

Point phone-local bot clients at the update result's origin with `/v1` appended. Choose a model or fallback combo in OmniRoute. Each bot needs its own client configuration. A hosted GitHub runner's loopback endpoint belongs to that runner, so hosted bots need a separately arranged connection to the phone. When a supported phone llama-server is serving a loopback TCP endpoint, the runner attempts to register it as the credential-free `phone-local` provider. Its requests have no upstream provider charge.

`JOB: status` includes readiness and quota counts. `JOB: omniroute-telemetry` publishes immediately. The watchdog attempts publication at 15-minute intervals while the service is running and the phone runner is active. The first successful publish creates **OmniRoute telemetry (auto)** in Opencode-. Later publishes edit its marked JSON comment. The public snapshot includes configured provider types from the approved set, one row per type. If several connections report different levels for one provider, the snapshot shows the most constrained known level. A null quota reading shows as `unknown`.
