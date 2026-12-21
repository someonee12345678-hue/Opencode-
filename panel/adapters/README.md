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
exception messages. The router's outer `done` status means the executor ran;
inspect `result.status`: `queued` is not a completed job. A quality check can
add `passed: false` to cause fallback.

## Surfaces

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

The HTTP and folder adapters reject unresolved `payload_ref`; resolve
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
