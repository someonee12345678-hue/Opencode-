# Panel router

For the shared panel/factory job record, cross-lane checkpoints, HTTP and MCP
client protocol, see [INTEROP.md](INTEROP.md).

## Run it on your phone

In Termux, paste this command. It installs Git and clones the
repository on a clean home; reruns use the existing checkout, which the
installer fast-forward updates:

```sh
(set -e; pkg update -y; pkg install -y git; mkdir -p "$HOME/repos"; if [ ! -d "$HOME/repos/Opencode-/.git" ]; then if [ -e "$HOME/repos/Opencode-" ]; then printf '%s\n' "$HOME/repos/Opencode- exists but is not a git checkout." >&2; exit 1; fi; git clone --depth 1 https://github.com/someonee12345678-hue/Opencode-.git "$HOME/repos/Opencode-"; fi; bash "$HOME/repos/Opencode-/phone/install_panel.sh")
```

The installer installs the required Termux packages, clones or fast-forward
updates this repository, and creates a private state directory and write token
outside the checkout. It starts the panel and adds a Termux:Boot script so it
starts after reboot; install the Termux:Boot and Termux:API Android apps to use
those features. Open `http://localhost:8765/` on the phone.
To enter the paired write token in the browser, copy it without displaying it
with `termux-clipboard-set < "$HOME/.local/state/opencode-panel/write-token"`,
paste it into the prompt, then clear the clipboard with
`termux-clipboard-set </dev/null`. Do not use `cat` to display the token.

## Flows

Flow definitions are configuration, not a place for secrets, case files or
personal data. Keep any persistent flow state in a private directory outside
the repository. A flow does not override the router's privacy rules: in
particular, Qwen paste cannot receive legal content, even as a backup.

The Flows screen and `/v1/flows` endpoints use the paired token for reads as
well as writes. Set `PANEL_FLOW_STATE_DIR` to a private, persistent directory
outside the repository for versioned flow storage. The normal API server
connects the flow runner to the controller on its owner thread; set
`PANEL_CONTROLLER_STATE_DIR` to a separate private, persistent directory
outside the repository for controller and run state. A run whose saved
definition has changed is not replayed. `python -m panel.app` also
connects a flow runner and dispatcher, using private state outside the
repository.

The runner executes checks, parallel split/join, capped retries, HTTP
requests, and approval-bound merge/publish effects through trusted callbacks.
Non-manual triggers require a stable verified event ID and a trusted trigger
adapter. HTTP, check and effect callbacks are also trusted integration
boundaries; missing integrations stop rather than report success. Merge and
publish effects never make a real merge or publish: only the injected sink may
create a draft or approval request after an owner approval. The editor
displays available run states and can load a Flow/1 starter JSON file as a
draft. The default server has no trusted flow-job classifier, so it
conservatively excludes DeepSeek and Qwen paste until a trusted integration
supplies one.

## Running-job controls

The Queue screen can pause, resume, or send a steering note (up to 500
characters) to a running factory job when a control backend is connected.
Enter the paired write token; sample-mode controls are disabled. Pause is
cooperative: a step already running finishes before the next checkpoint. Notes
are consumed once at the next checkpoint, not shown in queue metadata or
written to the ledger. Paused time counts against the job's normal time budget.

Set `FACTORY_CONTROL_DB` to the same absolute SQLite file path in both the
factory and panel processes. Its existing parent directory must be owned by
the processes' user and private (0700); keep it outside the repository on a
local filesystem. The database is created with mode 0600. Both processes must
run as that user on a POSIX system with file locking; SQLite controls are not
available on Windows. The panel also needs `PANEL_WRITE_TOKEN` for authenticated
control requests. Pending notes are stored in the private database until the
checkpoint or job completion; do not put sensitive content in notes. Only
local pipeline jobs are controllable, not phone or GitHub handoffs. Queue
metadata must be supplied to the panel separately.

Without `FACTORY_CONTROL_DB`, the factory uses process-local controls and the
panel returns 503. A per-job OS lock prevents a second live worker from taking
over controls. If the owner dies, a retry of the same job ID can acquire the
released lock and retain its pending pause and notes. Queue lease recovery is
responsible for deciding when to retry; an expired lease alone does not displace
a live owner. Lock files must remain in place while either process is running.

