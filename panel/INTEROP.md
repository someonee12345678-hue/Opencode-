# Interoperable job protocol

The panel and factory use `panel.jobs.JobStore` for the canonical job record.
It stores the envelope and source job, ordered steps and lane assignments,
results, test outcomes, decisions, cost totals, checkpoints, and the active
lease. The factory queue API is backed by this store, not a second queue
record. Existing controller jobs and factory queue entries are imported when
each service starts; after import, the canonical store owns queue state and
leases.

## Shared store

For cross-process use, set `OPENCODE_JOBS_DB` to the same **absolute** SQLite
path in the panel controller, panel API, and factory. Keep the database outside
the repository in a directory owned by the service user with mode `0700`; the
database is created with mode `0600`. The factory also accepts
`storage.job_store` when the environment variable is not set. A panel
controller without the shared setting keeps its canonical store in its
existing private state directory. The API returns `503` when no job store is
configured.

Only jobs classified `public` can be claimed through the shared client
protocol or have a workspace context file written. Do not put credentials,
private case content, or personal data in a public job, checkpoint, result, or
branch. Private controller jobs stay in the controller's local store.

## HTTP API

All writes require `PANEL_WRITE_TOKEN` in the server environment and the
matching `X-Panel-Token` header. The value is not returned or logged.
Requests use JSON and are size-limited.

* `POST /v1/jobs/claim` — `{"lane":"codex","step":"code"}`. `step` and
  `lease_seconds` are optional. Returns a fenced lease, job, step index, and
  compact checkpoint context, or `{"claim":null}` when there is no eligible
  work.
* `POST /v1/jobs/checkpoint` — `job_id`, `lease_token`, and a context object
  with only `brief`, `decisions`, `files_touched`, `last_test_result`, and
  `next_step`. Set `release:true` to release the lease at handoff; optionally
  set `next_lane` to reassign the unfinished step. `saved_tokens` and
  `saved_requests` record compact-context savings for this handoff. Finished
  steps remain recorded.
* `POST /v1/jobs/result` — `job_id`, `lease_token`, a result containing only
  `status`, `reason`, and/or `passed`, plus optional test metadata and numeric
  cost counters. A successful result advances to the next step.
* `POST /v1/jobs/help` — the holder asks another lane for help on the active
  step, or the assigned helper answers. See "Help calls" below.

Stale leases return `409`; a lane that is not eligible returns `403`. Every
claim is fenced by its lease token. The store expires abandoned leases so a
different lane can resume. A job is legal by default; DeepSeek lanes remain
ineligible for legal work even if a step explicitly names one.

## MCP

`POST /mcp` implements the JSON-RPC MCP `initialize`, `tools/list`, and
`tools/call` methods. It exposes `jobs.claim`, `jobs.checkpoint`,
`jobs.result`, and `jobs.help`, with the same authorization, validation,
leases, and result restrictions as the HTTP API. Send
`notifications/initialized` after initialization. MCP requests also require
`X-Panel-Token`.

## Job-spec rules (B28 part `spec`)

Four rules govern every job in the shared record and the factory spec
(`factory/core/factory/job_spec.py`). They exist because every added
lane costs tokens and adds a place to fail.

### 1. One owner per job

The record's lease holder is also its explicit **`owner`**: a job has
exactly one owner at a time, or none while it waits in the queue. The
owner is returned in the claim response of both the HTTP API
(`POST /v1/jobs/claim`) and the MCP `jobs.claim` tool (the claim object
carries `"owner"` alongside `"lane"`), and it is shown on the panel
Queue screen (the `owner` field of each queue entry, supplied by the
controller from the shared record). Every change of owner is appended
to the record's **`owner_history`** — who owned the job, on which step,
from when to when, and how that ownership ended (`step_result`,
`checkpoint_release`, `lease_expired`, `completed`, `stalled`, …) — so
"who owned it when" is always answerable from the record itself
(`JobStore.owner_history(job_id)`).

### 2. Hand-off cap

