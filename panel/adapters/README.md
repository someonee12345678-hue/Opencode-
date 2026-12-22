# Panel adapters

Adapters translate validated `adapter/1` tasks into surface calls. Construct
one per lane with its lane name and the same `Ledger` used by `Router`.
Pass an executor such as `lambda lane, task: adapters[lane["name"]].run(task)`
to `Router.route`, together with the required allowance callback. The router
must remain the entry point: it enforces approval, signature, deadline,
privacy, legal, capability and budget gates. The caller must classify content
and configure each endpoint and its privacy restrictions correctly.

`run` returns the result envelope specified in the adapter research, with
`not_checked` explicitly recording that output quality has not been checked.
Failures are logged as fixed metadata only and return `status: failed`, so the
router selects its backup. Do not log task content, credentials, responses or
exception messages. The router returns `queued` while an adapter is waiting,
not `done`. A quality check can add `passed: false` to cause fallback.

## Surfaces

* `PhoneNodeAdapter(..., bridge=..., state_dir=...)` submits public inline
  `code` and `scrape` envelopes to the configured private issue bridge.
  Re-run the same envelope to reconcile the owner-authored result marker.
  A missing or ambiguous result is never treated as proof that a job did not
  run. Private jobs and unresolved references are refused.

  `python -m panel.phone_service --config /path/to/private/panel.json
  --state-dir /path/to/private/controller` runs an opt-in phone-only poller.
  Its JSON config contains `bridge` (the same fields as the phone config,
  with a private panel-side bridge state directory), `heartbeat_key_env`, and
  `allowance_file`. Use the same heartbeat signing key on both sides. A
  trusted meter must atomically refresh the allowance file as documented in
  `panel.phone_service`; missing, stale or invalid readings block dispatch.
  Set `PANEL_CONTROLLER_STATE_DIR` to the same controller directory for the
  panel API to show verified phone heartbeats. The standalone poller has no
  submission listener or backup executor: use it only for inspection or
  separately submitted jobs. For live queue submission and actual backup
  execution, integrate `PhoneService` into the single controller owner and
  supply its `fallback_executor` and `fallback_allowance` callbacks; do not
  run two controllers against the same directory.

* `OpenAIHTTPAdapter(..., base_url=..., model=..., api_key=...)` sends
  `payload.messages` to `{base_url}/chat/completions`. `base_url` normally
  ends in `/v1`. It uses HTTPS, or HTTP for `localhost` only, and does not
  follow redirects. Provide credentials at runtime, never in the envelope or
  repository. The returned model is the endpoint's reported model, not the
  requested alias. The idempotency key is sent as `Idempotency-Key`; verify
  that the endpoint actually honors it before relying on replay safety.
* `GitHubIssueAdapter(..., client=...)` accepts only public inline jobs with
  `payload.title` and `payload.body`. The client must implement synchronous
  `get_or_create_issue(idempotency_key, title, body)` and
  `find_pull_request(issue)`. The first returns a JSON-compatible issue and
  must durably serialize creation, reject reuse with different content, and
  reconcile uncertain creation outcomes before retrying. GitHub issue
  creation alone does not provide that guarantee. The second returns a
  JSON-compatible linked pull request with a numeric `number` and ISO-8601
  `created_at`, or `None` while waiting. Re-run the same task to read the PR.
  The adapter records only that public PR metadata in the morning-report
  ledger. Supply and secure a real GitHub client separately; no network access
  or GitHub credentials are built into this adapter.
* `FolderDropAdapter(..., folder=..., character_limit=...)` writes
  `payload.request` verbatim as a plain copy-paste request. The caller must
  supply the actual per-lane limit and a private, existing folder appropriate
  to the task's privacy class. Over-limit requests fail rather than being
  truncated. A completed owner-only file is atomically linked to its UUID
  name; replay compares exact UTF-8 bytes and conflicting content fails.
  A crash may leave a hidden `.handoff-*` temporary file in the private folder;
  remove such files only when no handoff is being written. The folder's
  filesystem must support hard links. This handoff is queued; reading a
  completed response is the caller's job.
* `MCPClientAdapter(..., client=..., tools={kind: tool_name})` calls the
  synchronous client method `call_tool(name, {"envelope": task})`. The
  configured MCP tool must accept that argument schema and enforce write
  idempotency using the envelope key. The client must return a dictionary in
  MCP's tool-result shape (`content`, optional `isError`); wrap async SDK
  clients and convert their result objects as needed. The MCP connection,
  protocol negotiation, authentication and schema checks are the caller's
  responsibility.
