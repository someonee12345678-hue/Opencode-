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

Stale leases return `409`; a lane that is not eligible returns `403`. Every
claim is fenced by its lease token. The store expires abandoned leases so a
different lane can resume. A job is legal by default; DeepSeek lanes remain
ineligible for legal work even if a step explicitly names one.

## MCP

`POST /mcp` implements the JSON-RPC MCP `initialize`, `tools/list`, and
`tools/call` methods. It exposes `jobs.claim`, `jobs.checkpoint`, and
`jobs.result`, with the same authorization, validation, leases, and result
restrictions as the HTTP API. Send `notifications/initialized` after
initialization. MCP requests also require `X-Panel-Token`.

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