Browser writes use `Idempotency-Key`. By default the panel creates a private
`~/.local/state/opencode-panel` directory and `panel-actions.sqlite3` (0700 and
0600 respectively). Alternatively set `PANEL_CONTROLLER_STATE_DIR` to an
existing private (0700), persistent directory outside the repository. The
directory and its database must be owned by the current user. If the store
cannot be used safely, keyed writes fail with `503 idempotency_unavailable`. A matching retry
returns the recorded response; reusing a key for different request bytes returns
409. A crash during an action leaves an uncertain reservation that is never
automatically replayed. Approvals are currently in memory, so approval retries
after a panel restart also return `409 idempotency_uncertain`; inspect the
backend and request a new action only after reconciling its outcome. Do not
delete the database to clear uncertainty. Callback delivery from adapters uses
its own signature/replay protocol, not this browser-write protocol.

Takeovers require a paired write token and an explicit destination lane; they
create a pending approval and never hand off immediately. Only public jobs and
enabled, non-owner-only destinations can be requested. No takeover backend is
connected by default, so requests return 503. Even if a callback is supplied,
approved takeovers are refused without invoking it: queue snapshots lack the
trusted job kind and legal classification needed to enforce routing policy.
A future integration must validate these against the router and ensure the old
worker has stopped all effects before transferring work; lease expiry or a
fencing token alone does not stop in-flight effects. There is no built-in actual
lease transfer or cancellation.

This is an offline routing core, not a transport or a model client. The owner
has identified Codex, ChatGPT, Copilot Agent, Folder Agent, Qwen Paste and
the manual, review-only Muse lane and manual GLM 5.3 phone lane as on.
GLM's task capabilities remain unknown, so it is not eligible for routing until
there is evidence for a task kind. Every GLM action requires owner approval.
OpenCode, Gemini and DeepSeek lanes remain off.
An unknown or weak task cell is never eligible. The map's `ok` coding cells
are operational evidence, not certification or a measured quality score.
The `uses` list records known uses but is not a routing filter: callers must
distinguish builds from reviews and research within the broad envelope kinds.
Muse remains available for unrelated reviews, but its `blocked_sources` entry
keeps Folder Agent jobs, handoffs, and backups from routing to it.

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

The persistent `LaneScoreStore` shares its default database with the factory's
merge-ready PR scoring. Its preference score is the mean of the latest 50
observations per lane and job kind (configurable with `window_size`), not a
certification: factory outcomes retain their merge-ready scores, while router
ledger outcomes count only an explicit `passed: true` as a pass and a retry-safe
failure as a failure. Results without a reported pass, uncertain outcomes, and
missing provider telemetry remain unknown. The router ledger records attempt
duration, reported token/request counts and known retries without payloads.
`LaneScoreStore.ingest_ledger(path)` idempotently imports public and Micah
measurements; child records are excluded. `summaries()` exposes only rolling
aggregates, and `load_register(score_store=store)` can attach those aggregates
to lane rows without changing the static register.

The caller is responsible for authenticating approvals before setting
`approved_by`, verifying control-job signatures through `verify_signature`,
classifying legal content, and enforcing transport/privacy restrictions.
A missing control signature is rejected; a signature is not considered
verified merely because it is present. The core itself makes no network calls.

## Critic steps and jobs

`panel.critics.CriticSteps` provides advisory plan/diff/PR and conversation
reviews. Submit a normal `code` envelope with payload `action` set to
`critic_review` or `conversation_critic`, and `author_lane` set to the
registered lane that authored the work. For a critic review also provide
`subject` (`plan`, `diff`, or `pr`). Public jobs supply the already collected
text in `source`; a PR reference alone is not fetched. Conversation reviews
use the numbered rules in the root `AGENTS.md` and line-numbered source text.
The author must be known, and every attempt excludes the author's lane and
provider; unknown providers are ineligible because independence cannot be
established. Manual lanes remain manual and do not call the model.

