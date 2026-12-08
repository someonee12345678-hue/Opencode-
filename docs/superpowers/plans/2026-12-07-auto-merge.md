# Auto-merge for Opencode- Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Let Opencode- pull requests from `opencode/issue*` branches merge themselves after CI passes and an independent second-bot review says PASS, while every control file still waits for Micah.

**Architecture:** Add a second merge path to `PhoneRunner.sweep` in `phone/phone_runner.py`. The new path runs only for `Opencode-` `opencode/issue*` PRs without the Claude marker. It checks protected paths, real CI checks, an independent review comment with `REVIEW VERDICT: PASS`, lane independence, a daily cap, and records visibility. Existing card, harvest and Micah-Ready paths are untouched. Add `runner/pr-tests.yml` and `runner/opencode.yml` for CI and a review lane; Claude moves them into `.github/workflows/`.

**Tech Stack:** Python 3 stdlib, `gh` CLI calls mocked in tests, GitHub Actions YAML.

**Spec:** GitHub issue "Auto-merge: OpenCode PRs merge after CI + independent second-bot review (control files still to Micah)" plus follow-up comments 9 and 10.

## Global Constraints

- Only `Opencode-`, branch prefix `opencode/issue`, no `Generated with [Claude Code]`.
- Protected: `.github/workflows/`, `runner/`, `AGENTS.md`, `TASK.md`, `opencode.json`, `phone/phone_runner.py`, `bot-access*`, `JOB: shell` code, any basename containing `secret`, `token` or `auth`.
- CI must be actual checks on the newest commit (no empty check rollup).
- Review comment must be newer than the newest commit, contain `REVIEW VERDICT: PASS`, and have `Author lane:` different from `Review lane:`.
- One fix round after FAIL, then hand to Micah. At most 8 auto-merges per day.
- Card and harvest paths unchanged. No `git commit`.

## Tasks

### Task 1: Auto-merge rules, review gate, visibility (TDD)

**Files:** `phone/phone_runner.py`, `phone/test_phone_runner.py`

Add constants, `_is_protected_path`, lane parsing, auto-merge common checks, review detection, review request, fix/handoff, daily cap state, merge comment and log, and sweep integration. Tests in a new `AutoMergeTest` class cover every bullet in the issue's test list.

### Task 2: Queue owner-label uses the latest labeled event (TDD)

**Files:** `phone/phone_runner.py`, `phone/test_phone_runner.py`

`_queue_label_added_by_owner` pages all events (`--paginate --slurp`) and only counts when the most recent `oc-queue` `labeled` event came from the owner. Add tests for latest-wins and pagination.

### Task 3: Status fits in 40 lines (TDD)

**Files:** `phone/phone_runner.py`, `phone/test_phone_runner.py`

Trim the queue listing to 5 plus `and N more` and the bridge log tail to 10 only when the full status would exceed 40 lines, so the shell-audit tail always shows. Add the 10-item queue test.

### Task 4: Workflows and docs

**Files:** `runner/pr-tests.yml`, `runner/opencode.yml`, `AGENTS.md`, `phone/README.md`

`runner/pr-tests.yml` runs the repo test command on `pull_request`. `runner/opencode.yml` forces a requested review lane. Update rule 1 and the README's merge/status/queue sections.

### Task 5: Verify

Run `python3 phone/test_phone_runner.py` and the full `OPENCODE_TEST_SCRIPT`.