Hand-offs are counted on the record (`handoff_count`, with one entry
per hand-off in `handoffs`): a lane fallback in the factory pipeline, a
reassignment of an unfinished step (`checkpoint` with a different
`next_lane`), another lane taking over after a lease expires or through
an external reservation, and help that takes over (a `second_attempt`
help assignment). The cap is set in the job spec's lane limits as
`max_handoffs` (`JobSpec.handoff_cap`: the lane's own value, else the
`"*"`` value, else the smallest lane-specific value in the shared
record) and **defaults to 3**. When a hand-off reaches the cap, that
hand-off is recorded, the job goes to the normal fallback once and is
reported as **stalled** (`status: "stalled"`, lease released, owner
cleared) — it is never passed round again and no lane can claim it.
Help *requests* keep their own separate cap of 2 helpers per job
(`MAX_HELPERS_PER_JOB`); a review or capability helper does not take
over and does not count as a hand-off.

### 3. When lanes disagree: the fixed tie-break

Parallel attempts (best-of-N, capped at 4) and split reviewers are
settled by one fixed order, written into the spec and the code
(`factory.checker.TIE_BREAK_ORDER`, `resolve_tie`, also exposed as
`JobSpec.resolve_disagreement` and `Checker.resolve_tie`):

1. **Deterministic checks** — a candidate whose checks pass beats one
   whose checks fail.
2. **Locked tests** — with checks equal, a candidate that keeps the
   spec's locked tests passing beats one that breaks them.
3. **Calibrated confidence** — with both equal, the higher calibrated
   success rate from part `calibrate` wins; an UNDECIDED lane (too few
   outcome records) ranks below every calibrated lane.
4. **Lane rank** — with all of the above equal, the lane listed earlier
   in the capability register wins.

A split this order cannot settle (the leading candidates tie on every
key but give different answers) goes to the **next stronger lane** —
the strongest eligible register lane that was not among the tied
candidates. A winner is never picked at random, and two different
answers are never averaged into a third one.

### 4. Single-lane baseline

Any multi-lane setup (helpers, parallel attempts, extra reviewers) is
kept only if it beats one lane alone on the same sample jobs on this
setup. `factory.baseline.run_baseline_comparison` runs the same jobs
twice through the same checks — once with the single lane, once with
the multi-lane setup — and `record_comparison` records both runs'
scores, tokens and time, plus the sample size, in the capability
register (`LaneScoreStore.record_setup_comparison` /
`setup_comparisons`). Each setup is reported as:

- **KEEP** — the multi-lane mean score is strictly higher;
- **DROP** — it is not (equal scores included: it did not beat the
  baseline);
- **UNDECIDED** — fewer than `MIN_BASELINE_JOBS` (5) sample jobs ran,
  too few to tell.

## Help calls

A lane holding a step can ask another lane for help without giving up the
job. `POST /v1/jobs/help` with `job_id`, the holder's `lease_token`,
`stuck_on` (what it is stuck on, bounded plain text — no private payload),
`kind` (one of `review`, `second_attempt`, `missing_capability`), and an
optional `step`, which must name the active step. The request is stored on
the job record as a step event. The router picks the helper with the same
rules as a step assignment — the capability register, never a lane that is
off, never DeepSeek for legal or legal-engine work, and Gemini and OpenCode
stay off — and never the requesting lane itself. The response is
`{"help": <event>}` with the chosen `helper` and `status: "open"`.

The first assignment is kept: a help request never changes the job's lane,
step lanes, or lease, and the original lane continues the step. A job gets
at most 2 helpers; a further request (or one with no eligible helper) is
recorded with `helper: null` and `status: "fallback"`, and the caller
follows the normal fallback. The assigned helper answers through the same
call with `job_id`, `help_id` (the event id), its `lane`, and an `answer`
with only `status`, `reason`, and/or `passed`; the answer attaches to the
same record and the event becomes `"answered"`. Open help requests are
listed in the queue payload as `help_requests` and shown on the panel Queue
screen. MCP exposes the same call as the `jobs.help` tool.

## Job notes and helper release (B30 part `notes`)

Source: Microsoft's SMAT paper (arXiv 2612.34628) — teams did better at
lower cost when any agent could correct or delete stale posts on a shared
notes board, and drop helpers when their part was done.

### Notes on the shared record

The job record carries a shared notes board (`notes` on the record,
`JobStore.add_note(job_id, lane, text)`; note text is a bounded nonempty
string). Any lane can mark an earlier note as **superseded**, or as
**wrong**, with `JobStore.supersede_note(job_id, note_id, lane=...,
reason=..., wrong=False)`. The reason is **one line**: a bounded nonempty
string with no newline. A note can be marked only once; marking an
unknown or already-marked note returns `False`.

A marked note is **not deleted**: it stays in the record's full history
(`JobStore.notes(job_id, include_superseded=True)`, and the record's
`notes` field) with its new status (`"superseded"` or `"wrong"`), who
marked it (`superseded_by`), why (`supersede_reason`) and when
(`superseded_at`). But it is **left out of the context the next lane
gets**: the claim response's `notes` list and
`JobStore.public_context(job_id)` carry active notes only
(`JobStore.notes(job_id)` likewise defaults to active notes), so stale
or wrong notes never reach the next lane while the correction trail
stays auditable.

### Releasing a helper

A helper is assigned through a help call (see "Help calls") and is an
**active helper** while its help event is `"open"`
(`JobStore.active_helpers(job_id)` / `JobStore.is_helper(job_id, lane)`).
When the helper's part is finished it is **released from the job**:

- answering the help call (`answer_help`) releases the helper at the
  same moment — the event becomes `"answered"` with
  `helper_released: true`, `released_at` and `released_by` recorded;
- a helper that finishes without an answer releases itself with
  `JobStore.release_helper(job_id, help_id, lane)` — only the assigned
  helper can do this, and only while its assignment is open; the event
  stays in the history with status `"released"`.

After release the helper is no longer an active helper on the job: it
holds no lease (helpers never hold the job's lease — the requesting
lane keeps it throughout) and it receives none of the job's context;
open-help listings (`help_requests`) no longer include it.

## Shared Git workspace

`factory.workspace.WorkspaceManager.prepare_job(owner, repo, job_id, base_sha)`
creates isolated worktrees from the target repository's `job/<id>` branch (or
the supplied base commit when that branch does not exist). Before handing off,
call `checkpoint_job(workspace, job, context, publish=...)`. A trusted publisher
is mandatory for handoff. The method atomically
writes `.job/<id>.json`, commits the checkpoint, then invokes the supplied
publisher with the repository, branch name, and commit SHA. A publisher must
return `True` only after that exact commit is visible on the branch; otherwise
the handoff fails closed. Authentication and pushing are deliberately kept in
the trusted client integration, not in the worktree or context file.

The context file has only the compact context fields above and the job ID.
Private jobs are rejected. The next client reads the file before starting and
continues at `next_step`; the canonical record retains completed steps, lane
assignments, and prior test results.

## Per-step lane choices

Steps can be supplied as `{"name":"code","lane":"codex"}` objects, or left
at `router picks`. An issue may also provide lines such as:

```text
STEP plan: chatgpt
STEP code: copilot
STEP test: factory
```

`copilot` resolves to the registered `copilot-agent` lane. The router checks
the shared `panel/register.json` capabilities, current eligibility, privacy,
and measured lane scores before assigning a step. `GET /v1/lanes` combines
that register with factory live-resource state.

Run the focused protocol checks with `python -m unittest panel.tests.test_jobs`.
The full existing checks remain `python -m pytest panel/tests -q` and
`python -m pytest factory/core/tests -q`.

## ChatGPT wake

Stage 1 is built (factory `chatgpt_wake.py` publisher, `chatgpt_dispatch.py`,
and the dispatch-only workflow in `runner/wake-chatgpt.yml` — no schedule;
it runs on manual `workflow_dispatch` with an `issue` input, or when the
factory dispatches it). The wake stays **off** until the owner sets
`chatgpt_wake.enabled` and `chatgpt_wake.publisher_pacing_verified` in the
factory config; result intake stays off behind
`chatgpt_wake.accept_results: false` — a result comment is recorded by id
only and never applied (stage 2, the isolated patch-and-proof path, is not
built).

A ChatGPT task watches commit updates on the standing draft pull request
`ChatGPT wake: do not merge`, from `chatgpt/wake` into `main`. The draft must
never be merged. The publisher creates the branch and the standing draft PR
if missing. The auto-merge gate also holds pull requests matching the wake
branch, title, or `chatgpt-wake` label if one is accidentally marked ready.

**Eligibility:** an issue in this repo opened by the owner whose current
`chatgpt-job` label was applied by the owner, never one labelled `legal`,
and never text naming the case-law engine repos. Only the fields the factory
builds are published — nothing from comments.

**`.wake/job.json` schema** (written on branch `chatgpt/wake` through the
contents API, passing the file's current `sha`; a stale `sha` is rejected,
the publisher re-reads, re-counts and retries once):

| Field | Meaning |
|---|---|
| `issue_number` | The job issue's number. |
| `title` | The issue title. |
| `body` | Issue body up to the first `---` line. |
| `files` | File list parsed from a `Files:` / `File:` line in the body. |
| `reply_format` | The factory's fixed reply instructions, ending with the result marker format below. |
| `deadline` | ISO-8601 deadline parsed from a `Deadline:` line, or `null`. |
| `source_sha256` | SHA-256 of the full issue body at wake time, so a later edit cannot ride on the old approval. |
| `wake_id` | Unique id for this wake. |

**Results:** ChatGPT opens its work as one draft pull request from
`chatgpt/job-<issue number>` ("Continues #<issue number>"), through the owner's
ChatGPT GitHub connector, then posts one comment on the job issue with the pull
request link, ending with `<!-- chatgpt-result:<issue number>:<16 hex> -->`.
The pull request runs the same checks as any other, and the Ready gate keeps
`chatgpt/job-*` red until the owner's "Ready to merge" comment, like Copilot's.
The standing `chatgpt/wake` branch is always red. Sharing an answer to Termux
(`phone/chatgpt_share/`) stays as the backup when a pull request can't be opened.

**Pacing:** at most 25 wakes per rolling hour and 600 per rolling day,
counted from the commits on `chatgpt/wake`, shared by the server workflow
and the phone trigger. Over the limit means wait for the next slot, not
fail. A step with no result by its deadline falls back to the backup lane
(the ChatGPT lane's registered backup) through the panel router.

### Routing authority

The panel router owns lane selection, qualification, approval and fallback.
The OpenCode model lanes stay off. LiteLLM is an option for API-lane
cooldowns later. Any such integration must use the panel's lane decisions
and preserve its approval and privacy checks.
