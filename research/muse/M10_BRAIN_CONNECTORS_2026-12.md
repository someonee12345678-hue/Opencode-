# M10 — Brain connectors for n8n and Hermes, behind one swappable adapter

Date: 2026-12-12. Research only; no code run or built.

## Main choice

**Build the brain so it never talks to n8n or Hermes directly. It talks to one small adapter with six calls: `health`, `start`, `status`, `result`, `cancel`, and `list_capabilities`. Behind that adapter sit three plug-ins: an n8n plug-in, a Hermes Agent plug-in, and a plain local plug-in that does the job itself in Python or queues it for later. The brain keeps its own job table (SQLite is fine) as the record of truth.**

Why this order:

1. The end product is not fixed yet. If the brain's core code knows n8n webhook paths, Hermes run IDs, and model-server chat formats, swapping any one of them means rewriting the brain. If only the plug-in knows those things, swapping means writing one new plug-in file.
2. "Hermes" most likely means Nous Research's Hermes Agent (see section 1, confidence about 75%). That agent already speaks two useful languages: an OpenAI-compatible HTTP API with a proper runs API, and MCP as a client. n8n also speaks MCP in both directions and has webhooks plus a REST API. So the adapter does not need exotic glue; it needs to hide which of these ordinary doors each plug-in uses.
3. Both n8n and Hermes can be down, rate-limited, or killed by Android. The brain must keep going. A local plug-in that can always accept a job into a queue, even if it can only do a simple version of the work, is the fallback that makes the other two optional instead of load-bearing.
4. Keep it small and plain. One Python file per plug-in, plain HTTP calls, JSON in and out, no framework. A person should be able to read the whole adapter in one sitting. That is the reviewable-code rule applied here: the adapter is the part Micah's system owns forever, so it must be boring.

Verdict on the whole design versus plain chatbots (ChatGPT, Gemini, DeepSeek, Claude, Muse in a chat window): **win, high confidence.** A chatbot cannot start a workflow at 3 a.m., poll it, cancel it, and fall back to a local queue when a service is down. The adapter is exactly the piece that turns chat-level intelligence into background automation. The chatbots stay useful as the brains *inside* some jobs; they are not a substitute for the connector layer.

One warning up front, because it changes planning: as of the pages read on 2026-12-12, Hermes Agent's own Termux package is described by its docs as currently broken and canary-only, with no stable release yet (https://hermesagent.com/docs/getting-started/termux, read 2026-12-12). And n8n on Termux has a long history of install pain (https://community.n8n.io/t/installation-issue-on-termux/10475, read 2026-12-12; note this is community.n8n.io, outside the preferred site list, used because it is n8n's own community forum). So on Android, plan for the brain plus local plug-in first, with n8n and Hermes as things that may live on a laptop or a small free host and be reached over the network. On a laptop (Windows, macOS, Linux), all three plug-ins can live on the same machine.

The local Qwen4 backup is separate (M13), not repeated here; "local plug-in" means the brain's own queue and built-in jobs.

## 1. Pinning down "Hermes"

There are three real candidates, plus a fourth that is a name collision worth ruling out.

### 1a. Nous Research Hermes Agent — the open-source agent (best fit)