Construct `CriticSteps(model, verify_finding, publish=None, load_source=None,
verify_instruction=None)`.
The trusted `model(lane, request)` returns a decoded object: review responses
are `{"risk": "low|medium|high", "findings": [{"severity": "low|medium|high|critical",
"file": "...", "line": 1, "claim": "...", "test": "..."}]}`; conversation
responses are a list of `{"id": <rule id>, "status": "followed|not followed|unknown|superseded|inapplicable",
"line": <1-based source line or null>}` for every rule. For each non-unknown
status, `verify_instruction(rule, status, evidence_line)` must independently
verify that the cited line supports the status; otherwise the status becomes
unknown. Missing evidence is unknown, not a pass. `verify_finding(finding)` must independently check the
cited file, line, claim and test and return `True` only for a substantiated
finding. Never run model-supplied test commands directly. Verified findings
fail the advisory review; unverified findings make it inconclusive. An empty
finding list gives an advisory pass, not proof of correctness or authorization
to merge. Model output and source are untrusted; the integration must enforce
transport, content classification, redaction and privacy policies.

As a factory step call `steps.run(router, envelope, allowance=allowance)`; as a
panel job submit the envelope to `Controller` and run the queue with
`execute=steps.execute` and the normal allowance callback. When mixing job
types, dispatch only these two actions to `steps.execute` and leave other
jobs with their existing executor. Private jobs use `payload_ref` and only
action, author lane and subject metadata in the envelope; a trusted
`load_source(job)` must read the local reference. The controller does not
persist results. The standalone worker does not provide model or verifier
callbacks and cannot run these jobs by itself.

For the Logs screen, an integration sharing the API's `PanelData` instance
may pass `publish=data.critic_sink(sanitize)` to `CriticSteps`. The trusted
sanitizer must return a reviewed, redacted JSON result safe for unauthenticated
local API readers, or `None` to suppress it. Only public results can be
published; private results are never sent to this sink. Published results are
in-memory only, bounded to 1,000, and disappear on restart; they are not added
to the routing ledger. Do not send sensitive material to the sink. Reviews do
not post to GitHub, approve, or merge.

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
appear in `stalled()`. An optional `notifier` callback receives newly stalled
items; repeated maintenance cycles do not repeat an active alert. Alerts are
off by default. To enable the default notifier, set the single configuration
line `PANEL_ALERTS_ISSUE=<pinned-issue-number>` and make
`PANEL_GITHUB_TOKEN` (or `GH_TOKEN`/`GITHUB_TOKEN`) available to the controller
with issue-comment write permission. The notifier mentions the repository
owner; it does not verify GitHub's pin state. `PANEL_GITHUB_REPOSITORY` selects
the repository and defaults to
`someonee12345678-hue/Opencode-`. GitHub comments contain fixed stall or
recovery text only; identifiers and job content are never included.
Notifications deduplicate each active stall episode and rate-limit output to
one batch per minute. Recovery notices are emitted when verified progress
resumes or a stalled job reaches a terminal state. To also send those notices
to a webhook, set `PANEL_STALL_WEBHOOK_URL` to an HTTPS endpoint. This is an
independent second channel, not a replacement for GitHub comments; it receives
the same fixed text. Delivery errors never log credentials or request details.
The standalone notifier can also be injected as the controller's `notifier`;
custom callbacks continue to receive lists of new stall items, and may provide
a `cleared(item)` method to receive recovery notices.
Laptop and phone lanes are eligible only while their corresponding node is
fresh. A lane can specify `node_id`; otherwise its target (`laptop` or `phone`)
is the node ID. Silent local jobs remain queued or use another eligible lane
when the router's privacy rules permit it.

Pass `usage_sources` as lane-name-to-callable mappings. Each callable reads
that lane's own usage source and returns nonnegative integer `used` and `left`
values in the source's units. Missing, invalid or unavailable values are
`unknown`; no usage is inferred from static limits. Every cycle regenerates
`panel/status.md`, which is ignored by git. These status sources are separate
from the GitHub meters described below.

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

