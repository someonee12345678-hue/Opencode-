# TOOLS F — itsaplan, agentes.chat and Microsoft Freehand (do they help APCCS / UCLRCDE?)

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-07**. Every claim below comes from the official page or repository named in the bullet, opened on that date. **Nothing was run.** No instance was self-hosted, no runner was installed, no Freehand session was started, no account was created and no paid key was used. Free lanes only. Quotes are copied from the source; each is under 15 words.

The question: Micah asked, "Do anything of these help" — and the judge is what APCCS and UCLRCDE are building now: a one-channel issue -> PR -> log queue with a phone runner, second-bot review, auto-merge, a planned child panel with cost caps (APCCS); and an instant, cloud BC family-law pipeline that understands a document, writes and runs searches on A2AJ, keeps or drops results, pulls exact quotes, answers from those quotes and verifies (UCLRCDE).

| Tool | What it is | Licence and price | Alive (checked 2026-12-07) | Verdict |
|---|---|---|---|---|
| [croffasia/itsaplan](https://github.com/croffasia/itsaplan) | Self-hosted Linear/Plane-style issue tracker where AI agents are project members; external runner and signed agent endpoint | AGPL-3.0; `packages/runner` is Apache-2.0; self-host free, Team/Pro paid | 3.1k stars; last commit 2026-12-07; release v1.14.0 (2026-12-05); 54 issues, 27 PRs | **TOOLBOX** |
| [agentes-chat/agentes-chat](https://github.com/agentes-chat/agentes-chat) | Self-hosted Slack alternative where agents join channels with a role, owner, budget, approvals, routines and memory | AGPL-3.0; setup CLI MIT; self-host free, Cloud paid | 2.2k stars; last commit 2026-12-07; release v0.1.28 (2026-12-07); 255 issues, 340 PRs | **TOOLBOX** |
| [microsoft/FreeHand](https://github.com/microsoft/FreeHand) | MIT agent harness: ~200-word prompt, one bash tool, model-managed context and a cost/context meter | MIT; free software, but needs a frontier model (existing plan or API key) | 4.0k stars; last commit 2026-12-06; release v0.1.3 (2026-12-06); alpha; 105 open issues | **WIN — copy the idea** |

**One-line answer.** None should replace what APCCS or UCLRCDE already runs. itsaplan and agentes.chat are strong design references for the planned cost-capped panel and the one-channel queue; Freehand supplies one immediately useful idea — keep big documents on disk, grep the matching lines, and show a cost/context meter — which plugs straight into UCLRCDE's document stage.

---

## 1. itsaplan — https://github.com/croffasia/itsaplan

**What it is and what it actually does.** An open-source, self-hosted issue tracker and project-management app positioned as a Linear/Plane alternative. The README says agents are "project members" and "runs start on an @mention, an assignment, or a schedule" ([README](https://github.com/croffasia/itsaplan)). It has the full tracker surface Micah would recognise: Kanban, table, timeline and calendar views, cycles, custom fields, subtasks, docs, notes boards, dashboards, initiatives, project templates, imports from Linear/Trello/Plane, notifications and role-based access. The agent half is the useful part: internal agents run on the instance on any model; external agents run on your own machine through `@itsaplan/runner`, which "Polls your instance for the agent's queued runs" ([runner README](https://github.com/croffasia/itsaplan/blob/main/packages/runner/README.md)); or the instance can send tasks to a URL you run. The runner has presets for Claude Code, Codex, **opencode**, Antigravity CLI, **GitHub Copilot CLI**, Pi, Oh My Pi and Mastra Code. The platform also reports "Tokens and cost of every run, by agent, project, and model", links pull requests from GitHub/GitLab/Gitea/Forgejo/Bitbucket, has an MCP server and REST/OpenAPI, and supports agent-to-agent workflows.

**New abilities Micah may not know.** (a) The **agent endpoint**: "The instance sends the tasks to an endpoint that you run" — an AWS Lambda function URL, Azure Function, Cloudflare Worker or any HTTPS server, with an HMAC-SHA256 signature on the raw body ([agent endpoint docs](https://github.com/croffasia/itsaplan/blob/main/docs/agent-endpoint.md)). That is a clean pattern for a cloud worker with no polling. (b) The MCP `?tools=catalog` mode lists 13 tools in about 4,000 tokens instead of more than 200 tools at about 150,000 tokens — directly relevant to APCCS's token bill. (c) Per-run cost telemetry by agent, project and model. (d) A runner preset for **opencode** and one for **GitHub Copilot CLI**, which is the exact back end queued in #200.

**Licence and price.** AGPL-3.0, "except `packages/runner`, which is Apache-2.0" ([README](https://github.com/croffasia/itsaplan)). Self-hosting the Community edition is free. Team is $240/year and Pro is $500/year for the whole instance; per-workspace/project AI budgets are a Team feature and per-person budgets are Pro ([README](https://github.com/croffasia/itsaplan)). So the **cost-cap feature is paid**, but the runner and the idea are free. AGPL means: use it as a separate service, or borrow the idea; do not paste AGPL code into this public repository. The Apache-2.0 runner is the safe code to reuse.

**How alive it is.** 3,076 stars, 405 forks, 769 commits, repository created 2026-07-14, last commit 2026-12-07T02:18Z, latest release **v1.14.0 on 2026-12-05**, 54 open issues and 27 open pull requests. Active and shipping daily.

**Where it runs.** Self-hosting says "Requirements: Docker and a domain behind a TLS-terminating reverse proxy" and the stack is Postgres, RustFS, api, worker, bot and web ([self-hosting docs](https://github.com/croffasia/itsaplan/blob/main/docs/self-hosting.md)). A local trial needs Docker and Bun; Railway/Coolify/Kubernetes templates exist. **No Android/Termux claim.** GitHub Actions could run the Apache-2.0 runner, but Actions cannot host the queue/instance, so the runner alone is not enough. A free server is not documented; Railway is a trial, not a permanent free lane.

**Does it fill a real job.** For APCCS: yes, as a **blueprint** for the planned panel and queue — agents as members, a run queue, per-run cost, delegation and a signed endpoint. For UCLRCDE: no direct job; the research pipeline does not need a project tracker.

**Competes or complements.** It **competes** with the APCCS main channel and with GitHub Issues + the phone runner as the source of truth. It **complements** the planned child panel by showing a ready-made agent/member/budget UI, and complements #200 by already shipping a Copilot CLI preset. It overlaps the builder/memory ideas already catalogued in `research/tools/TOOLS_C3b_builders-memory.md` and the approval/merge ideas in `TOOLS_E2_merge-automation.md`.

**Risks and blockers, each with a solution.**
- **Heavy stack** (Postgres, RustFS, api, worker, bot, web) and a required domain/TLS. **Solution:** do not self-host on the phone; copy the runner/endpoint and cost-ledger ideas into the existing phone runner. If a server is ever used, put it behind a free tunnel and keep it off the merge-token lane.
- **No Termux/Android claim.** **Solution:** if it must run on the phone, try a proot Debian arm64 container, but the full stack is not worth it; the runner alone is Node and could run in proot.
- **Paid cost caps** (Team/Pro). **Solution:** implement our own per-run counter from the cost data we already log; do not buy a plan for the child panel.
- **AGPL-3.0.** **Solution:** keep it as a separate service or copy only the Apache-2.0 `packages/runner` code; do not paste AGPL source into this repository.
- **Unattended presets bypass approvals** (`--permission-mode auto`, `--dangerously-skip-permissions`, Codex `workspace-write`). **Solution:** run only in a throwaway checkout and never on the runner that holds the merge token.
- **API keys and signing secrets** are part of the design. **Solution:** environment variables or Actions secrets only; never commit them and never print them.
- **Competes with the source of truth.** **Solution:** keep GitHub Issues + PRs + logs as the record; treat itsaplan as a UI reference, not a second system of record.

**Verdict: TOOLBOX** — copy the **runner + signed endpoint + per-run cost ledger** pattern for the APCCS panel; do not install the full tracker.

---

## 2. agentes.chat — https://github.com/agentes-chat/agentes-chat

**What it is and what it actually does.** A self-hosted Slack alternative where AI agents are workspace members. The README says "Agents join your channels and DMs with a role, an owner and a budget" ([README](https://github.com/agentes-chat/agentes-chat)). Each agent has instructions, a model (Claude, OpenAI/Codex, Gemini, DeepSeek, Kimi, Z.ai, MiniMax, Command Code or any OpenRouter model), "a monthly budget checked before every call", skills, routines, memory and an owner who receives approvals and budget alerts. It has channels, threads, DMs, a router for messages nobody @mentioned ("Up to four agents answer, or none"), MCP connectors, agent computers, an agent browser (beta), a wiki, a drive, tasks, notifications, a phone app (beta) and a desktop app (beta). Its safe-by-default promise is the important one: "anything a connector marks sensitive wait for a person's approval" in the chat, and the approved action "runs once, exactly as approved" ([README](https://github.com/agentes-chat/agentes-chat)).

**New abilities Micah may not know.** (a) **Budget enforcement before the call**, not after: every model call is checked against the agent's monthly budget and recorded per agent. That is the exact mechanism the planned APCCS child panel needs. (b) **Approval cards** for merge, deploy, rollback and sensitive connector actions, with a single-run approval. (c) **A router** that lets code pick candidates and up to four agents answer, or none, and says who picked. (d) **Event routines**: an agent can work on a schedule or on an event such as a GitHub pull request. (e) **Skills** as versioned `SKILL.md` files, plus **memory** that learns from corrections and refused approvals.

**Licence and price.** AGPL-3.0-only; the setup CLI `packages/setup` is MIT. Self-hosting is free and has no licence key. Cloud is the paid hosted option. As with itsaplan, AGPL means use it as a separate service or copy ideas, not code into this repository; the MIT setup CLI is the reusable code.

**How alive it is.** 2,233 stars, 468 forks, 13,651 commits, repository created **2026-11-09**, last commit 2026-12-07T04:14Z, latest release **v0.1.28 on 2026-12-07**, 255 open issues and 340 open pull requests. Very active, but very young and still on `0.1.x`; the issue/PR count shows a fast-moving alpha, not a settled platform.

**Where it runs.** Self-hosting needs "A 64-bit Linux server (amd64 or arm64)" with Docker Compose and Postgres 18 + pgvector; a starting size of "2 vCPUs, 4 GB of RAM and 20 GB of disk"; the image is "about 2 GB of dependencies" ([SELF_HOSTING.md](https://github.com/agentes-chat/agentes-chat/blob/main/SELF_HOSTING.md)). The **phone app is a client**, not the server: iPhone and Android (Expo), beta. **No Termux server claim.** A free Tailscale account gives private HTTPS, but the compute is still a server. GitHub Actions cannot host it.

**Does it fill a real job.** For APCCS: yes, as a **blueprint** for the one-main-channel rule and the planned panel — budget before every call, approval cards, a router, routines on GitHub events, and agent memory. For UCLRCDE: only a peripheral job (an event routine could trigger a research run), not the pipeline itself.

**Competes or complements.** It **competes** head-on with APCCS's one main channel and with any custom panel; it also competes with Slack/Discord as the chat surface. It **complements** the planned child panel by showing a complete budget + approval + per-agent telemetry UI. It overlaps the router/failover work in `TOOLS_B2_free-models-helpers.md`, the memory ideas in `TOOLS_C3b_builders-memory.md`, and the approval/merge work in `TOOLS_E2_merge-automation.md` and `TOOLS_E3_checks-review.md`.

**Risks and blockers, each with a solution.**
- **Heavy server and large image.** **Solution:** do not run it on the phone; copy the budget/approval/router patterns into the existing runner. If a free Linux box ever exists, trial it there with one workspace.
- **Phone app is beta and is only a client.** **Solution:** do not count it as phone-native; keep the phone runner as the on-phone executor and let the phone connect to a server only if one is added.
- **AGPL-3.0.** **Solution:** separate service or ideas only; the MIT setup CLI is the safe code.
- **Keys on the server.** Keys are encrypted with a key derived from `AGENTES_SECRET`, but they still live on that server. **Solution:** keep client and privileged legal material out; use a throwaway instance and environment variables if trialled.
- **Alpha surface** (0.1.x, 255 open issues, 340 PRs, Codex "still in testing", browser beta). **Solution:** pin a release, trial one channel and one agent, and do not put it in the merge path.
- **Cloud is paid.** **Solution:** self-host only, or do not use Cloud; no sign-up is needed for the idea.
- **Competes with the source of truth.** **Solution:** keep GitHub Issues + PRs + logs as the record; copy the approval card and budget check into APCCS rather than adopting a second chat system.

**Verdict: TOOLBOX** — copy **budget-before-every-call, approval cards, the router and event routines** for the APCCS panel; do not stand up the Slack clone.

---

## 3. Microsoft Freehand — https://microsoft.github.io/FreeHand/

**What it is and what it actually does.** A research-backed agent harness from Microsoft Research, open-sourced as `freehand-ai` on PyPI. Its rule is to "give the model a shell, its own memory, and a meter, and let it decide everything else" ([README](https://github.com/microsoft/FreeHand)). Concretely it gives the model "a runtime description of about 200 words", "one bash tool", model-set command timeouts, and a conversation history the model can edit. There is no workflow prompt, no 20-tool suite and no fixed-threshold compaction. The model can run a job detached and wait 24 minutes in one call instead of polling a 30-second timeout; it can convert 100 PDFs to text on disk and grep only the lines it needs instead of loading a 78-page filing into context. After every turn it sees a meter with context size, tokens (including cached share), cost and elapsed time. The CLI has `freehand -p` (headless), `--json` (one event per line), `-c` (continue), `freehand web`, `freehand acp`, `freehand mcp`, `freehand stats`, `freehand doctor`, `/context`, `/init`, `/review`, `/undo`, `/fork`, `/export` and skills ([usage docs](https://github.com/microsoft/FreeHand/blob/main/docs/usage.md)).

**New abilities Micah may not know.** (a) **Disk-first context**: the model treats files on disk as memory and greps them, so a large document does not have to enter the prompt whole. On the project page: "Freehand converts the filings to text on disk and greps for the statements it needs" ([project page](https://microsoft.github.io/FreeHand/)). (b) **Model-managed context**: the model prunes its own stale output; automatic compaction is optional and off by default. (c) **Model-set timeouts** and detached jobs, which remove polling loops. (d) **A per-turn meter** of context, tokens, cost and time, plus `freehand stats` against Codex and Claude Code. (e) **ACP v1** and MCP, so it can be a client or a server in other tools.

**Licence and price.** MIT ([repository licence](https://github.com/microsoft/FreeHand)). The software is free. It has no free model lane of its own: `freehand login` uses an existing ChatGPT Plus/Pro plan, or an OpenAI/Anthropic API key; an OpenAI-compatible endpoint (OpenRouter, LiteLLM gateway) is possible with `--provider openai-chat` ([usage docs](https://github.com/microsoft/FreeHand/blob/main/docs/usage.md)). The paper's result depends on a frontier model: "Choose a frontier model, such as GPT-6-astra, Claude Opus 5.5 or Gemini 4 Carbon", and "with weaker models, traditional harnesses still do better" ([README](https://github.com/microsoft/FreeHand)). So the free-lane answer is: **copy the idea, do not expect the harness win on a free model**.

**How alive it is.** 3,968 stars, 285 forks, repository created 2026-11-17, last commit 2026-12-06T20:22Z, releases **v0.1.0 to v0.1.3** (v0.1.3 on 2026-12-06), 105 open issues. The README labels it "**Alpha**". Very active, very young, moving fast.

**Where it runs.** "Supported platforms: macOS and Linux" — native Windows is "coming soon"; the desktop build is macOS/Linux; the CLI and web UI also run in Linux under WSL2 ([README](https://github.com/microsoft/FreeHand)). It is Python 3.10+ and installs with `pip install freehand-ai` or the `uv` script. **No Android/Termux claim.** GitHub Actions is Linux, so the headless `-p --json` path is a plausible Actions trial. Phone: try `pip install freehand-ai` in Termux, and if `uv`/native wheels fail, use proot Debian arm64; treat it as UNVERIFIED.

**Does it fill a real job.** For UCLRCDE: **yes, one real job now** — the document stage. Convert the document to text on disk, grep only the search-relevant lines, and pass those lines to the quote extractor. That directly attacks the "pull exact quotes from a long document" cost and context problem. For APCCS: yes as a **measurement idea** — a per-turn meter of context, tokens, cost and time, and self-pruning of stale output. The harness itself is not a good fit for the free lane because it needs a frontier model.

**Competes or complements.** It **competes** with OpenCode as an agent harness and with the bash-only mini-SWE-agent loop already catalogued in `TOOLS_A_agents.md` / `TOOLS_A3_agents.md`. It **complements** UCLRCDE's document reader and APCCS's cost display. Its no-sandbox design also **raises the priority** of the Docker/off-phone isolation job (#202).

**Risks and blockers, each with a solution.**
- **No sandbox, and nothing asks first**: "Freehand has no sandbox: the model's commands run with your permissions and nothing asks first" ([README](https://github.com/microsoft/FreeHand)). **Solution:** run it only in a container/VM or a throwaway checkout; never on the phone runner that holds the merge token.
- **Needs a frontier model to win**; lower-tier models lose to their first-party harness. **Solution:** keep OpenCode primary on the free lanes; use FreeHand as an idea source, or trial it in Actions on one small task with an existing key only.
- **Alpha** (v0.1.x, 105 open issues, labelled Alpha). **Solution:** pin v0.1.3, run `freehand doctor`, and do not put it in the critical path.
- **No Termux/Android claim.** **Solution:** test `pip install freehand-ai` in Termux; if it fails, proot Debian arm64; otherwise keep it in Actions.
- **Keys and plan sign-ins** (`~/.freehand/auth.json`, ChatGPT plan). **Solution:** keep the file out of the repository, never print it, and use no new paid sign-up; an existing key or plan only.
- **The harness idea can be copied without the harness.** **Solution:** implement the document step as a small script in UCLRCDE (pdf-to-text on disk, grep, keep quote lines), not as a new dependency.

**Verdict: WIN — copy the idea.** The **disk-first document pattern** plugs into UCLRCDE's "understand document -> write searches -> run searches -> pull exact quotes" stages: keep the text on disk, grep the matching passages, send only those lines to the quote extractor, and show a context/cost meter. Copy the **self-pruning + meter** idea into APCCS. Do not replace OpenCode with FreeHand on the free lanes; the paper itself says weaker models lose.

---

## What each queued job should also consider

**itsaplan**
- **#201 (tier switching, swarm/dispatch, one main channel, degradation math):** its per-run queue, agent-to-agent workflow and cost-by-model ledger are a ready shape for the one-channel dispatch; compare its "agent as member" model and cost accounting before inventing another.
- **#200 (GitHub Copilot back end):** its runner already has a `copilot` preset; use it as the reference for Copilot CLI unattended flags and session resume.
- **#202 (Docker/off-phone isolation):** its stack is Docker Compose already; if ever tried, keep it a container-only service and never on the phone.
- **#199 (auto-merge):** it links PRs from five forges and moves issues on open/merge; do not let it merge — keep the phone runner's `Ready to merge.` gate.

**agentes.chat**
- **#201:** its router (code picks candidates, "up to four agents answer, or none") and budget-before-call are direct inputs to the swarm/dispatch and degradation math; consider a per-agent budget check before every model call.
- **#200:** it can run Claude Code or Codex on a connected computer under the signed-in plan, but Codex is "still in testing"; compare with the Copilot back end before choosing.
- **#202:** it is Docker Compose + Postgres and gives agents a computer/browser; borrow its isolation model only if it stays containerized off-phone.
- **#199:** it treats merge/deploy as an approval card that runs once, exactly as approved; copy that pattern into the phone runner's merge gate.

**Freehand**
- **#201:** its model-set timeouts and model-managed context are the degradation-math variables (turns, tokens, time); add a per-turn context/cost meter and let the model choose timeouts.
- **#200:** it supports OpenAI-compatible Chat Completions and a gateway, but Copilot is not a listed provider; the Copilot job keeps its own auth path and uses FreeHand only as a loop/prompt reference.
- **#202:** because it has no sandbox, it raises the priority of the Docker/off-phone isolation job; never run it on the merge-token lane.
- **#199:** it has no merge or approval concept; do not use it for the merge gate — `-p` is only an executor result.

---

## What we would do first (smallest first)

1. **Add a disk-first document step to UCLRCDE** — convert the document to text on disk, grep the search terms, pass only matching lines to the quote extractor, and record tokens/cost before and after. This is the Freehand idea, copied without the harness.
2. **Add one per-run cost/token line to the APCCS log** — the same fields itsaplan and agentes already track (agent, project, model, tokens, cost); no new service.
3. **Keep itsaplan and agentes.chat as design references** for the child panel: budget check before the call, approval card, router, event routine. Do not install either until a free Linux server is available.
4. **Do not use Freehand as the primary builder on free models** — the paper says lower-tier models lose. If trialled, pin v0.1.3, run it in Actions in a throwaway checkout, and keep OpenCode primary.
5. **No sign-ups and no paid keys** — every step above uses an existing free lane or copies an idea.

## Verification note

Every quote above is from the official README, docs page or project page linked beside it, checked on 2026-12-07. The counts and dates are from the GitHub API on the same date. No source was run. The separate re-check bot can reopen each link; where a page has changed since 2026-12-07, the page wins.

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you. The draft pull request is opened for you; review it and merge only if you agree. A separate bot run will re-open every source and check every claim.
