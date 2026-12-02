# The phone runner

This is a small program for your phone. It runs in Termux, asks GitHub for work every few minutes, and does only the jobs on a fixed list. It never runs commands written in an issue.

## What it does

- It watches `someonee12345678-hue/workflows` for open issues labelled `phone-job` and opened by you.
- The first line of the issue must be `JOB: <type>`, followed by `KEY: value` lines.
- It does one job at a time, then comments the result and closes the issue.
- The job types are `sync`, `test` and `merge`. Anything else gets the comment `unknown job type` and is closed.
- `sync` with `REPO` clones that repository into `~/repos/<name>`, or pulls it if it is already there.
- `test` with `REPO` syncs first, then runs that repository's fixed test command. For `apccs` and `uclrcde` that is `python3 tools/run_all_tests.py`. The comment is 40 lines or fewer.
- `merge` with `REPO` and `PR` merges that one pull request if every merge rule passes.
- Every 30 minutes it also checks every open pull request in `apccs`, `uclrcde`, `workflows`, `Opencode-` and `deepseek-phone-bridge`, and merges each one that passes the merge rules.
- It only ever touches those five repositories.

## Install it

Paste this one line into Termux:

```
gh repo clone someonee12345678-hue/Opencode- ~/repos/Opencode- && bash ~/repos/Opencode-/phone/install.sh
```

If you already cloned it, run `bash ~/repos/Opencode-/phone/install.sh` instead. The installer asks for nothing else. It checks that `gh` is signed in, makes `~/repos`, and starts the runner in the background with the screen wake lock on. Its log is `~/phone-runner.log`.

## Stop it

Use any one of these three:

1. `touch ~/STOP-phone-runner`
2. Open an issue in `someonee12345678-hue/workflows` titled `STOP`.
3. `pkill -f phone_runner.py`

To start it again after stopping, run the install line again. If you used the STOP file, delete it first: `rm ~/STOP-phone-runner`. If you used a STOP issue, close that issue.

## What it will never do

- It will never run a command written in an issue. It only reads `JOB`, `REPO` and `PR`.
- It will never touch a repository outside the five named above.
- It will never print or log a token.
- It will never merge a pull request unless every merge rule passes.
- It will never merge a pull request from a fork, with a `hold` label, with unfinished or failed checks, or without your `Ready to merge.` comment.
- It will never approve its own work. Claude-written pull requests also need an independent Codex or OpenCode review.
- It will never run two copies at once. A lock file stops that.
