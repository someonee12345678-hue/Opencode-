# Phone runner

This lets bots ask for work on Micah's phone without using Codex. The phone
cannot be reached from outside, so it asks GitHub for work. A small Python
script runs in Termux, checks every few minutes, and only does jobs from a
fixed list. It never runs commands written in an issue.

## Install once

Paste this one line into Termux:

```
mkdir -p ~/repos && (gh repo clone someonee12345678-hue/Opencode- ~/repos/Opencode- 2>/dev/null || git -C ~/repos/Opencode- pull --ff-only) && bash ~/repos/Opencode-/phone/install.sh
```

The installer adds Python, git, the GitHub CLI and Termux:API if they are
missing, checks that `gh auth status` works, makes `~/repos`, and starts the
runner in the background with a wake lock. It logs to `~/phone-runner.log`.

If `~/.termux/boot` exists, it also adds a start-at-boot script there.

## Jobs

Jobs are open issues in `someonee12345678-hue/workflows` with the label
`phone-job`, opened by `someonee12345678-hue`. The first line is
`JOB: <type>`, then `KEY: value` lines. Other issues are ignored.

- `JOB: sync` with `REPO:` clones the repository into `~/repos/<name>`, or
  pulls it if it is already there.
- `JOB: test` with `REPO:` syncs it, then runs its fixed test command. The
  result is a summary of 40 lines or fewer.
- `JOB: merge` with `REPO:` and `PR:` merges that one pull request if it passes
  every merge rule.

Anything else gets the comment `unknown job type`. After each job the runner
comments the result and closes the issue.

Every 30 minutes it also checks every open pull request in `apccs`, `uclrcde`,
`workflows`, `Opencode-` and `deepseek-phone-bridge`. It merges each one that
passes all of the rules below.

## Merge rules

1. No open issue titled `STOP...` in that repository or in `workflows`, and no
   `~/STOP-phone-runner` file.
2. No label `hold`, `do-not-merge` or `do not merge`.
3. Every check and status on the newest commit has finished, and none failed
   or was cancelled.
4. It merges cleanly and comes from the same repository, not a fork.
5. It has a comment by `someonee12345678-hue`, newer than the newest commit,
   containing `Ready to merge.`
6. If the body says `Generated with [Claude Code]`, an independent bot must
   also have reviewed it since the newest commit: `chatgpt-codex-connector`
   saying `Didn't find any major issues`, or a `github-actions` comment from
   OpenCode containing `APPROVED`. No AI approves its own work.
7. If it is a draft and rules 1-6 pass, the runner marks it ready, then merges.

Merges use `gh pr merge --merge`. The pull request gets this comment:

> Merged by Micah's phone runner. Undo: open this pull request and tap Revert.

## Stop it

Any one of these works:

- `touch ~/STOP-phone-runner`
- Open an issue in `someonee12345678-hue/workflows` titled `STOP`
- `pkill -f phone_runner.py`

Remove the stop file or close the STOP issue to let it work again. After
`pkill`, paste the install line again to start it.

## What it will never do

- It will never run a command written in an issue.
- It will never touch a repository outside the five listed above.
- It will never merge a pull request that fails any merge rule.
- It will never let an AI approve its own work.
- It will never mark a draft ready unless rules 1-6 already pass.
- It will never print, echo or log a token.
- It will never run two copies at once.
