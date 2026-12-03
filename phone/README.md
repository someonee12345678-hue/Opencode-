# The phone runner

This is a small program for your phone. It runs in Termux, asks GitHub for work every few minutes, and does only the jobs on a fixed list. It never runs commands written in an issue.

## What it does

- It watches `someonee12345678-hue/workflows` for open issues labelled `phone-job` and opened by you.
- The first line of the issue must be `JOB: <type>`, followed by `KEY: value` lines.
- It does one job at a time, then comments the result and closes the issue.
- The job types are `sync`, `test`, `merge`, `apply` and `bridge-build`. Anything else gets the comment `unknown job type` and is closed.
- `sync` with `REPO` clones that repository into `~/repos/<name>`, or pulls it if it is already there.
- `test` with `REPO` syncs first, then runs that repository's fixed test command. For `apccs` and `uclrcde` that is `python3 tools/run_all_tests.py`. The comment is 40 lines or fewer.
- `merge` with `REPO` and `PR` merges that one pull request if every merge rule passes.
- `apply` with `REPO`, `PATCH`, `BRANCH` and `TITLE` delivers a patch that OpenCode wrote in `Opencode-` to one of `apccs`, `uclrcde`, `workflows` or `deepseek-phone-bridge`. It reads the patch from `Opencode-` `origin/main`, creates `phone/<BRANCH>` from the target's `origin/main`, applies and commits the patch, runs the target's tests when it has a fixed test command, pushes only that new branch and opens a normal pull request. It then comments the pull request link on the job issue and closes it.
- `bridge-build` takes no other fields. It opens one issue in `deepseek-phone-bridge` titled exactly `[Build-APK]` with body exactly `PHONE-BRIDGE-BUILD-APK/1`, and refuses if an open `[Build-APK]` issue already exists. It then comments the new issue's link on the job issue and closes it.
- Every 30 minutes it also checks every open pull request in `apccs`, `uclrcde`, `workflows`, `Opencode-` and `deepseek-phone-bridge`, oldest first, and merges each one that passes the merge rules. If GitHub reports a merge state of `UNKNOWN`, it waits 5 seconds and reads the pull request again, up to 3 times.
- It only ever touches those five repositories.

## Install it

Paste this one line into Termux:

```
gh repo clone someonee12345678-hue/Opencode- ~/repos/Opencode- && bash ~/repos/Opencode-/phone/install.sh
```

If you already cloned it, run `bash ~/repos/Opencode-/phone/install.sh` instead. The installer asks for nothing else. It checks that `gh` is signed in, makes `~/repos`, and starts the runner in the background with the screen wake lock on. Its log is `~/phone-runner.log`.

To load a new version on the phone, stop the old copy first (see Stop it), then update the checkout and run the installer again:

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

- It will never run a command written in an issue. It only reads `JOB`, `REPO`, `PR`, `PATCH`, `BRANCH` and `TITLE`.
- It will never touch a repository outside the five named above.
- It will never apply a patch to `Opencode-`, from anything other than a committed `patches/*.patch` on `Opencode-` `origin/main`, or from a patch that touches `.github/`, a path outside the repository, or a symlink.
- It will never push `main`, force-push, or push anything except the new `phone/<BRANCH>` branch.
- It will never print or log a token.
- It will never merge a pull request unless every merge rule passes.
- It will never merge a pull request from a fork, with a `hold` label, with unfinished or failed checks, or without your `Ready to merge.` comment.
- It will never approve its own work. Claude-written pull requests also need an independent Codex or OpenCode review.
- It will never run two copies at once. A lock file stops that.
