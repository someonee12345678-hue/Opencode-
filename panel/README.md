# Panel router

This is an offline routing core, not a transport or a model client. The owner
has identified Codex, ChatGPT, Copilot Agent, Folder Agent and Qwen Paste as on.
OpenCode, Gemini, Muse and DeepSeek lanes remain off.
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
