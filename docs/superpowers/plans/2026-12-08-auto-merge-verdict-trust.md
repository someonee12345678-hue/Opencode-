# Auto-merge verdict trust Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the auto-merge gate trust only a review verdict that came from the second-bot review run the runner itself started, take both lanes from sources a verdict cannot rewrite, and require the `PR tests` workflow to have passed.

**Architecture:** `phone/phone_runner.py` keeps the auto-merge gate. Three new pieces make it trustworthy: the runner pins the author lane in a comment it posts itself, the runner takes the review lane from its own review request, and a verdict is only read when it is posted by `github-actions[bot]` after that request and links an Actions run whose review job carries the request comment's id. `runner/opencode.yml` splits the workflow into a writing `author` job and a read-only `review` job, names the review job after the request comment, records `Author lane:` in the pull request body, and puts the run link in the review request so the reviewer can repeat it.

**Tech Stack:** Python 3 standard library, `gh` CLI calls faked in tests, GitHub Actions YAML.

**Spec:** GitHub issue #263 "SECURITY: auto-merge trusts any 'REVIEW VERDICT: PASS' comment", which applies the "Exact fixes" list from the review comment on pull request #228.

## Global Constraints

- The auto-merge path stays in `phone/phone_runner.py`; the workflow version goes to `runner/opencode.yml` and Micah moves it into `.github/workflows/`.
- A verdict counts only when: its author is `github-actions[bot]`, it was posted after the runner's own `AUTO-MERGE REVIEW REQUEST` comment for the current head, and it links an Actions run of this repository whose jobs include a successful job named `auto-merge-review-<request comment id>`.
- The author lane comes from the runner's own `AUTO-MERGE LANE RECORD` comment (written from the pull request body the first time the runner sees the pull request). The review lane comes from the runner's own request comment. A verdict comment never supplies either lane.
- Both lanes must be in `nvidia`, `groq`, `zen`, and they must differ.
- The auto-merge gate needs a successful `PR tests` check or status on the newest commit. The card lane, the harvest lane and Micah's `Ready to merge.` path keep today's check rule.
- Every ignored verdict comment logs one line naming who posted it.
- Review-lane workflow runs get `contents: read` and no persisted write credentials.
- Card and harvest paths keep their existing behaviour. No `git commit`.

## Review Focus

- A verdict from the authoring run, or from a stranger, or with no runner request before it: never merges.
- A verdict whose author lane equals the review lane: never merges, even when every other rule passes.
- A pull request where only some other check passed and `PR tests` did not: never merges.
- A harvest pull request with no checks at all: still merges through the harvest lane.
- A review request posted by somebody other than the runner: never counts as the runner's request, and never unlocks a verdict.

---

### Task 1: The CI gate must be the test workflow

**Files:**
- Modify: `phone/phone_runner.py:1580-1595` (`_checks_pass`), `phone/phone_runner.py:2810` (`check_merge_rules`)
- Test: `phone/test_phone_runner.py` (`AutoMergeTest`)

