# Panel router

This is an offline routing core, not a transport or a model client. The owner
has identified Codex, ChatGPT, Copilot Agent, Folder Agent, Qwen Paste and
the manual, review-only Muse lane as on. OpenCode, Gemini and DeepSeek lanes remain off.
An unknown or weak task cell is never eligible. The map's `ok` coding cells
are operational evidence, not certification or a measured quality score.
The `uses` list records known uses but is not a routing filter: callers must
distinguish builds from reviews and research within the broad envelope kinds.

## Add a lane

Add a row to `register.json` using an existing row as a template. Give it a
unique name, provider, target, `on`, `kid_safe`, `automatic`, and backup name
(or `null`). Fill all six capability cells with `strong`, `ok`, `weak`, or
`unknown`; use `unknown` unless there is evidence for that **envelope kind**.
Record context, rate, daily allowance, terms, problems and workarounds, with
sources. Do not invent limits or scores. Keep a lane off until its availability,
terms and safety are verified. Mark manual/paste-only lanes `automatic: false`:
the router returns `manual`, and never calls the executor for them. The
Qwen paste lane is paste-only and cannot receive case text. Folder Agent is a
manual handoff surface: the owner must check the destination site's terms,
character limit and privacy rules, including the ban on legal content going
to DeepSeek, before sending.

Kid jobs must target the laptop and a lane explicitly marked kid-safe. Owner-only
lanes (`owner_only: true`) are not routed by this panel. Google lanes are public
only. DeepSeek is excluded unless the trusted caller explicitly classifies the
job as non-legal (`legal=False`); never use that flag for legal content.

## Using the core

Create `Router(load_register(), Ledger(path))` and call `route(envelope)`.
The envelope includes `"version": "adapter/1"` and the fields in the adapter
specification. Selection alone returns `selected`, `manual`, `needs_approval`
or `stalled`. It does not send anything. For automatic execution, provide an
`execute(lane, envelope)` callback and an `allowance(lane)` callback. The
allowance callback returns current nonnegative integer `daily_token_budget`,
`daily_request_budget`, `used_tokens`, `used_requests`, `projected_tokens`,
and `reserve_tokens`; unknown or invalid readings cannot be executed. The
caller must maintain current usage, including concurrent reservations, and
provide a sufficient final-answer reserve. The executor must enforce
idempotency for writes using the envelope's `idempotency_key`.

An exception, a result with `status: "failed"`, or a result with
`passed: false` moves to the eligible backup and then other eligible lanes.
The executor should set `passed` using an independent check where available.
Manual handoffs do not invoke the allowance callback or execute a send; the
owner must check the destination's allowance before proceeding.
The JSON-lines ledger records fixed reason codes, not payloads, outputs or
exception text. Choose a private, persistent ledger location outside the repo.

The register order is the default starting order. Once trustworthy per-kind
data exists, pass `measurements` keyed by lane name, each with `cost`, a
certified lower-bound `quality`, and `pass_probability`; if all candidates
are measured, the router starts at the cheapest. `cascade_estimate` uses the
shared router math to estimate cost and quality from these numbers; pass
probabilities assume independent tiers. No estimates are seeded as facts.
Optionally pass a trusted `policy` containing `allowed_tiers`,
`escalate_kinds`, `top_tier`, and `human_ok`; each lane in such a policy
needs a `tier`. List `allowed_tiers` from lowest to highest; when escalation
is disallowed, same-tier and lower-tier backups remain eligible. The budget
reserve, allowed tiers, escalation and top-tier
approval gates then apply before execution.

The caller is responsible for authenticating approvals before setting
`approved_by`, verifying control-job signatures through `verify_signature`,
classifying legal content, and enforcing transport/privacy restrictions.
A missing control signature is rejected; a signature is not considered
verified merely because it is present. The core itself makes no network calls.

Run the offline tests with `python -m pytest panel/tests -q` or
`python -m unittest discover -s panel/tests`.

## Controller

`Controller(state_dir)` stores its queue and routing ledger in a private,
single-writer directory **outside this repository**. Keep that directory
persistent across restarts. A duplicate job ID or idempotency key is rejected.
Private jobs must use a node-local `payload_ref`, not inline content; the
controller does not save execution results. References and telemetry must not
contain private content or credentials. Queue state is not a transport or an
authorization boundary. Each maintenance cycle clears terminal job envelopes
after 30 days while retaining their IDs and idempotency keys as deduplication
tombstones.

`submit` queues validated envelopes. Signed control jobs must use an explicit
`payload.action` from the controller's `CONTROL_ACTIONS`; `delete_profile` and
`delete_model` always enter the approval inbox. The executor and signature
verifier must bind the action and any referenced operation together: never
allow a reference to turn an approved non-destructive action into a deletion.
`approvals()` lists pending IDs; `decide(id, approve=..., proof=...)` requires
an injected verifier that authenticates the owner. Explicit envelope approval
requirements are also respected; other jobs do not wait for approval.

`run_once` routes queued jobs through the router and returns a stalled list.
Supply the router's trusted execution, allowance and signature callbacks when
execution is desired. Without an executor, selected jobs wait for a worker;
manual lanes always wait. An integration can call `progress` and `finish`
with authenticated proof via `completion_verifier`. A job interrupted while
executing is marked `uncertain` on restart and must be reconciled, not silently
retried. Executor exceptions and failed results are also uncertain unless a
failed result explicitly sets `retry_safe: true` to confirm that retrying cannot
duplicate a side effect. Executors still need idempotency and concurrent
allowance reservation.

