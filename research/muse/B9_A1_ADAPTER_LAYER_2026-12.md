# B9 A1 — One small adapter layer for every interface kind
Date checked: 2026-12-12. Spec/research only; no third-party code run.

## Verdict
- **Win** vs plain chatbots and vs bespoke glue per tool: one task schema
  + three transports covers panel, laptop brain, phone assistant and
  outside engines. Confidence: high — it reuses proven standards (MCP,
  OpenAI-compatible HTTP) instead of inventing a protocol.
- Builds on B1 PR#467, B3 PR#469, R16 PR#392, free providers PR#466 —
  **NOT CHECKED** this run, not redone. Change now: adapter must serve
  two local nodes with different privacy classes, not just cloud APIs.

## The spec (small on purpose)
One **task envelope**, JSON, versioned (`adapter/1`):
```json
{"id":"uuid","kind":"chat|code|scrape|health|control|report",
 "target":"panel|laptop|phone|any","privacy":"kid|micah|public",
 "payload":{},"payload_ref":null,"priority":5,
 "idempotency_key":"uuid","deadline":null,"approval":"none|panel|micah",
 "reply_to":"queue|webhook|issue","created":"ISO-8601","sig":"..."}
```
Result envelope: `{"id","status":"done|failed|queued|needs_approval",
"output":{},"output_ref":null,"model":"exact-model-id","usage":{},
"not_checked":[],"error":null}` — model id always truthful (see L1:
never label a stand-in as Qwen4), NOT CHECKED always explicit.
Rules: privacy class gates routing; payloads over 64 KB by reference;
every write idempotent; signed envelopes between panel and nodes;
unknown kinds rejected, never guessed.

## Three transports, same envelope
1. **Local HTTP (default):** OpenAI-compatible model endpoint
   (`/v1/chat/completions`, `/v1/models`) for brains; `/adapter/v1/tasks`
   for jobs. Loopback on laptop, paired-TLS on LAN. Runtimes such as
   Ollama/llama.cpp already expose the OpenAI shape locally, so brains
   swap without panel changes. (Qwen4 card itself shows the OpenAI
   client pattern against `http://localhost:8000/v1`.)
   https://huggingface.co/Qwen/Qwen4-35B-A3B?inference_api=true&inference_provider=primeintellect (2026-12-12)
2. **MCP:** for tool/context interfaces. Verified firsthand: MCP is
   JSON-RPC 2.0, host/client/server roles, server features = resources,
   prompts, tools; stateless per-request metadata in current draft;
   HTTP authorization framework, stdio retrieves credentials from env.
   https://modelcontextprotocol.io/specification/draft/basic (2026-12-12)
   Adapter maps: task kind → MCP tool call, payload schema → JSON Schema
   2020-12, result envelope → tool result. Panel = MCP host, nodes and
   outside engines = MCP servers (or clients, for agent frameworks).
3. **Webhook/queue (async/remote):** POST envelope, reply by webhook,
   GitHub issue, or poll. Covers automation engines and app surfaces
   that cannot hold a connection (phone asleep, laptop lid closed).

## Interface kinds — examples, not limits
- **Automation engines (e.g. n8n):** verified pattern — n8n can act as
  MCP server per-workflow (MCP Server Trigger) or instance-level, and
  as MCP client tool; also plain webhooks. Licence flag: self-host
  Community is free but under Sustainable Use License (fair-code, not
  OSI open source) — fine for own use, check before redistributing.
  https://n8ndocs.sitemirror.store/advanced-ai/accessing-n8n-mcp-server/ (2026-12-12, mirror of n8n docs; docs.n8n.io direct NOT CHECKED)
  Adapter use: n8n workflow = one `kind` handler; envelope in/out via
  webhook or MCP trigger. Free path: self-host; paid: n8n Cloud.
- **Agent frameworks (e.g. Hermes):** Hermes Agent (Nous Research),
  MIT-licensed, model-agnostic agent runtime with tools/MCP/memory —
  verified via repo-linked sources; official repo page itself
  NOT CHECKED firsthand this run (search results only).
  https://github.com/NousResearch/hermes-agent (named in sources, 2026-12-12)
  Adapter use: Hermes as a `target` node or as phone/laptop harness;
  envelope maps to its task/skill calls; its memory stays node-local
  and inside the privacy class. Owner-only models never in kid routes
  regardless of framework; legal never to DeepSeek; Gemini free tier
  never for kid profile — enforced in adapter routing, not prompts.
- **MCP servers/clients:** any MCP tool becomes an adapter handler by
  declaring kind + input schema; any MCP host can call panel/nodes.
- **APIs/webhooks:** REST handler = envelope POST + result poll/webhook;
  auth per-handler, secrets in node keystore, never in envelope.
- **App surfaces:** chat UI, tray app, phone app, GitHub issue = thin
  envelope producers/consumers; no business logic in surfaces.
- **Local runtimes:** Ollama/llama.cpp/LiteRT-LM-class servers behind
  `/v1`; runtime swap = config change, envelope unchanged.

## Real projects that already do pieces of this
MCP (protocol, above); OpenAI-compatible local endpoints (Ollama,
llama.cpp — secondary comparison read, official docs NOT CHECKED:
https://indexagentica.com/compare/local-llm-servers-for-agents/ 2026-12-12);
n8n MCP trigger/client (above); Hermes Agent (above). Nobody ships
exactly this envelope — that is the point: ~200 lines of plain,
reviewable code (schema + 3 transports + router), no AI in the adapter.

## Routing and safety in the adapter
Router checks, in order: signature → privacy class vs target → approval
requirement → capability (node advertises kinds/models) → budget
(Copilot credits, C1) → queue. Fail closed: unknown privacy, unsigned
control job, or kid job aimed off-laptop = rejected + logged.
Blockers/solutions: MCP spec still moving (pin revision, envelope
insulates panel); n8n licence (self-host own-use OK, flag in docs);
framework churn (Hermes fast releases — pin version, adapter tests);
phone asleep (queue + wake window, honest ETA).

## Verdict detail
Win for panel/laptop/phone coherence; toolbox for n8n/Hermes (adopt as
handlers, don't rebuild panel inside them); loser: inventing a new
RPC protocol or per-tool bespoke glue — rejected. Confidence high.

## NOT CHECKED
B1/B3/R16/PR#466 contents; docs.n8n.io direct; Hermes official repo/
docs firsthand; Ollama/llama.cpp official docs; MCP stable (non-draft)
revision differences. No code run, no keys, public sources only.

## Conformance tests (plain code, no AI)
Envelope schema round-trip; privacy routing matrix (kid/micah/public ×
panel/laptop/phone/cloud); idempotency replay; signature reject;
MCP tool mapping; webhook retry; offline queue sync. A handler passes
only if all routing tests pass — GRAY means not done.
