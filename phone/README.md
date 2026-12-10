# The phone runner

This is a small program for your phone. It runs in Termux, asks GitHub for work every few minutes, and does the jobs on a fixed list. A `shell` job can run a command, but only for an account on the phone's allowlist, only in the private `workflows` repository, and only while shell is switched on in the Folder Agent app.

## What it does

- It watches `someonee12345678-hue/workflows` for open issues labelled `phone-job`. Other jobs must be opened by you; a `shell` job may be opened by an account on the phone's allowlist.
- The first line of the issue must be `JOB: <type>`, followed by `KEY: value` lines.
- It does one job at a time, then comments the result and closes the issue.
- The job types are `sync`, `test`, `status`, `merge`, `apply`, `bridge-build`, `bridge-update`, `omniroute-update`, `omniroute-telemetry`, `mission-update`, `harvest` and `shell`. Anything else gets the comment `unknown job type` and is closed.
- `sync` with `REPO` clones that repository into `~/repos/<name>`, or pulls it if it is already there.
- `test` with `REPO` syncs first, then runs that repository's fixed test command. For `apccs` and `uclrcde` that is `python3 tools/run_all_tests.py`. For `Opencode-` that is `python3 -m unittest discover -s research/library/tests && python3 phone/crush/test_install_text.py && python3 -m unittest discover -s phone/harvest/tests && python3 phone/test_phone_runner.py`. That command is fixed: nothing written in the issue changes it. The comment is 40 lines or fewer.
- `status` takes no other fields. It comments whether the DeepSeek bridge worker is running (a process whose command line holds `deepseek-github-bridge/bridge.py`), the short commit of `~/repos/Opencode-`, of `origin/main` (what GitHub has, from the sweep's fetch) and of the running runner's own code, the last `runner update` line from `~/phone-runner.log` (or `Runner updates: none yet`), the `oc-queue` queue with each item's position, number and title, the last dispatch (or `Last dispatch: none yet`), the auto-merges from the last 24 hours (number, title and time), the worker's heartbeat (its age, `failure_streak` and last OK time, read from `bridge-status.json` in the worker's `--input` folder, which is `~/storage/shared/code_requests` by default), the watchdog's last restart and its reason, whether shell jobs are on or off with the allowed accounts (from `bot-access.json`), the last 20 lines of `~/bridge.log` and the last 5 lines of `~/phone-shell-audit.log`. When the queue is long it lists the first 5 and `and N more` and shortens the bridge-log tail to 10 lines, so the shell-audit tail still shows. Apart from the heartbeat fields, it reads only `~/bridge.log`, `~/phone-shell-audit.log`, `bot-access.json` and the auto-merge state, and it redacts anything that looks like a secret: `ghp_…`, `gho_…`, `ghs_…`, `github_pat_…`, `nvapi-…`, `sk-…`, `Bearer …`, `token=…` and `key=…` values, and any run of 32 or more letters, digits, `_` or `-`. IP addresses become `[ip]`. It never prints environment variables, `auth.json`, or any file other than those. The comment is 40 lines or fewer.
- `merge` with `REPO` and `PR` merges that one pull request if every merge rule passes.
- `apply` with `REPO`, `PATCH`, `BRANCH` and `TITLE` delivers a patch that OpenCode wrote in `Opencode-` to one of `apccs`, `uclrcde`, `workflows` or `deepseek-phone-bridge`. It reads the patch from `Opencode-` `origin/main`, creates `phone/<BRANCH>` from the target's `origin/main`, applies and commits the patch, runs the target's tests when it has a fixed test command, pushes only that new branch and opens a normal pull request. It then comments the pull request link on the job issue and closes it.
- `bridge-build` takes no other fields. It opens one issue in `deepseek-phone-bridge` titled exactly `[Build-APK]` with body exactly `PHONE-BRIDGE-BUILD-APK/1`, and refuses if an open `[Build-APK]` issue already exists. It then comments the new issue's link on the job issue and closes it.
- `harvest` takes an optional `LIMIT: <n>` (default 5, at most 300). It makes the newest checkout of `Opencode-` and runs `phone/harvest/harvest.py --limit <n> --force`, for an on-demand test during the day. It comments the harvest summary. The night run itself needs no issue: see The night harvest below.
- `bridge-update` takes no other fields, except `BUILD: yes` to build the APK as well. It pulls the bridge worker checkout in `~/deepseek-github-bridge` (a checkout of `someonee12345678-hue/deepseek-phone-bridge`) and restarts the worker, so the next Folder Agent APK build uses the new code instead of the commit the worker started on. It refuses if that checkout has a change to a tracked file (an untracked file is not a change to the bridge code), if its `origin` is not `someonee12345678-hue/deepseek-phone-bridge`, or if `origin/main` is not a fast-forward of the checkout. It then finds the running worker (a process whose command line holds `deepseek-github-bridge/bridge.py`, read from `/proc` the same way `status` reads it), stops it with `SIGTERM` and, if it is still alive after 10 seconds, with `SIGKILL`, and starts it again with exactly the same arguments, detached, with its output appended to `~/bridge.log`. If no worker was running, it starts it with the fixed command `python ~/deepseek-github-bridge/bridge.py --repo someonee12345678-hue/deepseek-phone-bridge --owner someonee12345678-hue --enable-apk-build`. It comments the old and the new short commit, the new pid with its age and the commit the worker started on. With `BUILD: yes` it then opens the same `[Build-APK]` request as `bridge-build`.
- The bridge watchdog runs on every poll (about every 2 minutes). It finds the worker the same way `status` and `bridge-update` do and reads its heartbeat. It starts the worker with the fixed command if none is running. It restarts the worker the same way `bridge-update` does, without a `git pull`, when the heartbeat is more than 10 minutes old, when the heartbeat's `pid` is not a running process, or when `failure_streak` is 3 or more and the last OK was more than 10 minutes ago while the runner's own GitHub call in that poll succeeded. A running worker with no heartbeat file is left alone (an older worker does not write one). It restarts at most once every 10 minutes. After 3 restarts within an hour it stops and writes one line to `~/phone-runner.log` and `~/bridge.log`. Every restart is logged with the local time and the reason in both logs. The STOP file and a STOP issue pause the watchdog too.
- `mission-update` takes no fields. It installs or fast-forwards `~/repos/apccs` and starts Mission Control if the server is down or its commit changed. It reports the commit change, PID and configured loopback URL. `status` includes Mission Control, and the watchdog restarts it after a crash. The job works with the Termux shell toggle off.
- When `~/repos/Opencode-/phone/phone_runner.py` differs from the code the runner started with and no job is running, the runner first checks the new code: it runs `python3 -m py_compile phone/phone_runner.py` and then `python3 phone/test_phone_runner.py` from the checkout, each with a 120 second timeout. Only when both pass does it log the change and re-execute itself, so a merged runner change takes effect without you restarting it. This only happens when the runner was started from that checkout. If the new code fails either check, the runner keeps running the old code, writes one line to `~/phone-runner.log` (`runner update skipped: new code failed its check at <commit>`), and never tries that same file again: it remembers the file's hash in `~/phone-runner-watchdog.json`.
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

## The queue

This part runs before the card lane, so Claude's queued work starts as soon as a run finishes.

- Open issues in `Opencode-` labelled `oc-queue` are the queue. The label only counts when your account added it: the runner reads the issue's `labeled` events and ignores a label added by anyone else, with one log line.
- Order comes from the number on a `Queue position: N` line in the issue body. Without that line, the issue number is the position.
- On each sweep, when no `opencode.yml` run is `in_progress` or `queued`, it takes the first item, comments `/oc Do what this issue says, following AGENTS.md. One pull request.`, removes `oc-queue`, adds `oc-started`, and logs one line.
- **Reviews go first.** Each sweep checks open pull requests before the queue. If a sweep starts an auto-merge review, the queue waits for the next free slot (`queue: waiting because a review started in this sweep`), so finished work is reviewed and merged before new work starts.
- **Runner updates are checked twice (9 Dec 2026).** A new `phone_runner.py` must compile and pass its tests before the runner switches to it. A failed check now runs once more before the file is skipped, because a skipped file is never checked again and one flaky test run had kept #276 from loading.
- **Urgent queue items (9 Dec 2026).** An item with `Queue position: 0` is urgent: at the start of a sweep, when nothing else is running and the daily limit allows, it is dispatched before any review. Everything else still waits for reviews.
- **Review lanes and retries (9 Dec 2026).** Reviews run on NVIDIA or Zen, never Groq: Groq's free tier allows 8,000 tokens a minute and one OpenCode request is about 9,300. A review run that ends without a verdict (free-lane limits, timeouts) is asked for again 90 minutes after it finished, on the other review lane when there is one, at most 3 times per commit. After that the pull request gets an `AUTO-MERGE HANDOFF` comment and waits for Micah.
- The card lane opens no batch while the queue has an item, so the queue always goes first.
- STOP stops dispatch. There are at most 12 dispatches a day; the count and the last dispatch are kept in `~/phone-runner-queue.json`.
- `JOB: status` lists the queue and the last dispatch.

## The auto-merge path

This part is only for `Opencode-` pull requests whose branch starts with `opencode/issue`. It lets them merge without your `Ready to merge.` comment, but only when all of these are true:

- The body does not contain `Generated with [Claude Code]`. Claude's work always waits for you.
- It changes no control file: `.github/workflows/`, `runner/`, `AGENTS.md`, `TASK.md`, `opencode.json`, `phone/phone_runner.py`, `bot-access*`, `JOB: shell` code, or any file whose name contains `secret`, `token` or `auth`.
- A `PR tests` check or status succeeded on its newest commit. Every other reported check must also be green, but a passing check from some other workflow is not enough, so a bot's own claim is never enough.
- A trusted `REVIEW VERDICT: PASS` was posted after the sweep's own `AUTO-MERGE REVIEW REQUEST` for that commit. A verdict is trusted only when it is by `github-actions[bot]` and links an Actions run whose `auto-merge-review-<request comment id>` job succeeded; any other `REVIEW VERDICT` comment is ignored and logged with its author.
- The lanes come from sources the verdict cannot rewrite. The sweep pins the author lane in its own `AUTO-MERGE LANE RECORD` comment, taken from `Author lane:` in the body the first time it sees the pull request. The review lane comes from the sweep's `AUTO-MERGE REVIEW REQUEST` comment. Both must be `nvidia`, `groq` or `zen`, and they must differ. A verdict comment never supplies either lane.
- It is not a draft, has no `hold` / `do-not-merge` label, has no STOP issue or file, is not from a fork, and merges cleanly.

The review is independent and read-only. When CI is green and no review exists yet, and no `opencode.yml` run is `in_progress` or `queued`, the sweep posts one `AUTO-MERGE REVIEW REQUEST` `/oc` comment naming a review lane that differs from the author's lane. The review run uses exactly that lane, gets `contents: read` with no persisted credentials so it cannot push, reads the issue and the diff, runs the tests, checks each numbered requirement (one line each: met / not met), and records both lanes. It then links its own Actions run in the request and the verdict, which is how the sweep ties the verdict to the run it started.

On `REVIEW VERDICT: FAIL` the sweep posts one fix round (`/oc` with the reviewer's list). A second FAIL posts one line to you instead. At most 8 pull requests are auto-merged a day. After each one it comments what merged, both lanes and `To undo: tap Revert on this PR` with a link, and appends one line to `~/phone-merge-log.txt`. If a pull request changes a control file, it comments once `Needs Micah's merge: it changes a control file.` and leaves it for you; your `Ready to merge.` comment still works.

## The card lane

This part is only for `Opencode-` pull requests, the abstract-card batches.

- A pull request that changes only files under `research/library/cards/` plus `research/library/status.csv` is a card pull request. The runner checks out that pull request's branch in `~/repos/Opencode-`, runs `research/library/tools/check_cards.py`, and goes back to `main` in a `finally`.
- If the check passes, it comments `Card check passed (check_cards.py).` and merges. It does not need a `Ready to merge.` comment and does not wait for Claude or ChatGPT. STOP, a `hold` label, a dirty merge state, a failed check and a fork still stop it.
- If the check fails, it comments the failure lines once and leaves the pull request alone.
- After a card pull request merges, it starts the next batch. It closes the finished auto issue, opens a new issue titled `Library: abstract cards, batch auto-<date>-<n> (25 papers)`, copies the body from `research/library/CARD_BATCH_TASK.md`, and comments the `/oc` job.
- It never opens a card batch while another OpenCode run is going. Before it opens one it asks GitHub for the `opencode.yml` runs of `Opencode-` that are `in_progress` or `queued`. If there is one, it skips the batch, logs that it did, and tries again on the next sweep, so a card batch and a build job never spend the same key at the same time.
- The chain keeps going only while these limits hold: one auto card issue open at a time, at most 40 auto batches a day, `next_batch.py 25 --tier abstract` still prints papers, and STOP is not set.
- The lane also restarts by itself. After a sweep merges a `harvest/` pull request it starts the next batch and logs `card lane: restarted after harvest`. On any sweep where no auto card issue is open and `next_batch.py 25 --tier abstract` still prints papers, it starts one and logs `card lane: restarted, <n> unread waiting`. Both use the same guards, so a full lane or a running OpenCode job still pauses it.
- If an auto card issue has no pull request after 90 minutes, the runner posts the `/oc` job once more asking for 12 papers. If that also has no pull request after another 90 minutes, it comments `Card lane stalled` and waits for a person to close that issue.

## The night harvest

This part runs by itself, once a night, so the card lane always has work. It is a toolbox tool, not a legal-engine feature.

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