`/v1/usage` includes rolling measurements by lane and kind alongside quota
readings. Summaries report the sample window, source, score, duration and any
reported token/request/retry totals; missing telemetry is `unknown`.
`/v1/morning-report` includes public and Micah lane attempts in the requested
time range, with their duration, reported tokens/requests and retries. Both
remain usable when score storage or the ledger is unavailable.

The API and controller read the GitHub meters when `PANEL_GITHUB_TOKEN` is
provided in their environment. Set `PANEL_GITHUB_REPOSITORY` to the repository
containing Muse issues if different from this one, and optionally
`PANEL_GITHUB_USER` for the personally billed Copilot account. The token must
be permitted to read its billing and issue comments. GitHub's personal billing
endpoint does not include organization-billed usage, session counts or quota
remaining; these remain unknown. Set `PANEL_COPILOT_MONTHLY_LIMIT` only to a
verified premium-request allowance to calculate remaining requests and warnings.
The premium figure covers the account's Copilot premium requests, not only
coding-agent sessions. Unavailable or invalid readings remain unknown.

Muse totals count the first reported `Tokens used:` line on each issue currently
labeled `for-muse` or `muse-taken`, including closed issues; duplicate labels
and later comments on an issue are not counted twice. The daily and monthly
figures use UTC. The approximately 200 million research cap is compared with
the all-time reported total, not a monthly reset. Removed labels, missing
replies, and unreported usage are not captured, so this is not a complete
billing balance. The Usage screen warns at 80% and marks 100% as exhausted.
The controller checks these meters when routing new jobs, preferring an eligible
backup at exhaustion. Unknown readings do not assert exhaustion; existing
execution allowance and manual-handoff safeguards still apply. The limit check
is a snapshot, not a reservation for concurrent or in-flight work.

Open `http://localhost:8765/` on the same device for the six-screen interface.
The sample-data switch uses fictional fixtures and disables approval writes.
For live approvals, enter the paired token in the page; it is stored in this
browser's local storage on this device. Use only on a trusted device and choose
**Forget token** to remove it. The page refreshes on panel events and
periodically to pick up external ledger or controller changes.

Offline steering notes cannot be queued, to avoid saving their contents; send
them again when online. Other queued offline actions persist in the browser and
may contain job, lane or approval metadata. Use a trusted device.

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

### Routing by task type

A job envelope can carry a `task_type` from T1 through T12 as defined in
`research/architecture/CAPABILITY_MAP_2026-12.md`. The controller retains it
in the stored envelope. Older producers can omit it for envelope compatibility, but no longer
bypass certification: code maps to T9, chat T12, scrape T2, report T6,
health/control T11, code reviews T10, and conversation critics T7.
Producers must declare the actual type for finer tasks (such as T5).
The canonical job store records the derived type without changing signed
envelopes, and the routing ledger includes the type in decision metadata.

For every job the router needs a matching current measured certification in the
lane's `capability_profile.measured` map and `tested: tested` status. Records use bars version `v0`, a
`CERT-` run ID, a score between zero and one, and an explicit
`hard_gates_passed: true`. The score must be at least 95% of the best current
certified score in the roster. The cheapest eligible tier is tried first, with existing
routing order within a tier. Missing evidence returns `measure_first`.
Published proxies and operational labels do not count as certification.
No new measurement is seeded here; unmeasured registered lanes must be
certified with synthetic fixtures before model dispatch can resume.

### Nightly lane change check

A factory deployment can pass a writable register and an injected public
HTTPS fetcher as `watch_register` and `watch_fetch` to `FactoryApp`. The
worker checks each configured source once per UTC day. A lane can list
`{kind, url}` entries in `watch`. Supported kinds are `rss`, `atom`,
`status`, `changelog`, `page` and `github_releases`. GitHub release sources
use the JSON releases endpoint. Other lanes can omit the list.

The first successful check establishes a baseline. A source change
invalidates the lane’s test status and queues a deduplicated synthetic retest.
The trusted measurement path can call
`app.change_watcher.record_result(job_id, limits)` with validated evidence
from that retest. Use the same writable register for consumers that need the
updated evidence. Deployments without both injected inputs do not poll.