What it is: a self-improving autonomous agent you install and run yourself, built by Nous Research. It has a terminal interface, a messaging gateway (Telegram, Discord, Slack, WhatsApp, Signal, email and more), persistent memory, skills it writes from experience, a built-in cron scheduler, subagents, and tool use. It is model-agnostic: you point it at Nous Portal, OpenRouter, OpenAI, or your own endpoint and switch models with one command (https://github.com/NousResearch/hermes-agent, read 2026-12-12; https://hermes-agent.nousresearch.com/docs, read 2026-12-12).

Licence: MIT, stated in the repo README ("License: MIT"). One flag, not a rejection: forks must use their own Google Cloud OAuth client and must not reuse Nous Research's client ID. That only matters if the brain ships a forked Hermes to other people; using Hermes as-is is fine (https://github.com/NousResearch/hermes-agent, read 2026-12-12).

Where it runs: Linux, macOS, WSL2, and native Windows on a laptop; a small VPS; serverless backends; and Android/Termux on aarch64 devices through a signed APT package. The Termux path is real but, on the day read, the docs say the Termux package "does not work reliably right now," only a canary channel is published, the stable channel returns 404, and Android can suspend or kill background Termux processes even with battery exemptions and wake locks. So: laptop or server today, phone when the stable Termux package lands, and never assume the phone copy stays alive (https://hermesagent.com/docs/getting-started/termux, read 2026-12-12).

How another program talks to it — this is the good news, there are four doors:

- **HTTP API server (best door for the brain).** Turn it on with environment variables, start `hermes gateway`, and it listens on 127.0.0.1:8642 by default. It exposes OpenAI-compatible `POST /v1/chat/completions` and `POST /v1/responses`, plus a Hermes-native runs API: `POST /v1/runs` starts a long job and returns a `run_id`, `GET /v1/runs/{run_id}` polls status and output, `GET /v1/runs/{run_id}/events` streams progress, and there is a stop control for runs. `GET /health` is a cheap liveness check and there is an authenticated readiness check. Runs accept an `Idempotency-Key` header so a retry after a network hiccup returns the original run instead of starting the work twice; keys are kept for 24 hours. Auth is a bearer key the operator sets. This maps almost one-to-one onto the adapter's six calls (https://hermesagent.com/docs/user-guide/features/api-server, read 2026-12-12; note hermesagent.com is the host the official docs index links to).
- **MCP client.** Hermes connects to external MCP tool servers, local stdio or remote HTTP, with per-server tool filtering. Notably, its docs give a worked example of connecting Hermes to n8n's official instance-level MCP server over HTTP with browser OAuth, no n8n API key needed. So Hermes can drive n8n directly if the brain ever wants that path; the adapter design below still prefers the brain holding the reins (https://hermesagent.com/docs/user-guide/features/mcp, read 2026-12-12).
- **CLI.** `hermes` for chat, `hermes gateway`, `hermes model`, `hermes doctor`, and a one-shot mode that community wrappers use (`hermes -z "<prompt>"`). A small community project, hermes-subagent-mcp, wraps exactly that CLI call as a single MCP tool, `hermes_delegate`, in one dependency-free Python file — a good model for how thin a plug-in can be, though its full-auto `--yolo` mode is a safety flag: a delegated task can run shell commands and edit files without asking (https://github.com/ardha27/hermes-subagent-mcp, read 2026-12-12).

Verdict versus plain chatbots: **win, high confidence.** A chatbot answers; Hermes Agent runs unattended on your own machine, remembers across sessions, schedules its own jobs, uses tools, and — the part that matters here — exposes a runs API a controller can start, poll, and stop. No plain chatbot offers that.

### 1b. The Hermes models (Hermes 3 and Hermes 4) — a model, not an agent

What they are: open-weight language models from Nous Research, fine-tuned for instruction following, reasoning, structured JSON output, and function/tool calling. Hermes 4 14B is based on Qwen3-14B; Hermes 4 70B and 405B are based on Llama-3.1; Hermes 3 models are Llama fine-tunes in sizes from 3B up (https://huggingface.co/NousResearch/Hermes-4-14B, read 2026-12-12; https://huggingface.co/NousResearch/Hermes-4-70B, read 2026-12-12; https://huggingface.co/NousResearch/Hermes-3-Llama-3.2-3B/blob/main/README.md, read 2026-12-12).

Licence: it depends on the size, because the base models differ. Hermes 4 14B's card metadata says Apache-2.0 (https://huggingface.co/NousResearch/Hermes-4-14B/blob/main/README.md, read 2026-12-12). Hermes 3 3B's card says `license: llama3` (https://huggingface.co/NousResearch/Hermes-3-Llama-3.2-3B/blob/main/README.md, read 2026-12-12). The exact licence metadata for Hermes 4 70B/405B was **NOT CHECKED** — the card text opened did not include the metadata block — so check the card before shipping those sizes anywhere. Personal use on your own machine is the easy case either way; the flag is about redistribution and product use.

Where they run: a model is weights, not a program. Something must serve it. The cards point at Transformers for trying it, vLLM or SGLang for production serving (both have Hermes tool-call parsers), FP8 variants, and GGUF variants for llama.cpp-style local runners. A 3B or quantized small model can plausibly run on a phone or modest laptop; 14B wants a decent laptop; 70B and up want a server or a hosted provider. The cards also list hosted inference providers (Nous Portal and others) — paid routes, flagged, with the free path being self-hosting a size that fits (same three Hugging Face links as above, read 2026-12-12).

How another program talks to it: through whatever serves it. In practice that means an OpenAI-compatible chat endpoint (`/v1/chat/completions` with a `messages` array and optional tool definitions), because that is what vLLM, SGLang, llama.cpp servers, and hosted providers all speak. The model itself has no job queue, no cancel, no health endpoint, no memory between calls. The adapter plug-in for a model must fake the job lifecycle: `start` sends the request and holds the result, `status` is "running" until the HTTP call returns, `cancel` means closing the connection and hoping the server stops, `health` means asking the server for its model list. That works, but it is a thinner fit than Hermes Agent's real runs API.

Verdict versus plain chatbots: **toolbox, medium confidence.** A local Hermes model adds privacy, offline use, and no per-call cost, and its tool-calling training is genuinely aimed at agent work. But as a *connector target* it is just another model endpoint; ChatGPT/Gemini/Claude-class hosted models will usually be stronger per call. Keep it as a swappable worker behind the adapter, not as the thing the brain is built around. Note this overlaps the separate local-model backup item; the point here is only that "Hermes the model" plugs in through the same OpenAI-compatible door as any other model.

### 1c. Other things called Hermes in automation

- **Meta's Hermes JavaScript engine.** A JavaScript engine for React Native, MIT licensed, runs on Android as part of apps. It is not an agent, not automation, and has no API a brain would call for jobs. Ruled out, but worth naming because searches for "Hermes Android" hit it constantly (https://github.com/meta/hermes, read 2026-12-12). Verdict: **loser** for this purpose, high confidence — wrong tool entirely, though a fine engine for its own job.
- **Community wrappers around Hermes Agent** are ways to reach 1a, not separate meanings. Copy the thin one-file pattern; write your own so safety switches are yours (https://github.com/ardha27/hermes-subagent-mcp, read 2026-12-12). Verdict: **toolbox, medium confidence.**

### Which Hermes fits Micah's words?

"We're going to have to work with n8n or Hermes… automated, doing things in the background, maintaining itself." That is a description of an agent runtime sitting next to a workflow engine, not of model weights and not of a JavaScript engine. **Best fit: Hermes Agent (1a), confidence about 75%.** The remaining 25% is mostly "Hermes the model as the local brain's model" (1b), which the adapter covers anyway through the model plug-in. The design below therefore treats Hermes Agent as the primary Hermes, keeps a model plug-in for 1b, and ignores 1c except as a warning label. If Micah meant the model, nothing in the adapter changes; only which plug-in gets built first.

## 2. n8n: how an outside controller drives it

n8n is a workflow automation tool: you draw workflows from nodes, and triggers start them. The brain is an outside controller, so the question is which doors n8n offers a program.

### Webhook trigger — the main "start a job" door

A Webhook node turns a workflow into an HTTP endpoint. Publish the workflow and the production URL is live; the test URL only listens while you are building in the editor. The brain sends a POST with a JSON body, the workflow runs with that body as input. The node can reply immediately ("Workflow got started"), when the last node finishes (returning that node's data, which makes the workflow act like a small API), through an explicit Respond to Webhook node, or as a stream. Authentication options are Basic, Header, JWT, n8n User Auth (OAuth2), or None — never None outside loopback. Maximum payload is 16 MB by default (https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook, read 2026-12-12).

For the adapter: use "respond immediately" for long jobs so the brain is not holding an HTTP connection open, and have the workflow's last step either call back to the brain or write its result somewhere the brain polls. Use "when last node finishes" only for short jobs where waiting is fine. Either way, the brain generates the job ID and puts it in the payload, because the webhook reply alone is not a durable job record.

### REST API — the "check, stop, and manage" door

n8n's public REST API lets a program do what the GUI does: list and read workflows, read executions, retry a failed execution, stop a running one. It is available on all self-hosted editions (and on paid n8n Cloud plans, not the free trial). Auth is an API key sent in the `X-N8N-API-KEY` header, created in settings with a label and expiry; from n8n 2.14.0 keys can be scoped (for example `execution:read`, `execution:list`, `execution:stop`) on all plans, and the docs say to choose the minimum scopes needed. Supported POSTs accept an idempotency key so retries do not double-run (https://docs.n8n.io/api/, read 2026-12-12; https://docs.n8n.io/connect/n8n-api/authentication.md, read 2026-12-12).

Important limit, stated plainly: the REST API manages workflows and executions; starting a specific workflow with a payload is the webhook's job (or the MCP tools below). So the n8n plug-in is webhook-to-start plus API-to-check-and-stop. That pairing is normal and is what community MCP wrappers do too.

### MCP in both directions

- **n8n as MCP server.** The MCP Server Trigger node exposes n8n tools and workflows to MCP clients over a URL, using SSE or streamable HTTP (not stdio), with bearer, header, or OAuth2 auth. Clients list tools and call them one at a time; a Custom n8n Workflow Tool node exposes a whole workflow as one tool. There is also instance-level MCP, which Hermes' docs use to connect Hermes to n8n (https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-langchain.mcptrigger.md, read 2026-12-12; https://hermesagent.com/docs/user-guide/features/mcp, read 2026-12-12). The exact instance-level tool list was **NOT CHECKED** in n8n's own docs for this file; the Hermes page confirms it exists, needs an owner/admin to enable it, and that some tools modify or run workflows.
- **n8n as MCP client.** The MCP Client Tool node lets an n8n AI agent call tools on an external MCP server, with bearer, header, or OAuth2 auth and the ability to include all, selected, or all-except tools (https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.toolmcp, read 2026-12-12). This matters because it means an n8n workflow can call the brain's own tools if the brain ever exposes an MCP server — a clean way for workflows to ask the brain for things instead of duplicating logic.

For the adapter, MCP is a good *capability* door (discover what tools/workflows exist) and a reasonable start door for short tool-like jobs. Webhook plus REST remains the better *job* door because executions have IDs, history, retry, and stop.

### Queue mode — only when scale demands it

In regular mode one n8n process does everything. In queue mode a main instance receives triggers and webhooks, Redis queues executions, and worker processes run them; you scale by adding workers. Workers and webhook processors must share the same database, Redis, encryption key, and version; running queue mode on SQLite is not supported, so it means PostgreSQL. Health endpoints exist for workers when enabled (https://docs.n8n.io/deploy/host-n8n/configure-n8n/scaling/enable-queue-mode, read 2026-12-12).

For one brain, queue mode is overkill: the brain already queues jobs and can drip-feed n8n. Revisit only on a server with parallel workflows; then route `/mcp*` to a single webhook replica or MCP connections break (https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-langchain.mcptrigger.md, read 2026-12-12).

### Where n8n runs: Termux, laptop, or small free host

- **Laptop (Windows/macOS/Linux):** the comfortable home. Self-hosted n8n in Docker or via Node, bound to loopback, brain talks to `http://127.0.0.1:5678`. No public exposure needed if brain and n8n share the machine.
- **Android/Termux:** possible in the sense that people have done it, fragile in the sense that installs break on native dependencies (the long-running community thread is mostly SQLite build failures, fixed eventually with extra packages, with a later report that localhost worked) (https://community.n8n.io/t/installation-issue-on-termux/10475, read 2026-12-12). Add Android killing background processes and a Node process competing with the brain for half a phone's RAM, and the honest rating is: try it as a bonus, never depend on it. The brain on the phone should treat n8n as a remote service that may or may not answer.
- **Small free host:** the community thread itself points at Oracle Cloud's free tier as the escape hatch from Termux pain (same link as above). Current free-tier terms, capacity, and whether a card is required were **NOT CHECKED** against Oracle's own pages for this file, so treat "free host" as a flagged option to verify before relying on it, with the laptop as the no-cost default that needs no one's permission. Any hosted n8n must be reached over HTTPS with header auth on webhooks and a scoped API key; never expose an unauthenticated webhook to the internet.

Verdict versus plain chatbots: **win, high confidence** for n8n as the workflow arm. Chatbots cannot hold credentials for fifty services, run on a schedule, retry a failed step, and keep an execution history. n8n's weakness is the opposite: it is plumbing, not judgement. The brain supplies judgement; n8n supplies hands.

### Licence: Sustainable Use Licence and personal use

Self-hosted Community n8n is free under the Sustainable Use Licence (SUL). It is source-available, not OSI open source. n8n's own FAQ says you can use the community version for personal projects, learning, or research, and to help run your business, as long as workflows are only created or modified by you or people in your organisation. You can use n8n behind the scenes in your own product where users trigger automations you built. What you cannot do without a commercial licence: host n8n as a service for clients to build workflows, or let external end users build or configure their own workflows through your product — and n8n explicitly says that test is medium-neutral, covering a custom UI, the API, MCP, or an AI agent acting for the user. Triggering or executing pre-built workflows via API or webhooks is fine (https://docs.n8n.io/n8n-community-license/community-license/license-faq/, read 2026-12-12; https://support.n8n.io/article/can-i-use-your-license-for-my-use-case, read 2026-12-12).

What that means for the brain, in plain words: Micah running n8n for himself, with the brain triggering workflows Micah (or his agents, for him) built, sits inside the free licence. The line to watch is a future product where *other people* design their own automations on Micah's n8n, even through the brain's interface or an agent acting for them — that is the commercial-licence case. Flag it now, design so workflow-building stays with the owner, and the free path holds. This is a summary of n8n's published guidance, not legal advice; n8n gives a licence contact email for doubtful cases (same two links as above).

## 3. One swappable adapter: what real projects do, and the sketch

### Real projects that put unlike things behind one interface

- **LiteLLM** puts 100+ model providers behind one OpenAI-format interface, as a Python library or a self-hosted gateway proxy, with virtual keys, spend tracking, load balancing, and fallbacks; it has also grown MCP-gateway and A2A features. Lesson for the brain: the OpenAI chat format is the de-facto common plug for *models*, and a thin proxy with fallback routing is a proven shape. Flag: it is a big, fast-moving project; copy the idea (one format, fallback list) in plain code before adopting the whole gateway on a half-machine budget (https://github.com/BerriAI/litellm, read 2026-12-12). Verdict: **toolbox, high confidence** — the pattern is a win, the full product is more than v1 needs.
- **czlonkowski/n8n-mcp** is a community MCP server (MIT) that lets AI assistants operate any n8n instance: read failed executions, edit and validate workflows, test them through their webhook/form/chat triggers, manage credentials, using n8n's public API and optionally n8n's built-in MCP server as a second backend — one MCP face, two backends. Lesson: even people whose whole job is "operate n8n" put a translation layer in front and keep the API key inside that layer. Flag: it can change real workflows; its own README says test on copies first and limit what the assistant can do. The brain's plug-in should be far narrower: start, check, stop, never edit (https://github.com/czlonkowski/n8n-mcp, read 2026-12-12). Verdict: **toolbox, medium confidence** — study it, do not hand it the keys.
- **hermes-subagent-mcp** (above) shows the smallest useful adapter: one file, one tool, wraps a CLI. Lesson: a plug-in can be tiny and still be the seam that makes swapping possible (https://github.com/ardha27/hermes-subagent-mcp, read 2026-12-12). Verdict: **toolbox, medium confidence.**
- **A2A (Agent2Agent)** is an open protocol (Apache-2.0, Linux Foundation, contributed by Google) for agents built on different frameworks to discover each other via Agent Cards and collaborate on long-running tasks without exposing internal state, over JSON-RPC/HTTP with streaming and push notifications. Lesson: the industry answer to "agent job lifecycle" is a task with an ID, states, and artifacts — which is exactly the shape the brain's adapter should use internally, even if v1 speaks it to nobody else. Adopting full A2A now would be premature; borrowing its task shape is free (https://github.com/a2aproject/A2A, read 2026-12-12). Verdict: **toolbox, medium confidence** — borrow the shape, skip the protocol until another agent needs to talk to the brain.
- **MCP itself**, as used by both n8n and Hermes above, is the common plug for *tools*: list tools, call a tool, get a result. Lesson: expose the brain's own capabilities as MCP tools later if other agents should call them; inside the brain, MCP is one transport a plug-in may use, not the adapter itself, because MCP tool calls are usually short request/response and the brain needs durable jobs with cancel and fallback (https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-langchain.mcptrigger.md, read 2026-12-12; https://hermesagent.com/docs/user-guide/features/mcp, read 2026-12-12). Verdict: **win as a tool plug, high confidence; toolbox as the whole adapter.**

### The adapter sketch

The brain owns a job table. Every job row has: brain job ID, kind of work, input JSON, state (`queued`, `running`, `waiting`, `done`, `failed`, `cancelled`, `unknown`), which plug-in is running it, that plug-in's own ID (n8n execution ID, Hermes run ID), attempts, deadline, and result JSON. The adapter is six calls; every plug-in implements all six, honestly reporting what it cannot do.

- `health()` → `{ok, detail, checked_at}`. Cheap, cached for a few seconds, never starts work.
- `list_capabilities()` → the named jobs/tools this plug-in can run, with a one-line description each. Lets the brain route by name ("send_report" → n8n, "research_topic" → Hermes) and lets a new plug-in announce itself.
- `start(job)` → accepts the brain's job ID and input, returns the plug-in's ID. Must be safe to retry: the brain passes its job ID as the idempotency key wherever the other side supports one.
- `status(plugin_id)` → one of the brain's states, plus progress text if any.
- `result(plugin_id)` → final output JSON (or a pointer to a file for large output), plus usage/cost numbers if the plug-in reports them.
- `cancel(plugin_id)` → best-effort stop; returns whether the other side confirmed, refused, or cannot cancel. The brain marks the job cancelled locally regardless, and ignores late results.

Input/output stay small JSON (under ~1 MB); files move by path/URL reference, never in the payload.

### Adapter mapping table

| Adapter call | n8n plug-in | Hermes Agent plug-in | Hermes model plug-in (any OpenAI-compatible server) | Local plug-in (brain itself) |
|---|---|---|---|---|
| `health` | GET the instance root or list one workflow via API with scoped key; treat 401 as "up but key wrong" | `GET /health`, plus authenticated readiness check when available | `GET /v1/models` on the model server | Always ok; reports queue depth and machine headroom |
| `list_capabilities` | Configured list of workflow names/paths the owner published for the brain; optionally MCP tool list | Configured list of task kinds; optionally `/v1/skills` and `/v1/toolsets` discovery | The model names the server reports | Built-in job kinds registered in code |
| `start` | POST JSON (with brain job ID) to the workflow's production webhook, header auth, respond-immediately; record execution ID when known | `POST /v1/runs` with input, instructions, `Idempotency-Key` = brain job ID; record `run_id` | `POST /v1/chat/completions` in a worker thread; the HTTP call *is* the job | Insert into brain job table as `queued`; a worker picks it up within concurrency caps |
| `status` | `GET /api/v1/executions/{id}` with `execution:read` scope; map n8n states to brain states | `GET /v1/runs/{run_id}`; map completed/failed/cancelled/interrupted/unknown | Thread alive = running; finished = done/failed | Read the job row |
| `result` | Execution data via API, or the workflow's callback/write-back the brain polls | `output` and `usage` from the run status response | The chat completion text, parsed as JSON if the job asked for JSON | Result JSON stored on the job row |
| `cancel` | `POST` stop execution via API (`execution:stop` scope); confirm by re-reading status | Run stop control; confirm by polling status to a terminal state | Close the HTTP connection; mark cancelled locally; server may still finish unseen | Set state cancelled; worker checks before each step and stops |


### Half-machine limits, laptop and phone

The brain detects what it is on (OS, CPU count, RAM, battery/charging, thermal pressure where available) and picks a profile, using about half the machine as the ceiling for brain plus plug-ins together:

- **Concurrency:** laptop profile, at most 2 heavy jobs at once (for example one Hermes run and one n8n workflow), plus light polling. Phone profile, 1 heavy job at a time, and none while battery is low and not charging, except health checks and queue bookkeeping.
- **Polling:** status checks back off — every few seconds at first, then 15–30 seconds, then a minute — instead of hammering. Polling is cheap but wake-ups cost battery.
- **Memory:** payload caps as above; results stored to disk/SQLite, not held in RAM; model plug-in only enabled when the detected RAM fits the model with room to spare.
- **Time:** every job gets a deadline. A job that passes it is cancelled through the adapter and marked failed with the reason, so a hung workflow or agent cannot squat on the machine forever.
- **Placement:** if n8n or Hermes is on another machine (laptop while brain is on phone, or a free host), the same plug-ins work over HTTPS; only the base URL and auth change. That is the payoff of the adapter: placement becomes configuration, not code.

## 4. What breaks, and the solution for each

**Rate limits.** n8n's public API can rate-limit per API key (from n8n 2.47.0, off by default, admin-enabled; defaults 1,200 reads and 600 writes per minute across endpoints, with `429` responses carrying `Retry-After` and rate-limit headers). The brain will not naturally hit those numbers if it polls with backoff, but the handling must exist: on `429`, wait `Retry-After` plus a small random delay, slow polling when remaining counts run low, and never retry a POST without an idempotency key (https://docs.n8n.io/connect/n8n-api/rate-limits.md, read 2026-12-12). Model providers and Hermes' own provider will have their own limits; the plug-in treats `429` the same way everywhere — back off, queue, and if the wait is long, fall back (below) rather than spin. Solution built in: one shared backoff helper in the adapter, per-plug-in concurrency caps, and jobs that wait in the brain's queue instead of in a retry loop.

**Auth tokens kept out of files.** The rule: no token in code, task files, workflow JSON exports, logs, or chat. Tokens live in the operating system's credential store where available, or in environment variables injected at start; config files hold only references like `${N8N_API_KEY}` — which is exactly how Hermes' MCP config keeps secrets out of `config.yaml`, resolving `${VAR}` from the environment at connect time (https://hermesagent.com/docs/user-guide/features/mcp, read 2026-12-12). Where a tool insists on its own env file (Hermes' `~/.hermes/.env` for its API key), that file sits outside any repo, readable only by the owner account, and is treated as a secret, not a document. Use least privilege everywhere: n8n API keys scoped to read/list/stop executions only (no workflow create/update/delete for the brain's key), webhook header auth with a long random value, Hermes API server bound to loopback unless it must be reached remotely, and then only over HTTPS or a private network. Rotate on suspicion; the adapter reads tokens at start, so rotation is "update store, restart brain," not a code change. Also scrub: job inputs, results, and logs must never echo headers; n8n's newer webhook node already hides the auth header in its output, which is the right instinct to copy (https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook, read 2026-12-12).

**n8n down.** Health check fails or webhook POST times out. The brain does not lose the job: it stays `queued` in the brain's table with a retry time, other plug-ins keep working, and jobs that only n8n can do wait. If the wait passes the job's deadline, the brain marks it failed with "n8n unreachable" and reports, instead of pretending. When n8n returns, queued jobs drain at the concurrency cap, not all at once. Solution: brain-owned queue plus deadlines, so n8n is a worker, never the record keeper.

**Hermes down or restarted.** Same queue behaviour, plus the `unknown` state above: a run whose owner restarted mid-turn may or may not have done the work. The brain must not blindly re-run it if the job had side effects (sent a message, edited files). Rule: jobs declare whether they are safe to retry. Safe jobs re-queue automatically; unsafe jobs park in `unknown`/`waiting` for a human decision, with everything known written on the job row. Hermes' idempotency keys make exact retries of `start` safe for 24 hours, which covers the common "did my start request land?" case (https://hermesagent.com/docs/user-guide/features/api-server, read 2026-12-12).

**Model provider out of credits or down.** The model plug-in fails fast on auth/quota errors instead of retrying; the brain routes the job to the next plug-in in that job kind's fallback list (another model endpoint, Hermes with a different provider, or the local plug-in's simple version), and records which lane actually ran it. This is the LiteLLM fallback idea in miniature, in plain code (https://github.com/BerriAI/litellm, read 2026-12-12).

**Android kills everything.** Assume it. The brain's job table is on disk, states are written before and after each external call, and on restart the brain reconciles: `running` jobs get a status check against their plug-in; unreachable plug-ins leave jobs `waiting`; nothing is silently dropped or double-run without the retry-safety rule above. Hermes' Termux docs warn plainly that background processes can be suspended or terminated despite exemptions (https://hermesagent.com/docs/getting-started/termux, read 2026-12-12), so the phone profile treats every external service as intermittent and the local queue as the truth.

## Risks, in one place

- **Hermes meaning risk:** if Micah meant the model, not the agent, the first plug-in built is the wrong one — mitigated because both plug-ins are in the design and the adapter does not change. Confidence in the agent reading: about 75%.
- **Termux risk:** Hermes Agent's Termux package was broken/canary-only on the day read, and n8n on Termux is historically fragile. Phone-first plans must lean on the local plug-in and remote services until that changes.
- **Licence risk:** n8n SUL is fine for personal/owner use; letting other people build workflows through the brain would need a commercial licence. Hermes model licences vary by size; check the exact card before redistribution. Hermes Agent is MIT with an OAuth-client caveat for forks.
- **Safety risk:** an agent plug-in with shell and file tools, run full-auto, can do real damage on a real machine. The brain should give Hermes the narrowest toolsets per job kind, prefer worktree/sandbox options for file work, and keep approval-required actions out of unattended jobs until trust is earned. The community wrapper's `--yolo` default is a warning, not a template (https://github.com/ardha27/hermes-subagent-mcp, read 2026-12-12).
- **Token risk:** one leaked n8n API key or webhook secret can trigger workflows or read executions. Scoped keys, loopback binding, header auth, no tokens in files or logs, rotation path rehearsed.
- **Half-machine risk:** n8n plus Hermes plus a local model can exceed half a laptop and most of a phone. The profiles and caps in section 3 are not optional garnish; they are what keeps the brain a good neighbour on its own machine.
- **NOT CHECKED items:** exact Hermes 4 70B/405B licence metadata (card text opened lacked it); current Oracle Cloud free-tier terms and capacity; n8n instance-level MCP exact tool list in n8n's own docs; whether current n8n installs cleanly on current Termux (only older community reports read); Hermes Portal pricing; real RAM/CPU numbers for any specific machine. Each has a stated fallback above so none of them blocks building the adapter.

## Sources opened

All read 2026-12-12. Search snippets were used only to find pages, never as evidence.

1. https://github.com/NousResearch/hermes-agent
2. https://hermes-agent.nousresearch.com/docs
3. https://hermesagent.com/docs/user-guide/features/mcp
4. https://hermesagent.com/docs/user-guide/features/api-server
5. https://hermesagent.com/docs/getting-started/termux
6. https://huggingface.co/NousResearch/Hermes-4-14B
7. https://huggingface.co/NousResearch/Hermes-4-14B/blob/main/README.md
8. https://huggingface.co/NousResearch/Hermes-4-70B
9. https://huggingface.co/NousResearch/Hermes-3-Llama-3.2-3B/blob/main/README.md
10. https://github.com/meta/hermes
11. https://support.n8n.io/article/can-i-use-your-license-for-my-use-case
12. https://docs.n8n.io/n8n-community-license/community-license/license-faq/
13. https://docs.n8n.io/deploy/host-n8n/configure-n8n/scaling/enable-queue-mode
14. https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.toolmcp
15. https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-langchain.mcptrigger.md
16. https://docs.n8n.io/api/
17. https://docs.n8n.io/connect/n8n-api/authentication.md
18. https://docs.n8n.io/connect/n8n-api/rate-limits.md
19. https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook
20. https://community.n8n.io/t/installation-issue-on-termux/10475 (outside preferred list; n8n's own community forum, used for Termux install history)
21. https://github.com/BerriAI/litellm
22. https://github.com/czlonkowski/n8n-mcp
23. https://github.com/ardha27/hermes-subagent-mcp
24. https://github.com/a2aproject/A2A

Domains: github.com, hermes-agent.nousresearch.com, hermesagent.com, huggingface.co, support.n8n.io, docs.n8n.io, community.n8n.io.