`expect_node(id)` registers a node even before its first heartbeat. Nodes can
use `send_heartbeats(collect, sign, send, stop)` to send immediately and every
30 seconds; the collector supplies the fields required by `heartbeat` except
`signature`. The receiver requires an injected `heartbeat_verifier` that checks
the signature and node identity, and rejects repeated or decreasing sequences.
The node must persist its sequence across restarts. `progress_version` increases
only when work advances, not on every heartbeat. Health fields are short,
redacted labels, never logs. Unseen nodes and nodes silent for 90 seconds are
grey; a fresh error is amber. Jobs and nodes without progress for 24 hours
appear in `stalled()`. An optional `notifier` callback receives that list on
each maintenance cycle until progress resumes.
Laptop and phone lanes are eligible only while their corresponding node is
fresh. A lane can specify `node_id`; otherwise its target (`laptop` or `phone`)
is the node ID. Silent local jobs remain queued or use another eligible lane
when the router's privacy rules permit it.

Pass `usage_sources` as lane-name-to-callable mappings. Each callable reads
that lane's own usage source and returns nonnegative integer `used` and `left`
values in the source's units. Missing, invalid or unavailable values are
`unknown`; no usage is inferred from static limits. Every cycle regenerates
`panel/status.md`, which is ignored by git. No live usage sources or network
adapters are configured by default.

Run one offline maintenance cycle with
`python -m panel.controller --state-dir /path/to/private/state --once`. Omit
`--once` for a foreground supervisor that restarts its worker after a failure;
run that supervisor under the host's service manager to start it in the
background and restart the supervisor itself. The standalone worker only
selects jobs and writes the usage page: authenticated transport, node
connections, usage sources, notifier and executors must be supplied by a
trusted integration. It does not open chats or deploy node agents.
## Local API

Run `python -m panel.api` to serve the read-mostly interface contract on
`localhost` at port 8765. Set `PANEL_API_PORT` to choose another port,
`PANEL_LEDGER_PATH` to the local routing-ledger file, and provide
`PANEL_WRITE_TOKEN` through the local environment to enable approval writes.
Reads require no token. The server does not log requests or token values.

The API reads the lane register and exposes sanitized snapshots from
`panel.api.PanelData`; local producers can update nodes, queue jobs, approvals,
usage, logs, and progress through its methods. Snapshots default to empty or
unknown rather than inventing live state. Queue updates emit SSE notifications.
Responses contain metadata only and never include job payloads. The OpenAPI
contract and fictional fixtures are in `panel/api/openapi.yaml` and
`panel/api/fixtures/`.

Open `http://localhost:8765/` on the same device for the six-screen interface.
The sample-data switch uses fictional fixtures and disables approval writes.
For live approvals, enter the paired token in the page; it is not saved by
the interface. The page refreshes on panel events and periodically to pick up
external ledger or controller changes.

Set `PANEL_CONTROLLER_STATE_DIR` to the controller's existing private state
directory to include its completed, failed and newly stalled jobs in the
morning report. The API opens its database read-only and uses its routing
ledger unless `PANEL_LEDGER_PATH` is set separately. The report excludes child
jobs and redacts child ledger records; jobs whose privacy is unavailable
(including pruned envelopes) are excluded. It includes at most the latest
1,000 ledger records. Controller job states are current snapshots, not a
complete event history; node stalls are not included. The controller does not
retain executor outputs, so pull requests opened and scrape results are
unknown, not zero. Missing or unreadable controller state is also unknown.

The report defaults to the preceding 24 hours. **Mark report read** saves
the displayed report time in that browser as the next `since` checkpoint.
It does not change controller state, and sample mode cannot change it. Other
clients may pass an ISO-8601 timestamp to `/v1/morning-report?since=...` and
manage their own checkpoint.

## Workaround checks

Each lane records its model and version in `register.json`; use `unknown` when
they have not been measured. Integrations that can verify a workaround can
pass a `workaround_check(lane, workaround)` callback to `PanelData` or
`create_server`. It returns
`True` when the workaround is still needed, `False` when it is no longer
needed, or `None` when the check is inconclusive. On first observation and
whenever either identity changes, the callback is run for that lane's
`workarounds` list (or its legacy `workaround` entry). A `False` result adds a
metadata-only `workaround_no_longer_needed` record to the Logs screen. The
record is an owner-review flag and is never removed automatically. Persist the
comparison state with `workaround_state_path`, or configure a private
controller state directory or routing ledger so the API can choose it.
Calling `PanelData.set_lanes()` applies the same change check to updated lane
metadata.

## Master copy

Run `python -m panel.mastercopy export --phone-dir /path/to/phone/mastercopy`
to create a phone-folder snapshot, a SHA-256 manifest, and a text diff from the
previous snapshot. `PANEL_MASTERCOPY_PHONE_DIR` can provide the folder instead.
Set `PANEL_MASTERCOPY_DRIVE_TOKEN` and `PANEL_MASTERCOPY_DRIVE_FOLDER` in the
environment to upload the snapshot to the owner's separate Drive account; do
not put either value in the repository. With no token, export still writes the
phone copy and reports `waiting for token`. The upload function is injectable
for offline tests. Only the rule files, panel register/API contract, and
factory/OpenCode configuration are included.

Restore a verified snapshot with
`python -m panel.mastercopy restore /path/to/snapshot --destination /path/to/restore`.
The restore command verifies the manifest and each file hash before writing
the allowlisted files.

## State database

Controller SQLite state is migrated on initialization. To manage migrations
directly, run `python -m panel.state_store --database /path/to/private/state/controller.sqlite3 up`
or replace `up` with `down`; `--target N` selects a migration version. Keep
the database outside the repository and back it up before downgrading. Every
successful SQL write is recorded in `change_log`. Owner writes may use the
controller connection; `StateStore.set_lane_state()` accepts only a lane's
own state for the `lane` role, and the `read-only` role cannot write.