* `WebhookAdapter(..., url=..., secret_env=...)` sends the full inline
  envelope as JSON. It signs the exact UTF-8 bytes with HMAC-SHA256 in
  `X-Adapter-Signature` (`sha256=` followed by lowercase hex), and sends the
  UUID in `Idempotency-Key`. The secret is read from the named environment
  variable, never from the envelope or a configuration file. HTTPS is required
  except for localhost HTTP; redirects are refused. Transient transport errors,
  429 and 5xx are retried with exponential backoff. Before enabling retries,
  the receiver **must** durably deduplicate the key, reject changed envelopes
  for the same key, and return success for duplicate deliveries. An ambiguous
  failure can otherwise duplicate work; reconcile before using a backup.
  Supply a `WebhookAdapter` to `create_server(webhook_adapter=adapter)` to
  enable `POST /v1/adapters/webhook/callback`. The callback is a JSON object
  with exactly `id`, `idempotency_key`, `status` (`done` or `failed`) and
  `output` (object), signed over its exact request bytes with the same header.
  Callback bodies are limited to 1 MiB.
  Only known jobs are accepted; identical callbacks are idempotent and changed
  callbacks are rejected. The server binds to localhost; a trusted HTTPS
  reverse proxy is needed for remote engines. Set the engine's callback URL
  separately; it is not added to or read from the task envelope.
  Example engine entries (supply endpoint and secret via the environment):

  ```python
  engines = {
      "n8n": {"url": os.environ["N8N_WEBHOOK_URL"], "secret_env": "N8N_WEBHOOK_SECRET"},
      "node-red": {"url": os.environ["NODE_RED_WEBHOOK_URL"], "secret_env": "NODE_RED_WEBHOOK_SECRET"},
      "activepieces": {"url": os.environ["ACTIVEPIECES_WEBHOOK_URL"], "secret_env": "ACTIVEPIECES_WEBHOOK_SECRET"},
  }
  adapter = WebhookAdapter("webhook-engine", ledger, **engines["n8n"])
  ```

  Configure each workflow to verify the outgoing signature and produce the
  callback contract above; these engines do not necessarily implement it
  natively. One adapter is installed per panel server. The adapter returns
  `queued` until a callback; rerun the same task to read its result. A failed
  callback writes fixed failure metadata, and the next routed execution can
  select a backup. Pending jobs and callback deduplication are process-local,
  not durable: after restart reconcile outstanding jobs with the engine
  before resubmitting. An ambiguous send returns `uncertain` and the router
  stops for reconciliation instead of starting another lane. The controller's `reconcile_failures` safety mode may
  intentionally stop at an uncertain outcome instead of running a backup.
* `AgentFrameworkAdapter(..., driver=...)` uses a pluggable driver with
  `start(job)`, `status(handle)`, `collect(handle)`, `stop(handle)` and
  `stream_status(handle, **options)`. Re-running a task polls it; call
  `adapter.stream_status(idempotency_key)` for status updates and
  `adapter.stop(idempotency_key)` to stop it. `CLIDriver([executable, ...])`
  runs a fixed argument list without a shell, sends the envelope as one JSON
  line on stdin, and reads JSON lines with `status` (`running`, `done` or
  `failed`); a successful terminal `done` event contains an `output` object.
  The process must exit successfully after its terminal event.
  `HTTPDriver(base_url, headers=...)` POSTs JSON to `/start`, `/status`,
  `/result`, and `/stop`. Start receives `{"envelope": job}` and returns
  `{"task_id": "..."}`; the others receive `{"task_id": "..."}`.
  Status returns a `status` field as above and result returns an `output`
  object. Provide any authentication headers at runtime. Start sends the
  envelope's idempotency key; the service must durably enforce it and reject
  conflicting content. Both drivers keep handles in memory: a restart or
  uncertain start, status or result collection requires reconciliation before
  starting or backing up. An uncertain operation stops the router without
  selecting a backup; a definite `failed` status permits the usual fallback.
  CLI programs must implement equivalent durable idempotency when writes are
  possible. A framework with a different protocol needs only a small driver
  implementing the five methods above.
* `FactoryAdapter(..., client=...)` submits public inline jobs to the one
  factory queue. The injected synchronous client implements
  `submit(envelope)`, `depth()`, and
  `result(idempotency_key)`. Submission and result lookup use the envelope
  idempotency key; `submit` must reconcile the same key and reject a replay
  with different payloads rather than duplicate or guess a payload.
  `depth()` reports queue depth and `result()` returns `None`/queued while waiting or a
  JSON-compatible result when done. The client must bind the existing factory
  queue; it must not create a second server or queue. An in-process
  `FactoryApp` implements this client interface in memory; its tickets and
  results do not survive restart. The adapter makes no network calls itself.
  Waiting responses, including status and phase metadata, remain under the
  queued result's `output.result` alongside `output.depth` and `output.ticket`;
  internal factory errors are not copied into the result envelope.

The HTTP, webhook, agent and folder adapters reject unresolved `payload_ref`; resolve
references in a trusted layer before routing. The GitHub adapter rejects them
because this public repository must not receive private content. MCP tools
may handle references only if their client and server are trusted to do so.
Manual lanes are not automatically invoked by the router; after its manual
decision, an authorized caller may create a folder handoff.

## Add another surface

Add a module defining an `Adapter` subclass and implement `_run(task)`.
Validate the surface-specific payload, use `result` for success or queued
results, and raise on errors so `run` logs a fixed failure and enables backup.
Ensure writes are idempotent and do not bypass the router's gates. Configure
the new instance in the executor mapping; add fake-backed tests for success,
failure, replay and privacy, without network access.
