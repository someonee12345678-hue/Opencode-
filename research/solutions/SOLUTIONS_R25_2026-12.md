# R25 — Whole-system fit vs Micah's standing requirements (2026-12)

Issue: Opencode- #462 bundle B3 item 4 (old #422), as named in the task. Map rows named in the task: S1, S2, S7, S8. Their exact wording was not in
the brief and was not opened here, so the tie is recorded as instructed and the wording is NOT CHECKED, the same way R24 handled D13/D17. Date read
for every link below: 2026-12-12. Method: browser.search first, then browser.open firsthand; repository existence, stars and latest commit date were
verified through the GitHub connector (search_repositories + list_commits) on 2026-12-12. A search snippet alone does not count as evidence; where a
claim rests on a secondary page, that page is named. No secrets, no personal data, no case data; made-up examples only. Price, licence or difficulty
never drops a pick by itself: each is flagged, with a free path or a copy-the-idea path. Plain reviewable code is preferred over AI (RULEBOOK
preference 9).

Built on the three finished bundle files in this folder, read first: R20 (kid-safety evals: fail-closed gate, frozen made-up suite, thresholds set
before the run), R21 (harness tax: lean runner, bulk reader, cache-and-cost meter; OpenHands already rated toolbox there), R24 (phone-first PWA:
sources first, offline shell, compact cards). R25 does not redo those; it asks whether any existing platform, taken whole, fits the standing
requirements better than the current design, and what to copy where it does.

## Requirements source, read firsthand

All three named files were read in full through the GitHub connector on 2026-12-12; none failed, so nothing in this section is invented:

- `apccs plan/RULEBOOK.md` — "Owner's standing preferences" 1–17 (consolidated 2026-11-19), then 18, 19–25, 26–30, and rules 31–35, plus later rules
  36–37 and corrections, which the file itself appends. The task named 1–35; the file now runs past 35, and the later text is noted where it matters.
- `apccs plan/SYSTEM_MAP.md` — Claude, 2026-11-19, with dated notes to 2026-11-24.
- `apccs plan/FAILSAFE.md` — Claude, 2026-11-27, with same-day updates and DeepSeek critic gaps.

The nine requirements in the task, tied to the rulebook lines they come from:

- **A. Fully automatic, no owner taps.** Preferences 1 (no pulls, merges, handoffs or copy-paste by the Owner), 3 (never hand work back), 27
  (questions don't go to Micah), 28 (he doesn't review each job), 35 (Owner gets only decisions, logins, money, passwords). Known exception, stated in
  the file: protected files need his tap.
- **B. Events, not clocks.** Preference 19: next step starts the moment the last finishes, from own triggers; a clock is only a backup for a missed
  event; the one daily email is the only planned clock.
- **C. Every part failsafe, stalls reported at once.** Rule 32 (every part has a failsafe row in FAILSAFE.md before it is live; system switches to the
  takeover by itself), preference 2 (a real problem reported the same day, with what was tried), rule 35 fallback ladder, rule 37 usage ledger so
  routing knows before a bot breaks.
- **D. $0 free routes.** Preference 11 ("I am not paying for API key use something instead"), hard limit "$0: no paid spend, no browser automation of
  AI apps, no shared logins, no extra accounts". SYSTEM_MAP restates it as "$0 beyond his three AI subscriptions".
- **E. Phone first.** Preference 16: everything works on his Android phone, on a free server, or both. SYSTEM_MAP: phone only (Nothing Phone 3).
- **F. Plain code before AI.** Preference 9; SYSTEM_MAP: "plain code first with AI only when needed"; the auto-merge gate and tests are already plain
  software with no AI.
- **G. One memory across AIs.** Preferences 4 (never make him repeat himself; read rulebook, ledger, map, logs first), 25 (fresh chats are not his
  job; system carries context through logs, rulebook and memory), 7 (every exchange logged in his format), rule 35 one flow both ways. The shared
  place is plan files + Drive › Claude 2.
- **H. Every feature tested vs plain chatbots.** Rule 34 item 4: each feature tested against what plain chatbots can already do, same made-up tasks
  with and without it, kept only if it measurably helps and harms nothing else; until then UNTESTED.
- **I. Projects separate under one control panel.** Preference 17; hard limit "two projects, kept separate: uclrcde is the legal research engine;
  apccs is the builder control panel and holds the queue for both"; SYSTEM_MAP section 1: "one main brain over all projects… dedicate subtasks".

## Answer in one page

