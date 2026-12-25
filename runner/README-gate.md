> **Installed 25 Dec 2026** as `.github/workflows/auto-merge-gate.yml`. Micah: "I don't want that rule". The owner sign-off below is replaced: an approved bot branch (`.github/approved-bots.txt`), the required `Tests` check passing on GitHub Actions for the newest commit, and the branch not behind `main` let the gate merge. Control files (`.github/`, `runner/`, `AGENTS.md`, `TASK.md`, `opencode.json`, `phone/phone_runner.py`, `bot-access*`, names with secret/token/auth) always wait for Micah; there is no `MERGE_TOKEN` route any more.

# Auto-merge gate, in plain words

This gate merges a pull request by itself when it is safe. It runs from the
default branch (`main`) and reads GitHub's records. It never checks out or runs
the pull request's code.

## What it merges

An open pull request into `main` is merged only when **all** of these are true:

- It is not a draft.
- It has none of these labels: `hold`, `do-not-merge`, `do not merge`.
- There is no open issue whose title starts with `STOP`, and no file named
  `STOP` on `main`.
- It comes from this repository, not a fork, and GitHub says it can merge
  cleanly.
- Every check and commit status on its newest commit has finished, and none
  failed or was cancelled. A pull request with no checks at all is allowed.
- You signed off: a comment on the pull request, posted after its newest
  commit, from the repository owner's account, containing exactly
  `Ready to merge.`
- Claude did not write it. A pull request whose body contains
  `Generated with [Claude Code]` always waits for your tap.

After each merge the gate posts:

> Merged by the auto-merge gate. Undo: open this pull request and tap Revert.

## What it never merges

- A draft or a held pull request.
- A pull request from a fork.
- A pull request with a pending, failed or cancelled check.
- A pull request without your sign-off after its newest commit.
- A pull request written by Claude Code.
- A pull request that changes files under `.github/workflows/` unless the
  `MERGE_TOKEN` secret is set. That secret must be a token with the workflows
  permission. When it is set, the gate uses it only for that merge. When it is
  not set, the gate skips the pull request and comments once:
  "Needs Micah's tap: it changes the control files."

## How to stop it

Either one stops all merges:

- Open an issue titled `STOP` (the title just needs to start with STOP).
- Add the label `hold` to the pull request.

It also stops when a file named `STOP` exists on `main`.

To let it merge again, close the STOP issue, remove the `hold` label, or remove
the STOP file.

## Running it by hand

Open **Actions → Auto-merge gate → Run workflow**. Choose `dry_run = yes` to
see what it would merge without changing anything. The default is `no`.

## What Micah may need to add later

Only if you want the gate to merge changes to control files
(`.github/workflows/`) on its own: add a repository secret named `MERGE_TOKEN`
that is a token with the workflows permission.

- Opencode-:
  https://github.com/someonee12345678-hue/Opencode-/settings/secrets/actions/new
- workflows:
  https://github.com/someonee12345678-hue/workflows/settings/secrets/actions/new

Until then, those pull requests wait for your tap, as they should.