**Interfaces:**
- Produces: `PhoneRunner._all_checks_pass(pr) -> (bool, str)` (today's rule: every reported check is green), `PhoneRunner._pr_tests_pass(pr) -> (bool, str)` (a successful `PR tests` check or status), `PhoneRunner._checks_pass(pr) -> (bool, str)` (both).

- [ ] **Step 1: Write the failing tests** — in `AutoMergeTest`, a pull request whose `statusCheckRollup` holds only `{"__typename": "CheckRun", "name": "tests", "status": "COMPLETED", "conclusion": "SUCCESS"}` must not merge, and the runner must log a reason naming `PR tests`; the same pull request with `{"__typename": "StatusContext", "context": "PR tests", "state": "SUCCESS"}` added must merge.
- [ ] **Step 2: Run the tests and watch them fail** — `python3 phone/test_phone_runner.py AutoMergeTest` — the first test fails because the pull request merges.
- [ ] **Step 3: Implement** — rename today's body to `_all_checks_pass`, add `_pr_tests_pass` (a check matches when its `name`, `context` or `workflowName` is `PR tests`, case-insensitively, and it is successful), make `_checks_pass` call both, call `_checks_pass` from `_auto_merge_common_checks` and `_all_checks_pass` from `check_merge_rules`.
- [ ] **Step 4: Run the tests and watch them pass** — `python3 phone/test_phone_runner.py` — all green.
- [ ] **Step 5: Commit** — skipped: AGENTS.md leaves the commit to Micah.

### Task 2: Lanes come from the runner, not from the verdict

**Files:**
- Modify: `phone/phone_runner.py` (`_author_lane`, `_lane_value`, `_review_prompt`, `_start_auto_merge_review`, `process_auto_merge_pull_request`, new `_lane_record`, new `_runner_requests`)
- Test: `phone/test_phone_runner.py` (`AutoMergeTest`)

**Interfaces:**
- Produces: `PhoneRunner._lane_record(pr) -> str` (the `Author lane:` in the runner's own `AUTO-MERGE LANE RECORD` comment), `PhoneRunner._runner_requests(pr, newest=None) -> list[tuple[datetime, dict]]` (the runner's own `AUTO-MERGE REVIEW REQUEST` comments, oldest first), `PhoneRunner._author_lane(repo, number, pr) -> str` (records the body lane in a runner comment on first sight and returns it).

- [ ] **Step 1: Write the failing tests** — a verdict comment that claims `Author lane: groq` while the pull request body says `Author lane: nvidia` must still merge with the recorded author lane `nvidia` and the review lane `groq`; a pull request whose body says `Author lane: nvidia` and whose request says `Review lane: nvidia` must not merge; a verdict comment that claims a different review lane must not change the review lane the runner chose.
- [ ] **Step 2: Run the tests and watch them fail** — `python3 phone/test_phone_runner.py AutoMergeTest`.
- [ ] **Step 3: Implement** — `_lane_record` reads only comments authored by `someonee12345678-hue` that carry `AUTO-MERGE LANE RECORD`; `_author_lane` prefers that record, falls back to the pull request body only while no runner request exists, and posts `AUTO-MERGE LANE RECORD` + `Author lane: <lane>` once; `_runner_requests` accepts only `someonee12345678-hue` comments carrying `AUTO-MERGE REVIEW REQUEST`; `process_auto_merge_pull_request` reads the review lane from the request comment and never from the verdict.
- [ ] **Step 4: Run the tests and watch them pass** — `python3 phone/test_phone_runner.py`.
- [ ] **Step 5: Commit** — skipped: AGENTS.md leaves the commit to Micah.

### Task 3: A verdict must come from the runner's own review run

**Files:**
- Modify: `phone/phone_runner.py` (`_auto_merge_review`, new `_verdict_in`, new `_comment_author`, new `_comment_number`, new `_run_link_run_id`, new `_review_run_matches`)
- Test: `phone/test_phone_runner.py` (`AutoMergeTest`)

**Interfaces:**
- Produces: `PhoneRunner._auto_merge_review(repo, number, pr, newest, request) -> dict | None` (the one trusted verdict, with `verdict`, `body` and `run_id`), `PhoneRunner._review_run_matches(repo, run_id, request_id, verdict_at) -> bool`.

- [ ] **Step 1: Write the failing tests** — the trusted flow (a request comment, then a bot comment saying `REVIEW VERDICT: PASS` that links `https://github.com/someonee12345678-hue/Opencode-/actions/runs/48123456789`, with a fake run whose jobs hold `{"name": "auto-merge-review-<request id>", "conclusion": "success"}`) merges; the same verdict posted before the request does not merge; the same verdict posted by `some-stranger` does not merge and the log names `some-stranger`; the same verdict with no request at all does not merge; a verdict linking a run whose jobs hold no matching job does not merge.
- [ ] **Step 2: Run the tests and watch them fail** — `python3 phone/test_phone_runner.py AutoMergeTest`.
- [ ] **Step 3: Implement** — read the verdict from the newest comment that carries one; ignore and log every comment that fails a rule (wrong author, no request before it, no run link, run not the runner's review run, verdict outside the run's window); accept the newest comment that passes every rule.
- [ ] **Step 4: Run the tests and watch them pass** — `python3 phone/test_phone_runner.py`.
- [ ] **Step 5: Commit** — skipped: AGENTS.md leaves the commit to Micah.

### Task 4: The harvest lane keeps working, and the docs say so

**Files:**
- Modify: `phone/test_phone_runner.py` (`HarvestLaneTest`)
- Modify: `phone/README.md` (the auto-merge section)

**Interfaces:**
- Consumes: the gates from Tasks 1-3.

- [ ] **Step 1: Write the failing test** — a harvest pull request with no checks and a stranger's `REVIEW VERDICT: PASS` comment still merges through the harvest lane and is never merged by the auto-merge path.
- [ ] **Step 2: Run the test and watch it fail or pass** — `python3 phone/test_phone_runner.py HarvestLaneTest`.
- [ ] **Step 3: Implement** — fix the harvest path if the new gates touched it, and rewrite the `phone/README.md` auto-merge section to describe the trusted verdict, the two lane sources, the `PR tests` requirement and the read-only review run.
- [ ] **Step 4: Run every test** — `python3 phone/test_phone_runner.py`, `python3 -m unittest discover -s research/library/tests`, `python3 phone/crush/test_install_text.py`, `python3 -m unittest discover -s phone/harvest/tests`.
- [ ] **Step 5: Commit** — skipped: AGENTS.md leaves the commit to Micah.

### Task 5: The review workflow cannot push and names its run

**Files:**
- Modify: `runner/opencode.yml`

**Interfaces:**
- Consumes: the request comment id and the review lane the runner writes.

- [ ] **Step 1: Write the workflow** — split the job into `author` (`contents: write`, checkout with `persist-credentials: true`) and `review` (`contents: read`, `pull-requests: write`, `issues: write`, checkout with `persist-credentials: false`, job name `auto-merge-review-${{ github.event.comment.id }}`); the review job runs only the lane named in `Review lane:`; the author job appends `Author lane: <lane>` to the pull request body; the review job appends its own run link to the request comment and to the verdict comment; keep the `PR tests` start step in the author job.
- [ ] **Step 2: Check the YAML parses** — `python3 -c "import yaml,sys; yaml.safe_load(open('runner/opencode.yml'))"`.
- [ ] **Step 3: Run every test** — the four commands from Task 4.
- [ ] **Step 4: Commit** — skipped: AGENTS.md leaves the commit to Micah.