1. **No platform fits whole.** Every one of the nine misses at least three of A–I, and the misses are structural, not settings: they assume a server
someone operates, model API keys someone pays for, and a desktop browser. None is phone-first, none carries one memory across Micah's existing AIs
(Claude, ChatGPT/Codex, Gemini, Muse, DeepSeek), and none tests its own features against plain chatbots. Adopting any one as the control panel would
trade the current $0, phone-only, subscription-based system for a hosted stack that needs exactly the taps, keys and money the rulebook forbids.
2. **Two engines are worth copying, one library pattern, one eval tool.** Temporal's durable-execution shape (event history, automatic retries with
backoff, signals, heartbeats) is the strongest existing answer to B + C. Kestra's YAML-flows-in-Git with event triggers, per-task retries, an errors
block and replay-from-any-task is the strongest answer to B + I under a clean Apache 2.0 licence. LangGraph's checkpoint + interrupt + cross-thread
store is the cleanest small pattern for G + C inside one program. Promptfoo gives H a ready-made, free harness.
3. **The licence traps are real and
different each time.** n8n is fair-code (Sustainable Use License), not open source, and the features Micah would need first — Git version control,
team projects, sharing, multi-main redundancy — are the paid ones. Dify is modified Apache 2.0: one workspace free, multi-tenant needs written
permission, which collides head-on with I. Windmill's Community Edition images contain proprietary code under a free-use grant with quotas; the source
build is AGPLv3. OpenHands' core is MIT but the control-plane pieces (enterprise server, runtime API, cloud packaging) are commercial. AutoGen is
archived: verified `archived: true` through the GitHub connector on 2026-12-12, last commit 2026-11-12.
4. **Where the current design is weaker than
what exists** (section 4, only from the three files read): stall detection is mostly clock-based and slow (24 h, 12 h, 6 h thresholds in FAILSAFE.md)
against preference 19 and "stalls reported at once"; there is no durable run state, so a crashed step restarts from chat memory rather than resuming;
SYSTEM_MAP is stale against RULEBOOK (it still shows the Claude builder and old inbox folder that later rules retired); and rule 34's A/B test has no
named tool, task set or pass mark yet, so H is a rule without a mechanism. Each has a cheap fix copied from the platforms below; none needs adopting a
platform.

## 1. Platform-by-platform table vs A–I

Key: ● meets it as shipped · ◐ partial / with work or a paid tier · ○ misses it. Judged for Micah's constraints (phone only, $0 beyond subscriptions,
no keys in files, made-up data only), not for a company with a server team. Repository facts (stars, latest commit) are GitHub-connector readings on
2026-12-12; licence and feature claims are from the pages opened firsthand and listed in Sources.

| Platform (repo, licence) | A auto | B events | C failsafe | D $0 | E phone | F plain code | G one memory | H tested | I separate+panel | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| OpenHands/OpenHands, MIT core, commercial enterprise | ◐ | ◐ | ○ | ○ | ○ | ○ | ○ | ○ | ◐ | toolbox |
| n8n-io/n8n, Sustainable Use 1.0 (fair-code), .ee enterprise | ● | ● | ◐ | ◐ | ○ | ◐ | ○ | ○ | ◐ | toolbox |
| langgenius/dify, modified Apache 2.0 | ◐ | ◐ | ○ | ◐ | ○ | ○ | ◐ | ○ | ○ | loser |
| temporalio/temporal, MIT | ● | ● | ● | ◐ | ○ | ● | ○ | ○ | ◐ | win (pattern) |
| windmill-labs/windmill, AGPLv3 + Apache clients, proprietary EE | ● | ● | ◐ | ◐ | ○ | ● | ○ | ○ | ◐ | toolbox |
| kestra-io/kestra, Apache 2.0 | ● | ● | ● | ◐ | ○ | ◐ | ○ | ○ | ● | win (pattern) |
| crewAIInc/crewAI, MIT | ◐ | ◐ | ○ | ○ | ○ | ○ | ◐ | ○ | ○ | loser |
| microsoft/autogen, MIT code / CC-BY-4.0 docs, archived | ○ | ◐ | ○ | ◐ | ○ | ○ | ○ | ○ | ○ | loser |
| langchain-ai/langgraph, MIT | ◐ | ◐ | ◐ | ● | ○ | ● | ◐ | ○ | ○ | toolbox |
| promptfoo/promptfoo, MIT (eval tool, not a platform) | ● | ◐ | n/a | ● | ○ | ● | ○ | ● | ○ | win (for H) |

Reading the columns honestly: **E (phone first) is ○ for everything** — all nine are server software with desktop web consoles or code libraries; the
phone can at best view them. **G (one memory across AIs) is ○ or ◐ for everything** — each platform remembers only inside itself, for its own agents;
none reads RULEBOOK/QUESTION_LEDGER/logs or carries context between Claude, ChatGPT, Gemini, Muse and DeepSeek. **H is ○ for every platform** — none
A/B-tests its own features against a plain chatbot; that discipline exists only in Micah's rule 34 and in eval tools like promptfoo. Those three
columns are where the current design, for all its gaps, is already ahead of the market, and they are the reason the answer is "copy parts", not
"switch".

### 1.1 OpenHands — toolbox, confidence medium-high

- Verified: OpenHands/OpenHands, 95,429 stars, latest commit 2026-12-12 (GitHub connector). Official architecture page opened 2026-12-12: web UI,
  software-agent-sdk and automation service are MIT; `enterprise` (control plane, webhook receivers, org/user management, billing), `runtime-api`
  (sandbox pool, private repo) and `OpenHands-Cloud` packaging are commercial. https://docs.openhands.dev/enterprise/architecture
