# The auto-merge gate, in plain words

This gate is a small piece of software, not an AI. It reads GitHub's records
and merges an open pull request into `main` by itself when the pull request is
safe under Micah's rules. It never checks out or runs the pull request's code.

## What it merges

It merges a pull request only when all of these are true:

- It isn't a draft, and it has none of the labels `hold`, `do-not-merge` or
  `do not merge`.
- There's no open issue whose title starts with `STOP`, and there's no file
  named `STOP` on `main`.
- It comes from this repository, not a fork, and GitHub says it is mergeable
  and clean.
- Every check and commit status on its newest commit has finished, and none
  failed or was cancelled. A pull request with no checks at all is allowed.
- Micah signed off: the repository owner posted a comment on the pull request
  after its newest commit containing the exact text `Ready to merge.`
- Claude didn't write it. If the pull request body contains
  `Generated with [Claude Code]`, it waits for Micah's tap instead.
- If it changes files under `.github/workflows/`, Micah must add a secret named
  `MERGE_TOKEN` (a token with the workflows permission). Without that secret
  the gate skips it once and says so in a comment.

After each merge it comments on the pull request:

> Merged by the auto-merge gate. Undo: open this pull request and tap Revert.

## What it never merges

It never merges a draft, a held pull request, a fork, a pull request with
unfinished or failed checks, a pull request without Micah's sign-off, or one
written by Claude. When a STOP issue or a STOP file is present, it merges
nothing at all. It never checks out or runs pull request code, and it never
prints a token.

## How to stop it

- Open an issue titled `STOP` (the title must start with `STOP`). The gate
  merges nothing while that issue is open.
- Or add the label `hold` to one pull request. The labels `do-not-merge` and
  `do not merge` work the same way.
- You can also put a file named `STOP` on `main`.

Remove the STOP issue or the label when you want it to start again.

## Running it by hand

Run the **Auto-merge gate** workflow from the Actions page. Set `dry_run` to
`yes` to see what it would merge without changing anything.

## When it runs

- When someone comments on a pull request with `Ready to merge.`
- When a check suite finishes.
- Every six hours, for a sweep.
- When started by hand.
