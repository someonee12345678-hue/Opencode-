# SOLUTIONS R18 — GitHub Actions failures, startup guardrails, workflow permissions, auto-revert, reliable schedules, and checkpoint-resume patterns

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-12** · ABOUT: mapping and solving the recurring GitHub Actions failures on Micah's free GitHub setup (`startup_failure`, 0-job runs, workflow permission rejections, auto-merge/revert gaps, late schedules, and time limit cutoffs).

This is **research batch R18** (research map #411, map rows **N2, N24, N25, N26, N29**). Inputs and rules: `gh issue view 327 --repo someonee12345678-hue/Opencode-` (repos pushed on or after 2026-01-01, licence gate, no paid picks, never invent a repo, public text only, one PR). This builds on Micah's 12 Dec note: *"It should be checking all the things out system requirements the problems we have and new requirements."*

**How this was checked.** Every repository below was opened through the GitHub REST API on **2026-12-12** (`https://api.github.com/repos/<owner>/<repo>`). `pushed_at`, stars, and licence are that day's values from the API. Official GitHub documentation (`docs.github.com`, GitHub Actions runner behaviors, security guidelines) was fetched and reviewed on **2026-12-12**. Every repo's API URL is in `REPO_LEDGER_2026-12.csv`. **Nothing was installed, run, or paid for.**

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL and ISC = `reuse code` allowed. GPL/AGPL = flag, **idea only**. No licence / `NOASSERTION` = **idea only**. CC lists = reference only. Repos pushed before 2026 are background only.

**One-line answer.** To eliminate GitHub Actions free-tier failures: (1) split PR checks into safe untrusted `pull_request` paths with path filters and concurrency groups rather than fragile `pull_request_target` guards; (2) use GitHub Apps or staged human reviews for `.github/workflows` updates rather than failing fine-grained tokens; (3) combine native `enable-pull-request-automerge` with an automatic revert test workflow; (4) trigger cron jobs reliably using `repository_dispatch` webhooks pushed from a trusted external source (or phone/Termux) alongside standard schedules; and (5) use artifact caching / incremental checkpointer patterns (`git commit` + upload artifact + restore on resume) to survive job time limits.

---

## Summary table

| # | Map Row | Requirement / Failure Mode | Best pick | Honest decision |
|---|---|---|---|---|
| R18-1 | N2 | `pull_request_target` startup failure & 0-job runs on bot PRs | `actions/github-script` + `int128/trigger-actions-bot` | **reuse code** / pattern |
| R18-2 | N24 | Bot changes to `.github/workflows`: token vs GitHub App vs staging | `github/gh-actions-lock` + `EndBug/add-and-commit` | **reuse code** |
| R18-3 | N25 | Safe auto-merge and automatic revert when main goes red | `peter-evans/enable-pull-request-automerge` + revert workflow | **reuse code** |
| R18-4 | N26 | Scheduled workflows starting late or never (7 AM run failure) | `silverstripe/gha-dispatch-ci` + external webhook trigger | **reuse code** / copy idea |
| R18-5 | N29 | Jobs cut off at time limit with results lost | Checkpoint-resume artifact pattern (`dawidd6/action-download-artifact`) | **reuse code** |

---

## R18-1 — `pull_request_target` startup failures and 0-job runs on bot PRs (apccs #392, #397)

### The Problem
On public repositories, using `pull_request_target` for automated bot PRs or review workflows frequently results in `startup_failure` or 0-job runs when GitHub refuses to run workflows from unverified fork PRs or blocks access to repository secrets for safety. Conversely, standard `pull_request` triggers lack write permissions and secrets access needed by bots, leading to broken builds or silent exits.

### Evidence & Community Standards
According to GitHub Actions security docs (checked **2026-12-12**), `pull_request_target` runs in the context of the base branch and has access to secrets and write tokens, but GitHub automatically cancels or flags runs if untrusted fork code is checked out without explicit commit SHA pinning. Furthermore, repository settings requiring approval for first-time contributors cause 0-job runs where the workflow triggers but enters a permanent queued/skipped state. Working open-source repos use strict separation: untrusted PRs run under standard `pull_request` with restricted privileges, while trusted bot actions are triggered via `workflow_run` or `repository_dispatch`.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [int128/trigger-actions-bot](https://github.com/int128/trigger-actions-bot) | Apache-2.0 | 2026-12-12 | 3 | Triggers workflows safely from PR events without risky `pull_request_target` permissions. | **meets** — isolates bot triggers. | GitHub Actions | Free | Young | **reuse code** |
| [actions/github-script](https://github.com/actions/github-script) | MIT | 2026-04-09 | 5,073 | Runs native JS snippets with scoped octokit client. | **meets** — safe API interactions in workflows. | GitHub Actions | Free | None | **reuse code** |

**Recommendation:** Remove `pull_request_target` from untrusted PR evaluation. Use standard `pull_request` with path filters (`paths: ["src/**"]`) and concurrency grouping (`concurrency: group: ${{ github.workflow }}-${{ github.ref }} cancel-in-progress: true`), and let trusted internal actions run on `push` or `workflow_run`.

---

## R18-2 — Bot modifications to `.github/workflows` files (apccs #400, #428)

### The Problem
When a bot attempts to commit or push updates to `.github/workflows/` files (e.g. auto-updating runner versions or action pins), standard GitHub Actions `GITHUB_TOKEN` pushes are explicitly blocked by GitHub security policies (even with `contents: write`), and fine-grained Personal Access Tokens (PATs) often lack the newly enforced "Workflows" permission, resulting in cryptic push rejection errors.

### Evidence & Community Standards
GitHub Docs (checked **2026-12-12**) explicitly state that actions running with `GITHUB_TOKEN` cannot modify files in `.github/workflows/` to prevent privilege escalation via workflow tampering. Fine-grained PATs require explicit scope selection for "Workflows: read and write". Working repos solve this by either: (a) authenticating via a registered GitHub App installation token which holds workflow permissions; or (b) staging workflow updates onto a separate branch or PR for human review rather than direct pushing to `main`.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [github/gh-actions-lock](https://github.com/github/gh-actions-lock) | MIT | 2026-12-10 | 437 | Locks and validates action dependencies and workflow integrity. | **meets** — workflow governance. | GitHub Actions | Free | None | **reuse code** |
| [EndBug/add-and-commit](https://github.com/EndBug/add-and-commit) | MIT | 2026-12-12 | 1,291 | Handles git commit and push with clear error surface reporting. | **meets** — robust git push automation. | GitHub Actions | Free | Token scopes needed | **reuse code** |

**Recommendation:** Never allow automated bots to push directly to `.github/workflows/` on protected branches using `GITHUB_TOKEN`. For workflow updates, use a GitHub App token with Workflow permissions or stage the changes in a pull request branch requiring human review. Capture push stderr explicitly in CI steps to surface exact permission errors rather than failing silently.

---

## R18-3 — Safe auto-merge and automatic revert when main goes red (apccs #396, #398)

### The Problem
Automated PR merges can introduce regressions that turn the `main` branch red. Without automatic revert capabilities and strict "test against newest main" checks, broken commits accumulate and block downstream bot workflows.

### Evidence & Community Standards
GitHub's native auto-merge (`peter-evans/enable-pull-request-automerge`) merges PRs as soon as required status checks pass. However, if a race condition allows a failing commit to merge or subsequent integration tests fail on `main`, working repos employ a post-merge monitoring workflow that automatically reverts the offending commit via `git revert` and opens an issue or PR, combined with `concurrency` guards that test PRs against the HEAD of `main`.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [peter-evans/enable-pull-request-automerge](https://github.com/peter-evans/enable-pull-request-automerge) | MIT | 2026-11-24 | 145 | Enables GitHub native auto-merge when checks pass. | **meets** — clean auto-merge integration. | GitHub Actions | Free | None | **reuse code** |
| [tjenkinson/gh-action-auto-merge-dependency-updates](https://github.com/tjenkinson/gh-action-auto-merge-dependency-updates) | MIT | 2026-12-01 | 20 | Scoped auto-merge for automated dependency and bot PRs. | **meets** — safe bot PR merging. | GitHub Actions | Free | None | **toolbox** |

**Recommendation:** Enable native PR auto-merge gated on mandatory test suites. Add a post-merge check on `main` that triggers an automatic revert script (`git revert -m 1 <commit>`) if CI fails within 15 minutes of a merge, notifying the owner.

---

## R18-4 — Scheduled workflows starting late or never (apccs schedule reliability)

### The Problem
GitHub Actions `on: schedule` cron triggers frequently experience significant delays (often hours) or are suspended entirely by GitHub when repositories have low user activity or when platform load spikes (such as the missed 7 AM run on 12 Dec).

### Evidence & Community Standards
GitHub Docs state that scheduled workflows are best-effort and can be delayed during peak loads or paused for inactive repositories. Production setups that require exact timing do not rely solely on GitHub's internal cron scheduler; instead, they trigger workflows externally via `repository_dispatch` or `workflow_dispatch` API calls invoked from a reliable external cron service (e.g., cron-job.org, GitHub-hosted pingers, or Termux tasker scripts running on Micah's phone).

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [silverstripe/gha-dispatch-ci](https://github.com/silverstripe/gha-dispatch-ci) | BSD-3-Clause | 2026-12-11 | 0 | Triggers GitHub Actions workflows via repository dispatch webhooks. | **meets** — reliable external dispatching. | Webhook / API | Free | None | **reuse code** |

**Recommendation:** Supplement standard `on: schedule` triggers with `on: repository_dispatch` endpoints. Fire them externally via a lightweight cron service or a phone-based webhook script to ensure time-critical tasks run on schedule without GitHub queue delays.

---

## R18-5 — Jobs cut off at GitHub's time limit with results lost (Opencode- #401)

### The Problem
GitHub Actions standard jobs have a strict 6-hour time limit (and individual job/step limits), and free runner jobs can be terminated due to runner maintenance or timeouts. Long-running agentic tasks or test suites lose all intermediate progress if they do not checkpoint their state.

### Evidence & Community Standards
Standard CI jobs are stateless. Working long-running workflows implement **checkpoint and resume patterns**: every few steps (or upon test completion), intermediate state, task ledgers (`tasks.md`), and partial build artifacts are committed and uploaded via `actions/upload-artifact` or cached. On job startup, the workflow checks for existing artifacts (`dawidd6/action-download-artifact`), restores progress, and resumes from the exact incomplete task rather than restarting from scratch.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [dawidd6/action-download-artifact](https://github.com/dawidd6/action-download-artifact) | MIT | 2026-12-04 | 835 | Robust artifact download across workflow runs and jobs. | **meets** — state restoration. | GitHub Actions | Free | None | **reuse code** |

**Recommendation:** Implement task-level checkpointing in agent runner workflows. Save task progress in `tasks.md` and git commit/upload state artifacts at each step. Configure jobs to restore previous artifacts on startup to achieve fault-tolerant resumable execution across CI timeouts.

---

## Three Picks to Build First

1. **Task-Level Checkpoint & Resume Pattern (Map Row N29, feeding Opencode- #401):**
   - *Why:* Prevents loss of work during GitHub Actions timeouts or runner interruptions by persisting state via git artifacts and resuming from `tasks.md`.
2. **Safe Pull Request Guard & Concurrency Workflow (Map Row N2, feeding apccs #392 / #397):**
   - *Why:* Eliminates `startup_failure` and 0-job runs by cleanly separating untrusted PR triggers from secret-holding automation.
3. **Repository Dispatch External Trigger (Map Row N26):**
   - *Why:* Guarantees scheduled tasks run on time by bypassing GitHub's congested cron queue using webhook dispatches.

WHAT YOU NEED TO DO NEXT: Nothing is needed from you.