- Fit: a coding agent, not a control panel for many projects. Webhook triggers from GitHub/GitLab/Slack/Jira and a cron/webhook automation service
  give real B; sandboxed runs that push commits and open PRs give partial A. But the enterprise deployment needs Kubernetes, PostgreSQL, Redis,
  Keycloak, object storage, DNS/TLS and at least one LLM provider — keys and hosting Micah does not have at $0, and nothing phone-first. No failsafe
  ladder, no cross-AI memory, no feature A/B. R21 already rated it toolbox for coding jobs; R25 agrees and adds: do not mistake its "control centre"
  UI for the APCCS control panel, because the multi-project control plane is the paid part.
- Free path / copy idea: the MIT automation service shape (trigger → sandbox run → run history) and webhook-per-label dispatch ("review every PR
  labeled X") are worth copying in plain code on GitHub events, which the current gate already half-does. Paid flag: enterprise/cloud; model keys
  always.

### 1.2 n8n — toolbox, confidence high

- Verified: n8n-io/n8n, 213,953 stars, latest commit 2026-12-12. Licence read firsthand from the repo LICENSE.md via the GitHub connector: `.ee.`
  files are NOT under the Sustainable Use License and need a valid n8n Enterprise License. Page opened 2026-12-12 (secondary, dated same day):
  community edition free to self-host with no workflow or execution limit; paid list includes SSO, workflow/credential sharing, team projects,
  environments, Git version control, external secrets, log streaming and multi-main mode; the main process "stays a single point of failure that you
  cannot make redundant without a key". https://www.ssdnodes.com/learn/is-n8n-free-community-vs-enterprise
- Fit: best-in-class A + B for app-to-app automation (webhook/schedule/app-event triggers, error workflow per workflow, retry on fail per node —
  Kestra's own comparison page, opened 2026-12-12, confirms these). But it is fair-code, not open source: internal/personal use only, no hosting it
  for others to build workflows. The paid gates land exactly on Micah's needs: Git version control (G, audit), team projects (I), multi-main (C).
  Self-host still needs a server; credentials sit in its encrypted store, which fights "no keys in files" unless the free external-secrets route
  existed — it is paid. Desktop canvas, not phone-first.
- Free path / copy idea: copy the error-workflow pattern (every flow names one error handler that reports at once) and per-node retry-on-fail into the
  current plain-code jobs. If a visual builder is ever wanted for one project, community edition at $0 on a free server is licence-clean for Micah's
  own use; flag: never let others build workflows on it, and export JSON to Git by hand since Git sync is paid.

### 1.3 Dify — loser for whole-system fit, confidence medium-high

- Verified: langgenius/dify, 162,911 stars, latest commit 2026-12-12. Licence read firsthand from the repo LICENSE via the GitHub connector: "modified
  version of the Apache License 2.0"; commercial use allowed, but a commercial licence is required for multi-tenant service (one tenant = one
  workspace) without written authorization, and the console logo/copyright may not be removed. Page opened 2026-12-12 (hands-on review, 12 Nov 2026):
  self-host is 15 containers, 11.4 GB of images, about 3 GB RAM idle; no model provider until one is installed from its marketplace with own keys;
  anonymous telemetry and update checks on by default; community edition is one workspace. https://tailkits.com/tools/dify/
- Fit: an LLM-app builder (chatbots, RAG, agent nodes), not a builder control panel. One free workspace directly contradicts I (projects separate
  under one panel); several projects means several installs or a paid licence. Heavy footprint, telemetry-on defaults and marketplace keys all cut
  against D and the no-keys rule. Knowledge bases are a partial G inside Dify only. Against a plain chatbot it adds a console Micah would have to
  operate — the opposite of A.
- Free path / copy idea: only the "describe the agent, test in the same screen" shape is worth borrowing for a future panel screen. Do not adopt. Paid
  flag: cloud $59/$159 per workspace-month as read; enterprise custom.

### 1.4 Temporal — win as the failsafe pattern, confidence high

- Verified: temporalio/temporal, 25,033 stars, latest commit 2026-12-12. Page opened 2026-12-12 (secondary, published 2026-12-02, definitions traced
  to Temporal docs): MIT server, self-host or Temporal Cloud; workflow code is ordinary deterministic code, side effects live in Activities retried
  automatically under a retry policy; every step recorded in an append-only Event History; a crashed worker's run is replayed and resumes where it
  stopped; signals/queries/updates let outside events reach a running workflow; durable timers sleep days or months and survive restarts; heartbeats
  and four timeout classes for activities. https://www.mobilefirsthq.com/insights/what-is-temporal.html
- Fit: the only entry that is ● on A, B, C and F together, because it is plain code with the failure handling built in: events (signals) instead of
  clocks, retries with backoff instead of hope, resume instead of restart, and a complete history to audit. It is not a panel, has no phone UI, no
  memory across AIs, no A/B testing, and self-hosting means running its services plus a persistence database and workers — a real server, not $0 on a
  phone. Temporal Cloud is paid (per-Action billing; exact current price NOT CHECKED firsthand here).
- Free path / copy idea: do not adopt the server now. Copy the shape into APCCS plain code: every job gets an append-only event log (started, step
  done, heartbeat, failed, retried), idempotent steps, retry-with-backoff policy per step, and a resume-from-last-event rule. That is a few hundred
  lines of Python stdlib and directly fixes the weakest part of FAILSAFE.md (section 4). If a free always-on server ever exists, Temporal itself is
  MIT and the same code shape ports over.

### 1.5 Windmill — toolbox, confidence medium-high

- Verified: windmill-labs/windmill, 19,078 stars, latest commit 2026-12-12. Licence page opened 2026-12-12 (secondary, sources checked 2026-12-09,
  quoting the repo LICENSE): backend/frontend AGPLv3 except enterprise-flag code which is proprietary; clients and OpenAPI spec Apache 2.0; the
  Community Edition Docker images contain proprietary non-open-source code under a free-use grant with limits/quotas — free plan lists unlimited
  executions, 3 workspaces, SSO for 10 users, max 4 groups; audit logs, SAML/SCIM are Enterprise. Self-hosted subscription terms include telemetry
  collection for billing. https://wiki.licenseware.io/wiki/windmill-licensing/
- Fit: code-first scripts composed into flows, generated UIs/APIs/webhooks, cron — strong A, B, F, and workspaces give partial I. It is the closest
  thing here to "plain code with a panel on top". Limits: needs Docker + PostgreSQL hosting (not phone, not $0 unless a free server appears), AGPL
  obligations if modified and served to others, proprietary code inside the free images (cannot audit what Micah cannot read — against the open-
  standards rule), telemetry in the self-hosted terms, no cross-AI memory, no feature A/B.
- Free path / copy idea: copy "every script automatically gets a webhook, a form and a schedule" as a panel design rule; copy workspaces-as-projects.
  If ever trialled, build from source without the enterprise flag (pure AGPLv3) rather than running the mixed-licence image, and flag the AGPL source-
  offer duty before any public serving.

### 1.6 Kestra — win as the orchestration pattern, confidence medium-high

- Verified: kestra-io/kestra, 30,494 stars, latest commit 2026-12-11. Official comparison page opened 2026-12-12 (vendor page, so read as vendor
  claims): Apache 2.0, free to self-host with no limits on flows or executions; flows are YAML files validated on save, every save a revision, Git
  sync in every edition; triggers include webhook, schedule, flow, polling and realtime; per-task retries and timeouts, an errors block, and replay
  from any task skipping succeeded tasks; namespaces in every edition, RBAC/SSO in Enterprise; AI agent and LLM tasks run inside flows with the same
  retries and logs. https://kestra.io/vs/n8n
- Fit: ● on A, B, C, I — the only clean-licence entry that treats "workflow as a file in Git, reviewed in a PR" as the default, which matches how
  APCCS already works (plan files, PRs, add-only). Namespaces map to projects-separate under one panel. Misses: Java platform needing Docker/Postgres
  hosting, desktop UI, no phone-first, no cross-AI memory, no A/B; RBAC/SSO and approval Apps are Enterprise (paid flag). Plugin count claims (2,900+)
  are vendor marketing, NOT CHECKED independently.
- Free path / copy idea: copy three things into plain code now — (1) flow-as-YAML-in-Git with revision per save, (2) an `errors:` block on every job
  that reports at once, (3) replay-from-failed-step instead of rerun-all. If a free server appears, Kestra Core is the first platform to trial because
  Apache 2.0 has no fair-code or multi-tenant trap. That trial itself must pass rule 34 A/B before it stays.

### 1.7 CrewAI — loser, confidence high

- Verified: crewAIInc/crewAI, 61,786 stars, latest commit 2026-12-12. Page opened 2026-12-12 (independent review): MIT library, free and unmetered;
  flows own state/order, crews are role/goal/backstory agents; "every structural feature it adds on top of a plain prompt is implemented as an extra
  model call"; memory is a single Memory class in local LanceDB, but the default embedder is a paid OpenAI model and record content is sent to the
  configured LLM for analysis; anonymous telemetry on by default; hosted AMP is the paid control plane (free Basic 50 executions a month).
  https://balazscsorba.com/blog/crewai
- Fit: this is the harness tax R21 measured, wearing a role-play costume. It spends Micah's scarce allowance on manager/delegation/memory-analysis
  calls, defaults point at paid APIs (against D and no-keys), memory is CrewAI-only (partial G at best, and a privacy flag: sensitive content goes to
  the analysis model), no failsafe ladder, no panel, no phone. Against a plain chatbot with a good prompt it is exactly what rule 34 exists to catch.
- Free path / copy idea: the readable role/task config shape only. If multi-agent wording is ever needed, plain sequential code calling the existing
  subscriptions does the same at a fraction of the tokens (R21 picks 1–2).

### 1.8 AutoGen — loser, confidence high

- Verified: microsoft/autogen, 61,989 stars, latest commit 2026-11-12, and `archived: true` in the GitHub connector reading on 2026-12-12. Page opened
  2026-12-12: README declares the project archived, no bug/security fixes or support, production use advised against; packages MIT, repo-root licence
  detection CC-BY-4.0 (docs); successor Microsoft Agent Framework pointed to, with its own repo reported 404 in November 2026 (that successor claim is
  secondary and NOT CHECKED firsthand here). https://www.tomrochette.com/agents/orchestration/autogen/
- Fit: conversation-as-coordination was the pattern rule 34 and R21 both warn about: open-ended model calls deciding who speaks next. Now also
  unmaintained, so it fails C by definition — a part whose failsafe is "nobody". Building a 50-year system (SYSTEM_MAP section 1) on an archived
  framework is the clearest loser in the set.
- Free path / copy idea: read it as history only. Nothing to adopt; the event-driven core idea is already covered, better, by Temporal signals and
  LangGraph interrupts.

### 1.9 LangGraph — toolbox (pattern), confidence medium-high

- Verified: langchain-ai/langgraph, 46,233 stars, latest commit 2026-12-12. Page opened 2026-12-12 (secondary, updated 2026-12-07, traced to LangGraph
  docs): MIT library, Python and JS/TS, no LangChain required; graph of state/nodes/edges mixing deterministic and model steps; checkpointer saves
  state snapshots per thread (in-memory, SQLite, Postgres savers) enabling continuity, human-in-the-loop, time travel and fault tolerance;
  `interrupt()` pauses a node and resumes later with a value, even in another process; a separate store holds long-term cross-thread data. Paid
  products sit around it (LangSmith tracing/eval, Agent Server hosting). https://resources.rework.com/libraries/ai-terms/what-is-langgraph
- Fit: the smallest honest unit of C + G inside one program: checkpoint after every step, pause for the one tap that is truly Micah's, resume without
  redoing work, and a cross-thread store that is at least shaped like one memory. Routing is plain Python, so F is ● and token overhead is low (the
  CrewAI review above makes the same comparison). It is a library, not a system: no triggers, no panel, no phone UI, no cross-AI memory, checkpoints
  grow unless pruned, and resume restarts the node so side effects must be placed after the interrupt.
- Free path / copy idea: copy checkpoint-per-step + interrupt-for-owner-tap + SQLite store into APCCS plain code (stdlib sqlite3) before considering
  the dependency; the pattern is the win, the import is optional. Paid flag: LangSmith/Agent Server only — never needed for the library.

## 2. Missed requirements: how the best projects solve them anyway

- **A, no taps, when a human truly must decide.** LangGraph's `interrupt()` is the model: the run parks itself, state saved, and resumes on one answer
  — the tap is one, named, and nothing else waits on it. That matches the rulebook's own resolution ("when a tap is truly unavoidable, it is one tap,
  explained once"). Kestra's Pause task and n8n's wait/webhook nodes do the same at flow level (vendor-page claims, opened 2026-12-12). Copy: every
  owner-needed step becomes a parked state with an exact link and one question (preference 23), never a stalled chat.
- **B, events not clocks, when the event source is unreliable.** Temporal signals + durable timers: wait for the event, with a timer only as the
  missed-event backup — preference 19 implemented as a primitive. Kestra adds polling and realtime triggers beside webhooks for sources that cannot
  push. Copy: each job declares its trigger event and its backup-clock deadline in one place; the clock firing is itself reported as "event missed",
  so slow paths stay visible instead of becoming the norm.
- **C, failsafe + stall reported at once.** This is where the market is simply ahead. Temporal: activity heartbeats and timeouts mean a stuck step is
  detected by the platform, retried with backoff, and visible in one history. Kestra: per-task retry/timeout, an errors block that runs alert tasks,
  replay from the failed task. n8n: one error workflow per workflow. Windmill/OpenHands: run history as a first-class screen. Copy all four in plain
  code: a heartbeat line per running job, a stall deadline per step, an errors handler that reports the same minute (not the same day), and resume-
  from-failed-step. A dead-man's switch — an outside checker that complains when the expected heartbeat stops — is the missing piece when the whole
  runner dies; GitHub Actions on a schedule can play that role at $0 for public repos (FAILSAFE.md already notes public-repo runners are free).
- **D, $0, when the free tier gates the needed feature.** The pattern across n8n/Dify/Windmill is identical: gate Git sync, projects/workspaces, SSO
  and redundancy. The workaround the projects themselves leave open is files: export workflow JSON/YAML and keep it in Git yourself (n8n), one
  workspace per install (Dify), source build without the enterprise flag (Windmill). Copy the principle, not the product: anything that matters lives
  as a plain file in Git, so no vendor's free tier can hold it hostage. That is already APCCS practice; keep it absolute.
- **E, phone first, when every console is desktop.** Nobody solves this; the best available shape is R24's: a tiny offline-first PWA shell,
  sources/status first, compact cards, queue-while-offline. The platforms' contribution is negative evidence — a heavy console (Dify's 15 containers,
  OpenHands' Kubernetes stack) cannot be operated from a phone, so the panel must stay a status-and-one-tap surface, with building happening
  elsewhere.
- **F, plain code before AI.** Temporal and LangGraph both draw the line in code: deterministic steps are functions, model calls are activities/nodes.
  Windmill is code-first with generated UI. Copy the rule as a test: a step that can be a function must be a function; an AI step must name why a
  function cannot do it. That is preference 9 made checkable, and it is also the cheapest token saving R21 found.
- **G, one memory across AIs.** Nobody solves this across vendors; inside one system, LangGraph's cross-thread store and CrewAI's scoped memory show
  the shape: one store, scoped by project, recalled before work, written after. APCCS already has the cross-vendor version — RULEBOOK +
  QUESTION_LEDGER + logs + SYSTEM_MAP as plain files every agent reads first (preferences 4, 25). What is missing is enforcement and freshness, not a
  database: a startup check that the files were actually read and are current (section 4), and scoped recall so a project only loads its own slice
  (R21's bulk-reader/cost meter). Vector memory with a paid embedder (CrewAI default) is a step backwards on D and privacy; plain-text search over the
  ledger is the free path.
- **H, tested vs plain chatbots.** Solved by eval tools, not platforms — section 3.
- **I, projects separate under one panel.** Kestra namespaces and Windmill workspaces are the working shape: hard separation inside, one list outside.
  Dify shows the anti-pattern (separation is the paid feature). Copy: the panel is a registry of projects with per-project queue, rules and memory
  scope, and no shared writable state between projects except the panel's own status roll-up. SYSTEM_MAP's diagram already says this; the registry
  file is the buildable piece.

## 3. Cheap A/B testing of an agent feature (rule 34, made mechanical)

Source opened firsthand 2026-12-12: a controlled-comparison method write-up (published 2026-12-06) — run each task in two configurations differing in
nothing except the feature; same model, same repo state, same prompt, same permissions; include negative cases where the feature should stay out of
the way; push judging into deterministic assertions and use a model judge only for what remains, with one narrow question; repeat runs and compare
pass rates, because one run each is an anecdote; record tokens, tool calls and wall-clock beside quality; four outcomes (better and cheaper = keep;
better and costlier = keep only if the gain matters; no difference = delete; worse = rework or remove). http://agenticstack.eu/blog/evaluating-
whether-a-skill-helps

Tool verified: promptfoo/promptfoo, 28,297 stars, latest commit 2026-12-12 (GitHub connector); LICENSE read firsthand via the connector — MIT text.
The method page shows its shape: one provider per arm differing only in working directory, identical tests, layered assertions from `skill-used` to a
rubric, `--repeat` for repetitions and per-provider result tables. That is exactly rule 34's "same made-up tasks with and without it", already built,
free, and runnable in CI on a public repo at $0.

Cheap protocol for APCCS, sized to subscriptions not API keys:

1. **Task set:** 10–20 made-up tasks per feature, frozen in Git, drawn from real work shapes (a batch wording, a PR audit, a research item, a legal-
answer card) with planted checkable facts; plus 3–5 negative tasks where the feature must not fire. Fresh held-out tasks each quarter so nothing
trains to the set (R20's gate discipline).
2. **Arms:** baseline = plain chatbot / current system without the feature; treatment = with it. Same
model, same inputs, same permissions; the only difference is the feature. Where a subscription chatbot cannot be driven by promptfoo directly, run the
arms by hand in the two chats and score with the same assertion file — slower, still valid, and honest about it.
3. **Judging:** deterministic
assertions first (headings present, planted defect named, forbidden pattern absent, tests pass, citation format exact); one narrow model-rubric
question only where a function cannot judge, judged by a different provider than the builder (no agent audits its own build).
4. **Repetition and pass
mark, set before running:** at least 5 runs per task per arm on the free route; keep the feature only if treatment pass rate beats baseline by a pre-
set margin (suggested: +15 points) with no negative task regressing and token cost per task not more than +25% unless quality gain is larger. Small
differences on small runs are reported inconclusive, not celebrated.
5. **Record:** one line per feature in a ledger — date, task-set version, arms,
pass rates, tokens, time, verdict (keep / delete / rework), UNTESTED until this exists. That ledger is what turns rule 34 from a rule into evidence,
and it feeds the daily report without messaging Micah per run.

Cost: promptfoo itself $0 (MIT); model spend is the existing subscriptions or free tiers; the real cost is writing the task set once. Blocker: driving
subscription chatbots automatically may break their terms and the rulebook's "no browser automation of AI apps" hard limit — solution: hand-run arms
where automation is not allowed, automate only API/CLI routes that are allowed, and say which was used in the record.

## 4. Where the current design is weaker than what exists

Only from RULEBOOK.md, SYSTEM_MAP.md and FAILSAFE.md as read 2026-12-12. No other files were opened for this section.

1. **Stall detection is clock-based and slow, against preference 19.** FAILSAFE.md's tripwires are 24 h (merged PR with no audit comment), 12 h
(directed batch with no PR), 6 h (bridge issue unanswered), plus GitHub's 75/90/100% minutes emails. Every platform above detects a stuck step in
seconds to minutes via heartbeat/timeout and reports through an errors handler. "Stalls reported at once" is not met by a 24-hour tripwire. Fix: per-
job heartbeat + deadline + errors handler (Temporal/Kestra pattern), with the existing slow tripwires kept as backstops.
2. **No durable run state; a
crash restarts from memory.** The design's state lives in plan files, queues and chat context; FAILSAFE rows say work "waits" and is "replayed" by a
runner re-running checks, but there is no checkpoint-per-step or resume-from-failed-step. Temporal's event history and LangGraph's checkpointer both
resume exactly where a run stopped. Fix: append-only job event log + idempotent steps + resume rule, in plain code.
3. **SYSTEM_MAP is stale against
RULEBOOK, which breaks G.** The map (2026-11-19, notes to 2026-11-24) still lists the Claude builder and OmniGuide builder as the unattended builders,
the old MUSE_INBOX folder id, "nothing watches the two inbox folders", and Claude's Drive connector on the old account. RULEBOOK rules 31–33 and later
rulings retired or changed each of those. A memory every agent reads first (preference 4) that contradicts newer rules is worse than no map, because
agents will act on it confidently. Fix: dated add-only correction notes on the map (its own stated update rule), plus a startup freshness check
comparing map date to newest rule date.
4. **Rule 34 (H) has no mechanism.** The rulebook requires with/without testing and UNTESTED labelling, but
none of the three files names a tool, a task set, a repetition count or a pass mark. Promptfoo + the protocol in section 3 closes this at $0. Until
then, features are UNTESTED by the rulebook's own definition, including ones already live.
5. **Failsafe table covers parts, not the panel itself.**
FAILSAFE.md rows cover Actions, Claude, Muse, builders, the DeepSeek bridge and Drive — but not the control panel/registry, the usage ledger (rule 37)
going stale, or the daily report failing silently (its backup is "written the next day, marked late", which is a clock, not an event). Rule 32 says no
part is live without a row; the newest parts are the ones missing rows. Fix: add rows as each part lands, and a dead-man's switch on the daily report
heartbeat.
6. **Routing depends on usage nobody can read.** Rule 37 admits Claude cannot read its own meter and the ledger is updated from mentions
and limit messages — i.e. the system learns a bot is out by breaking, the exact failure Micah named. Platforms solve the equivalent with per-team
key/usage management (OpenHands' LiteLLM proxy) — not available here without keys. Partial fix within the rules: treat every limit message as an event
that updates the ledger immediately (rule 37 already says this) and route by reset time, which is known, rather than by guessed remaining allowance.
7. **One open PR per repository** (RULEBOOK workflow) is a throughput ceiling no platform above imposes; it is a deliberate safety choice, but
combined with slow stall tripwires it means one stuck PR stalls a whole project silently for hours. Fix is not removing the rule; it is the
heartbeat/deadline in item 1 so the stall is loud.

What is **not** weaker, stated plainly: the plain-code merge gate, tests-before-merge, no-self-audit, add-only files, made-up data only, and memory-
as-plain-files-readable-by-any-agent are ahead of every platform in section 1 on F, G and auditability. The gaps are detection speed, resume,
freshness and measurement — all copyable without adopting a platform.

## Blockers and solutions, collected

- No $0 always-on server → copy patterns into GitHub Actions + plain code (public repos: free runners, per FAILSAFE.md); trial a platform only if a
  free server appears, and only after a rule-34 A/B.
- Model keys required by every platform → keep using the three subscriptions through their own apps/CLIs; any platform step that needs a key is a
  cannot-do under preference 11, not a purchase.
- Fair-code / modified-licence traps (n8n, Dify, Windmill images, OpenHands enterprise) → flag, use only the licence-clean slice, keep everything that
  matters as plain files in Git so exit is free.
- Desktop consoles vs phone-first → panel stays a PWA status/one-tap surface (R24); building stays off-phone.
- Telemetry-on defaults (Dify, CrewAI, Windmill terms) → disable where a switch exists, never send case/personal data, prefer tools with no phone-
  home; record the switch state in the job record.
- Archived/unmaintained parts (AutoGen) → rule 32 row must name the takeover before adoption; no takeover, no adoption.
- A/B arms that cannot be automated under app terms → hand-run arms, same assertions, method stated in the record.

## Three picks to build first

1. **Durable job log + heartbeat + errors handler, plain code** (Temporal/Kestra pattern, sections 1.4/1.6/2/4.1–4.2). Append-only event log per job,
idempotent steps, retry-with-backoff, stall deadline that reports the same minute, resume from last completed step. Map rows: S1, S2, as named in the
task (wording NOT CHECKED). Verdict: win vs plain chatbots — a chatbot cannot notice its own stall or resume a crashed run; confidence high. $0,
stdlib only.
2. **Rule-34 A/B harness: promptfoo + frozen made-up task set + feature ledger** (section 3). Same tasks with and without each feature,
deterministic assertions first, pass mark set before running, UNTESTED until measured. Map rows: S7, S8, as named (wording NOT CHECKED). Verdict: win
— it is the only pick that can delete features, which is where the token savings R21 measured actually come from; confidence high.
3. **Project
registry + map freshness check** (Kestra namespaces / Windmill workspaces pattern, sections 1.5–1.6, 4.3). One registry file: per project, queue,
rules pointer, memory scope, status roll-up for the panel; plus a startup check that SYSTEM_MAP is not older than the newest RULEBOOK rule, failing
loud when it is. Map rows: S1, S7, as named (wording NOT CHECKED). Verdict: win vs plain chatbots — one memory that is actually current beats a bigger
memory that is stale; confidence medium-high.

Loser, stated plainly: adopting any one platform whole as the control panel. It would cost money or keys, need a server operated from a desktop,
remember only inside itself, and still leave H untested — worse than the current design on A, D, E, G and H, better only on C, which pick 1 copies for
free.

## NOT CHECKED list

- S1, S2, S7, S8 map-row wording: not in the brief, not opened; ties recorded as instructed.
- Temporal Cloud current pricing firsthand: not opened; only "paid, per-Action" from the secondary page read.
- Kestra plugin counts and benchmark claims: vendor page only, not independently checked.
- OpenHands local (non-enterprise) install footprint and free-tier limits: enterprise architecture page read; local GUI limits NOT CHECKED.
- n8n community-edition execution on a phone / PWA behaviour: not checked; judged desktop-console from sources read.
- Windmill Community Edition exact in-software quotas beyond the pricing-page summary: not checked.
- Dify trigger/event coverage in community edition: not checked in depth; verdict does not depend on it.
- Microsoft Agent Framework current repo state: secondary claim only, not opened.
- promptfoo driving subscription chatbots: not checked; protocol assumes hand-run arms where automation is barred.
- Whether a free always-on server exists for Micah today: not in the three files read; assumed none, per SYSTEM_MAP "phone only… on a free server, or
  both" with no server named.


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[crewAIInc/crewAI](https://github.com/crewAIInc/crewAI/commit/17a3510d6b7d180f4148200ae7d33549e695006f) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[kestra-io/kestra](https://github.com/kestra-io/kestra/commit/56b38f089e497cd40987df24bf9828d97f3c9eb4) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[langchain-ai/langgraph](https://github.com/langchain-ai/langgraph/commit/e9711e6a0177877dde3ba2dfa08dbba69f678a7e) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[langgenius/dify](https://github.com/langgenius/dify/commit/2e18831f9cd8c09aa7dab2fb99175fc258218211) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[microsoft/autogen](https://github.com/microsoft/autogen/commit/8390985108cb1e3881f5f7297765758d8ad2540c) | last commit: 2026-11-12 | abandoned | CC-BY-4.0 | Independent local prototype
[n8n-io/n8n](https://github.com/n8n-io/n8n/commit/56bd5766f67004eceb07e35c099cbc2da5b453e9) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[OpenHands/OpenHands](https://github.com/OpenHands/OpenHands/commit/484c5984b6c58ddf3ba132a4c525bb4356ebcbe0) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[promptfoo/promptfoo](https://github.com/promptfoo/promptfoo/commit/fe106340735f72245690793f6125a087002f72d2) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[temporalio/temporal](https://github.com/temporalio/temporal/commit/d79f955886cd59b4dd5591698141fff3e60eaff6) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[windmill-labs/windmill](https://github.com/windmill-labs/windmill/commit/b809c0bffb5356d8b3554f96725aa12c6f855c25) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype

## Sources opened firsthand, all read 2026-12-12

- apccs plan/RULEBOOK.md, plan/SYSTEM_MAP.md, plan/FAILSAFE.md — via GitHub connector get_file_contents.
- https://docs.openhands.dev/enterprise/architecture
- https://www.ssdnodes.com/learn/is-n8n-free-community-vs-enterprise
- https://tailkits.com/tools/dify/
- https://www.mobilefirsthq.com/insights/what-is-temporal.html
- https://wiki.licenseware.io/wiki/windmill-licensing/
- https://kestra.io/vs/n8n
- https://balazscsorba.com/blog/crewai
- https://www.tomrochette.com/agents/orchestration/autogen/
- https://resources.rework.com/libraries/ai-terms/what-is-langgraph
- http://agenticstack.eu/blog/evaluating-whether-a-skill-helps
- Repo existence, stars, latest commit, archived flag: GitHub connector search_repositories + list_commits for all ten ledger repos; LICENSE files
  read via connector for n8n-io/n8n, langgenius/dify, promptfoo/promptfoo.

Ledger fragment: ledger_R25.csv (same folder), ten verified repos only, no header, columns as briefed.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Keep an approval pending across a worker failure

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
temporalio/temporal | S1;S2 | Chat can propose steps from pasted text but cannot enforce the approval boundary. | More correct completions | Operational complexity | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
kestra-io/kestra | S1;S2 | Chat can propose steps from pasted text but cannot enforce the approval boundary. | More correct completions | Operational complexity | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
promptfoo/promptfoo | S7;S8 | Chat can propose steps from pasted text but cannot enforce the approval boundary. | More correct completions | Operational complexity | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
langchain-ai/langgraph | S1;S7 | Chat can propose steps from pasted text but cannot enforce the approval boundary. | More correct completions | Operational complexity | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
OpenHands/OpenHands | S2 | Chat can propose steps from pasted text but cannot enforce the approval boundary. | More correct completions | Operational complexity | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
n8n-io/n8n | S2 | Chat can propose steps from pasted text but cannot enforce the approval boundary. | More correct completions | Operational complexity | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
windmill-labs/windmill | S1 | Chat can propose steps from pasted text but cannot enforce the approval boundary. | More correct completions | Operational complexity | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
