# SOLUTIONS R1 — APCCS brain and operations: routing, self-healing, auto-merge

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: the builder's main brain and operations — usage-cap-aware routing (P7), token cost (P9), agent reliability (P10), repairing failed runs (N1), reviewer timeouts on big Markdown PRs (N3), throughput past one Codex account (N7), safe auto-merge with undo (N9), run-until-milestone with provider failover (N12), tier/provider switching on error codes (D4), ~30 bring-your-own providers (D12), economics (D14), and APCCS features 1, 2, 4 and 8.

This is **research batch R1**. The inputs are `gh issue view 327` (rules 1–7: repos pushed on or after 2026-01-01, licence gate, no paid picks, no ToS-breaking, never invent a repo, one PR) and the APCCS scope in the R1 issue. `cheaper-inference/OmniRoute` is the gateway already chosen and `Conductor` is being built, so this file treats them as the base and looks for things that **complement** them.

**How this was checked.** Every repository named below was opened through the GitHub REST API on 2026-12-11 (`https://api.github.com/repos/<owner>/<repo>` for metadata and `/readme` for claims). `pushed_at`, stars and licence in the tables are that day's values. **Nothing was installed, run, or paid for.** Each candidate's API URL is in `REPO_LEDGER_2026-12.csv`. Around 55 repositories were checked; only the useful ones are argued below.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL and ISC = `reuse code` is allowed. GPL/AGPL = flag, **idea only**. No licence — or a source-available licence such as BSL — = **idea only**. A `NOASSERTION` licence from the API is treated as no licence even if the README shows a badge. CC0/CC-BY lists are reference only.

**One-line answer.** Keep **OmniRoute** as the gateway and add **`prompt-budget-router`** + **`OrcaRouter-Lite`** for hard budget/quota accounting; use **`QAMap`**, **`ContextIQ`** and **`TokenMaxxing`** to cut tokens; use **`code-guard`**, **`skylos`**, **`agents-shipgate`** and **`jfrog/agent-belt`** as the independent check/merge gates; repair failures with **Helix's fixable/flaky/human classification** and **`kai-linux/agent-os`**; unblock throughput with **`multi-agent-shogun`** / **`Octopus`**; gate merges with **`hadron`** / GitHub's merge queue and undo with `git revert`; and take the pragmatic lesson from everyone else: **with 0–6★ repos, copy the idea, do not put unreviewed code in the phone path.** The five-star-quality picks here are `QAMap`, `code-guard`, `skylos`, `prompt-budget-router`, `planning-with-files`, `agent-belt` and the existing OmniRoute.

## Summary table

| # | Requirement | Best picks | Honest decision |
|---|---|---|---|
| R1-1 | **P7** — use only bots that can do the job; respect usage caps/timeouts | `boolybmc/prompt-budget-router` + `Continuum-AI-Corp/OrcaRouter-Lite`; `Sheernox/cedr` for capability routing | **reuse code** (MIT) for quota guard + budget caps; `cedr` idea |
| R1-2 | **P9** — token cost (search, caching, shorter prompts) | `IvoryCanvas/QAMap` + `ancyonio/ContextIQ`; `YigitEfe-DEV/TokenMaxxing` | **reuse code** (both MIT) for the brief + context pack |
| R1-3 | **P10** — agent reliability, write-then-check, second-bot review, hidden instructions | `bobliang1979/code-guard` + `jfrog/agent-belt`; `seojoonkim/prompt-guard` | **reuse code** (MIT/Apache) for gates and injection scan |
| R1-4 | **N1** — failed runs nobody repairs; fix-it without re-issuing the whole task | `dakshjain-1616/Helix...` + `PR3MM/Self-Healing...`; `kai-linux/agent-os` | **copy idea** (small repos); the pattern is the win |
| R1-5 | **N3** — free reviewers time out on large Markdown PRs | `IvoryCanvas/QAMap` + `duriantaco/skylos` + `gossipcat-ai/gossipcat-ai` | **reuse code** (QAMap); **toolbox** the rest |
| R1-6 | **N7** — one ChatGPT/Codex task at a time; throughput needs other agents | `yohey-w/multi-agent-shogun` + `AIDotNet/Octopus` | **copy idea** (shogun); **toolbox** (Octopus) |
| R1-7 | **N9** — Owner's merge taps are the bottleneck; safe auto-merge with undo | `s0lda/hadron` Merge Gate + native auto-merge; `volekerb/hivemill` judge gate | **toolbox** + our own undo (`git revert`, merge queue) |
| R1-8 | **N12** — run to milestone/STOP, route around exhausted providers, resume | **OmniRoute** (chosen) + `decolua/9router` + `maneeshchaturvedi/resillm` | **toolbox** / **copy idea**; do not replace OmniRoute |
| R1-9 | **D4** — error codes → switch tier/provider; halt and recover | `maneeshchaturvedi/resillm` + `AndrewTtofi/llm-gateway` | **reuse code** (resillm) / **toolbox** |
| R1-10 | **D12** — ~30 providers; any model the user brings | `tashfeenahmed/freellmapi` + `Portkey-AI/gateway` + `AndrewTtofi/llm-gateway` | **toolbox**; OmniRoute already covers most |
| R1-11 | **D14** — cheapest certified tier, escalation rate | `Continuum-AI-Corp/OrcaRouter-Lite` + `NVIDIA-NeMo/Switchyard` | **reuse code** (OrcaRouter) / **toolbox** |
| R1-12 | **APCCS F1** — route ladder, swarm, session guard, approval cards | `OmniRoute`/`9router` + `clawnify/agent-permissions` + `OthmanAdi/planning-with-files` | **reuse code** (approval + planning); route ladder on OmniRoute |
| R1-13 | **APCCS F2** — swappable adapters, vendor CLIs, worktree per job, skill packs | `ClipboardHealth/groundcrew` + `Seth-Peters/treebox` + `mindsers/ohmyharness` | **reuse code** (all MIT/Apache) |
| R1-14 | **APCCS F4** — tests/merge gate, independent audit, slop gates, secrets, log chain | `duriantaco/skylos` + `ThreeMoonsLab/agents-shipgate` + `SleuthCo/clawshield-public` | **reuse code** / **toolbox** |
| R1-15 | **APCCS F8** — prompt optimizer, Jev-style decision model, RAG token saving, VM isolation, meters, auto tier switch | `QAMap` + `ContextIQ` + `treebox`/`mudroom` + `spenda` + `Switchyard` | **reuse code** / **toolbox**; decision model is ours to write |

---

## R1-1 — P7: route jobs only to bots that can do them, under usage caps and timeouts

The run should fail the *job*, not the *whole task*, and it must never silently spend money when a free pool hits `429`. Three layers are needed: a **hard local quota ledger**, a **per-agent budget cap**, and a **capability-aware route** so a simple job never lands on an exhausted or unsuitable bot.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [boolybmc/prompt-budget-router](https://github.com/boolybmc/prompt-budget-router) | MIT | 2026-12-10 | 0 | Pure-stdlib OpenAI-compatible proxy: SQLite WAL quota accounting from real `x-ratelimit-*` headers, a hard **`ZERO_OVERAGE_LOCK`** so a `429` never falls through to a paid key, deterministic zero-token offload. | **meets** the exact failure: "free pool exhausted → silently billed". | Python 3.10+ on phone/laptop/server | Free | 0★, one author, new | **reuse code** |
| [Continuum-AI-Corp/OrcaRouter-Lite](https://github.com/Continuum-AI-Corp/OrcaRouter-Lite) | MIT | 2026-12-08 | 4,301 | "Put a budget on every coding agent": per-agent daily spend caps, provider health, local prompts, self-hosted router; works with Claude Code, Codex, OpenCode, Cline. | **meets** per-bot usage meters + caps. | Server/router; menu-bar app (macOS) | Free, self-hosted | Menu-bar app is not phone-first; router part is | **reuse code** (router/quota) |
| [Sheernox/cedr](https://github.com/Sheernox/cedr) | Apache-2.0 | 2026-12-09 | 44 | One CLI/control panel that **routes work to the right coding agent**, merges multi-vendor reviews into one gate, pins skills/MCP, and monitors usage and limits. | **partial** — capability routing + limit awareness, not the quota ledger itself. | Rust CLI; laptop/server, phone-unfriendly build | Free | Young (44★) | **copy idea** |
| [tashfeenahmed/freellmapi](https://github.com/tashfeenahmed/freellmapi) | MIT | 2026-12-10 | 64,355 | Aggregates 87 free providers / 1,313 free endpoints behind one `/v1`, tracks **per-key usage so you stay under every free-tier cap**, and falls over on 429. | **partial** — overlaps OmniRoute; useful reference for free-tier accounting. | Node/Docker; laptop/server | Free tiers only; README says "personal experimentation only" | Very large aggregator; ToS varies per provider | **toolbox** |

**Recommendation.** Add `prompt-budget-router` in front of OmniRoute as the **last line of defence against paid fallthrough**, and take `OrcaRouter-Lite`'s per-agent budget objects for the bot usage meters (APCCS F8). Do **not** let `freellmapi` replace OmniRoute: its own README narrows it to personal experimentation, so treat it as a catalogue of free ceilings, not a production router. Capability routing ("can this bot do this job?") is small enough to write ourselves from `cedr`'s pattern: task type → required model class → available bot with a live quota.

---

## R1-2 — P9: token cost (search, caching, shorter prompts)

The cheapest token is the one you never send. The product already re-sends tool schemas, whole files and chat history every turn, so the gain here is **context shaping**, not another model.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [IvoryCanvas/QAMap](https://github.com/IvoryCanvas/QAMap) | MIT | 2026-11-30 | 23 | Builds one **size-limited local PR brief**: numbered diff, the tests and callers that name each changed function, history behind removed lines, easy-to-miss changes. **No LLM call, nothing uploaded**; measured **44% fewer tokens** (86.1M → 48.6M) on 42 public PRs. | **meets** — shorter prompts with evidence, no quality claim needed. | Node CLI; phone/laptop | Free | 23★; benchmark is their own | **reuse code** |
| [ancyonio/ContextIQ](https://github.com/ancyonio/ContextIQ) | MIT | 2026-08-20 | 4 | Local single-file AST graph in SQLite; serves a **token-budgeted "context pack"** of only the symbols relevant to a task, auto-refreshes, MCP server. | **meets** RAG-to-save-tokens for code. | Python; phone/laptop/server | Free, local embeddings not required | 4★, young | **reuse code** |
| [YigitEfe-DEV/TokenMaxxing](https://github.com/YigitEfe-DEV/TokenMaxxing) | MIT | 2026-10-28 | 12 | Rust repo-intelligence CLI: duplicate detection, context compression, prompt optimisation, context prioritisation. | **partial** — analysis and compression, not a runtime gate. | Rust binary; laptop | Free | Beta (v0.5) | **toolbox** |
| [Compresr-ai/Context-Gateway](https://github.com/Compresr-ai/Context-Gateway) | Apache-2.0 | 2026-10-21 | 646 | Agentic proxy that **compacts history in the background** so a long session does not stall at 75% context; works with Claude Code, Cursor, OpenClaw. | **partial** — solves long-session compaction, not per-file context. | Local binary; laptop/server | Free binary; a company behind it | Compaction quality is unverified by us | **toolbox** |
| [AryanGonsalves/trl-token-reduction](https://github.com/AryanGonsalves/trl-token-reduction) | Apache-2.0 | 2026-08-13 | 3 | Four measured levers: AST retrieval, prefix caching, deterministic fact-guard compression, cascade to small model. | **partial** — research build, but the measured "remove only what the model does not need" rule is the design guide. | Python/MCP | Free | Research status | **copy idea** |

**Recommendation.** Use **QAMap** exactly as written for every review/fix prompt and **ContextIQ** for code-context RAG; both are local and cheap. Keep `Context-Gateway` as the long-session safety valve, not the primary path. Copy `trl-token-reduction`'s rule that compression must be measured for quality neutrality before it is adopted.

---

## R1-3 — P10: agent reliability — write-then-check, second-bot review, hidden instructions

This is the highest-risk requirement because it combines code correctness and **prompt injection from web pages / issues / repos**. The pattern that keeps appearing in good 2026 work: the checker must be **independent of the writer**, and the gate must be **deterministic where possible**.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [bobliang1979/code-guard](https://github.com/bobliang1979/code-guard) | MIT | 2026-08-12 | 0 | Zero-dependency guardrail with **five gates**: static security, test regression, **fake-PASS detection**, LLM review, auto-fix, and a **failure ledger**; one-line GitHub Actions integration; blocks dangerous agent code before merge. | **meets** write-then-check + slop/fake-test gate + failure memory. | Python 3.9+; phone/laptop/Actions | Free | 0★, one author | **reuse code** |
| [jfrog/agent-belt](https://github.com/jfrog/agent-belt) | Apache-2.0 | 2026-11-18 | 19 | Runs reproducible multi-turn scenarios against the **real agent binary** (Claude Code, Codex, opencode, Goose…), scores with rule checks + workspace diffs + a **separate LLM judge**, and pins variance with `pass^k` and multi-judge consensus; git worktrees, optional Docker. | **meets** second-bot/independent-audit and "green means something". | Python 3.11+; laptop/Actions | Free | Young; runs real agents with user privileges | **reuse code** (harness) |
| [seojoonkim/prompt-guard](https://github.com/seojoonkim/prompt-guard) | MIT | 2026-04-22 | 182 | 840+ injection patterns, 10 languages, severity scoring, optional local model; dedicated to **indirect** injection in agent inputs. | **meets** hidden-instructions screen before the model. | Python 3.8+; phone/laptop/server | Free, API optional | Pattern lists drift; false positives | **reuse code** |
| [gossipcat-ai/gossipcat-ai](https://github.com/gossipcat-ai/gossipcat-ai) | MIT | 2026-10-13 | 40 | Multi-agent code-review mesh: reviewers from **different providers** cross-review each other, and agents that hallucinate get **deprioritised** over time. | **meets** independent second opinion; good for two-model checks. | TypeScript/MCP; laptop/server | Free (uses your keys) | 40★; mesh latency on large diffs | **toolbox** |
| [lasso-security/claude-hooks](https://github.com/lasso-security/claude-hooks) | MIT | 2026-01-08 | 273 | PostToolUse hook that **scans tool outputs** (files, web pages, command results) for indirect prompt injection and warns the agent. | **partial** — Claude Code specific, but the hook point is exactly right. | Node hook; laptop | Free | Host-specific, older (Jan) | **reuse code** |
| [bridge-mind/BridgeWard](https://github.com/bridge-mind/BridgeWard) | MIT | 2026-04-30 | 40 | "Skeptical reading" skill: provenance tagging, red-flag patterns, refusal templates, read-only injection auditor. | **partial** — a discipline, not a scanner. | Agent skill | Free | Not enforceable alone | **copy idea** |

**Recommendation.** Layer them: `prompt-guard` (or the `lasso` hook) on **input**, `code-guard` on the **diff**, `agent-belt`/`gossipcat` as the **independent judge**, and copy `BridgeWard`'s provenance rule into the system prompt. Never let the writer grade its own change. Note `gossipcat` and `agent-belt` both call external models, so route them through OmniRoute and cap their budget (R1-1).

---

## R1-4 — N1: failed runs nobody repairs; fix-it loop without re-issuing the whole task

The rule from the issue is 10–20× cost when the whole task is re-issued, so the repair loop must **reuse the failure evidence** and **classify** before it spends anything.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [dakshjain-1616/Helix-Self-Healing-CI-CD-Agent](https://github.com/dakshjain-1616/Helix-Self-Healing-CI-CD-Agent) | MIT | 2026-03-18 | 0 | Webhook → fetch logs → **classify fixable / flaky / human-needed** → patch, retry, or comment; **`main`/`master` are never touched**. | **meets** the classification and protected-branch safety. | Python server (needs public webhook) | Free | 0★; needs an internet-exposed endpoint | **copy idea** |
| [PR3MM/Self-Healing-Agentic-CICD](https://github.com/PR3MM/Self-Healing-Agentic-CICD) | MIT | 2026-06-25 | 3 | Reads failure logs, proposes a surgical fix, **re-runs checks in an isolated Docker sandbox**, and opens a PR only when the repair validates. | **meets** write-then-verify loop. | Python/LangGraph + Docker; server/laptop | Free | Demo-shaped; small | **copy idea** |
| [kai-linux/agent-os](https://github.com/kai-linux/agent-os) | MIT | 2026-12-01 | 7 | Turns GitHub issues into shipped PRs with **bounded execution, explicit human handoffs, retained scope, and evidence-based completion**; a "live worker lease" model. | **partial** — a full OS, heavier than a fix-it loop, but its handoff/lease vocabulary is right. | Server/desktop | Free | Very new; large surface | **copy idea** |
| [bobliang1979/code-guard](https://github.com/bobliang1979/code-guard) | MIT | 2026-08-12 | 0 | Its **failure ledger** remembers what failed so the next attempt does not repeat it. | **partial** — memory, not the loop. | Python; Actions | Free | Same repo as R1-3 | **reuse code** (ledger) |

**Recommendation.** Write our own fix-it loop using Helix's three-way classification: **fixable** → one bounded patch attempt in a worktree; **flaky** → retry once with the same artifact; **human-needed** → stop and show the evidence. Use `code-guard`'s failure ledger and `PR3MM`'s "only open a PR after the sandbox passes" rule. This is the "Sutura/Stitch vendored" path already planned; none of these repos is mature enough to be the runtime.

---

## R1-5 — N3: free-model reviewers time out on large Markdown PRs

The fix is not a bigger timeout; it is **not sending the whole document**. A review brief that fits the budget, plus deterministic checks that need no model, removes most of the timeout.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [IvoryCanvas/QAMap](https://github.com/IvoryCanvas/QAMap) | MIT | 2026-11-30 | 23 | Size-limited brief with the diff, callers/tests, and history; **no LLM**; measured 44% fewer review tokens. | **meets** — smaller input is the direct timeout fix. | Node CLI; phone/laptop | Free | Own benchmark | **reuse code** |
| [duriantaco/skylos](https://github.com/duriantaco/skylos) | Apache-2.0 | 2026-12-11 | 964 | Local PR gate that checks **deleted/skipped tests, packages that don't exist, security bugs, secrets, vulnerable deps, dead code, quality regressions**; no account. | **meets** the deterministic part; run it **before** the slow AI reviewer. | Python CLI; phone/laptop/Actions | Free | Some checks depth-limited | **toolbox** |
| [gossipcat-ai/gossipcat-ai](https://github.com/gossipcat-ai/gossipcat-ai) | MIT | 2026-10-13 | 40 | Splits review across several provider models and cross-checks them, so one slow free model is not the whole reviewer. | **partial** — more calls, but parallel and fault-tolerant. | TypeScript/MCP | Free (your keys) | Latency/cost of several calls | **toolbox** |
| [jfrog/agent-belt](https://github.com/jfrog/agent-belt) | Apache-2.0 | 2026-11-18 | 19 | Multi-judge consensus **after** deterministic rule checks; pins variance with repeat trials. | **partial** — evaluation harness, not a PR bot. | Python; laptop/Actions | Free | Setup weight | **toolbox** |

**Recommendation.** Order the review: `skylos` (seconds, no model) → `QAMap` brief → free-model reviewer with a **hard input cap** → optional second judge. For Markdown-heavy PRs, strip unchanged files and render only headings + changed blocks in the brief; that is the same context-shaping rule as R1-2.

---

## R1-6 — N7: one ChatGPT account means one Codex task at a time; throughput needs other agents

The product needs a **queue that can use several vendor CLIs at once**, each with its own account and its own isolated checkout. That is exactly the "swarm (up to 20 helpers)" + "vendor CLIs first" design.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [yohey-w/multi-agent-shogun](https://github.com/yohey-w/multi-agent-shogun) | MIT | 2026-08-06 | 1,419 | Runs ~10 coding agents in parallel (Claude Code, **Codex**, Copilot, Kimi, OpenCode, Cursor, Antigravity) through a tmux hierarchy with a dispatch layer; phone voice input. | **meets** multi-vendor throughput from one control point. | Shell/tmux; laptop/server | Free | Shell-heavy; needs each CLI signed in | **copy idea** |
| [AIDotNet/Octopus](https://github.com/AIDotNet/Octopus) | MIT | 2026-12-11 | 206 | Agentic dev environment for **62 agents**, Git worktrees, sandboxes, SSH tunnels, and **E2E-encrypted remote control from a phone**. | **meets** many vendors + phone control. | .NET 11 desktop (Windows/macOS/Linux) | Free | Desktop-first; no Termux path | **toolbox** |
| [greenfield-inc/Pane](https://github.com/greenfield-inc/Pane) | **AGPL-3.0** | 2026-12-11 | 725 | Terminal-first manager for any CLI agent, run locally or self-hosted, with a **Remote Pane phone browser** app. | **meets** phone-first multi-agent UI. | Node/Electron; laptop/server | Free | **AGPL → idea only**, do not paste | **copy idea only** |
| [Sheernox/cedr](https://github.com/Sheernox/cedr) | Apache-2.0 | 2026-12-09 | 44 | Routes work to the right agent across vendors and merges their reviews; monitors limits. | **partial** — routing, not execution UI. | Rust CLI | Free | Young | **toolbox** |

**Recommendation.** Copy `multi-agent-shogun`'s **dispatch-and-observe** shape (one queue, many vendor workers, tmux/log per worker) into Conductor, and use `Octopus` as the reference for worktrees + phone remote. Do not copy Pane (AGPL). Each worker must have its own account and its own checkout; that is also the N7 answer and the F2 answer.

---

## R1-7 — N9: Owner's merge taps are the bottleneck; safe auto-merge with undo

"Safe" means four things: only an `opencode/issue*`-style branch, no control files, all required checks green, and an independent second review; then **undo** means a recorded revert, not an apology. This repo's own AGENTS.md already defines the human-merge boundary, so the tool must respect it.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [s0lda/hadron](https://github.com/s0lda/hadron) | Apache-2.0 | 2026-12-10 | 34 | Isolated worktrees + OS sandboxing + an **automated Merge Gate**: edits stay off the active branch until they pass the gate; append-only log; AST edit-by-hash. | **meets** the gate half, and gives an auditable log for undo. | Rust/GPUI desktop; laptop/server | Free | GUI-first; 34★ | **toolbox** |
| [peter-evans/enable-pull-request-automerge](https://github.com/peter-evans/enable-pull-request-automerge) | MIT | 2026-11-24 | 145 | GitHub Action that turns on GitHub's **native auto-merge** once checks pass; no custom merge logic. | **meets** "merge when green" with GitHub as the authority. | GitHub Actions | Free | No undo by itself; native auto-merge only | **toolbox** |
| [volekerb/hivemill](https://github.com/volekerb/hivemill) | MIT | 2026-12-10 | 53 | Self-hosted runner: **one session per task**, a gate that **re-runs the proofs**, and a **fresh judge** before merge; every merged PR proven against its spec at a known cost. | **meets** the "independent judge + rerun" gate. | Go; server | Free | Young | **copy idea** |
| [github docs / native merge queue] | — | — | — | Native merge queue serialises merges and re-runs checks on the exact merge commit; `git revert` / a bot revert PR is the undo. | **meets** undo + serialisation with no new dependency. | GitHub | Free on public repo | Not a repo pick; capability already available | **toolbox** |

**Recommendation.** Do **not** build a custom merger. Enable GitHub native auto-merge from the action, require the checks + the second-bot `REVIEW VERDICT: PASS`, and keep a **revert job** that opens a revert PR and links the original merge SHA. The undo must be a recorded action in the log chain (F4), and the merged set must be capped exactly as AGENTS.md says (max 8/day, one fix round). `hadron` is the reference for the gate-and-log design if we later run merges outside GitHub.

---

## R1-8 — N12: run until a milestone/STOP/end, route around exhausted providers, resume

OmniRoute is chosen as the gateway, so this row is about **durability flags** around it: remember where you were, skip a provider that is out, and resume when limits lift.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute) | MIT | 2026-12-11 | 93,447 | **Already chosen.** 423 providers (66 free), 284 free models, smart routing, **quota-aware fallback**, caching, token compression, one OpenAI-compatible endpoint. | **meets** provider failover. | Node/Docker; laptop/server | Free to start | Very large; fast-moving | **toolbox** (base) |
| [decolua/9router](https://github.com/decolua/9router) | MIT | 2026-12-11 | 33,356 | 40+ providers with **auto-fallback to free/cheap models**, RTK token saving, works with Codex/Claude Code/OpenCode. | **partial** — an alternative to OmniRoute; useful as a second route. | Node/Docker | Free | Duplicate of chosen gateway | **copy idea** (fallback policy) |
| [maneeshchaturvedi/resillm](https://github.com/maneeshchaturvedi/resillm) | MIT | 2026-12-02 | 3 | Transparent proxy adding **retries, provider fallbacks, circuit breakers, budget controls**; zero code change. | **meets** the "halt and recover" mechanics. | Go; server/laptop | Free | 3★, young | **reuse code** |
| [NVIDIA-NeMo/Switchyard](https://github.com/NVIDIA-NeMo/Switchyard) | Apache-2.0 | 2026-12-11 | 3,873 | Library that **chooses which model handles each request** from cost/latency/success; embeddable Rust core with OpenAI/Anthropic compatibility. | **partial** — routing policy, not a resumable job store. | Rust/Python; server | Free | Embedding work | **toolbox** |

**Recommendation.** Keep OmniRoute as the only gateway. Add a **job checkpoint file** (plain JSON/Markdown, same as `planning-with-files`) that records milestone, last good step and the provider that failed; on resume, re-read it and re-enter at the last verified step. Use `resillm`'s circuit-breaker semantics (closed → open after N failures → half-open probe) rather than a naive retry loop.

---

## R1-9 — D4: error codes → switch tier or provider; halt and recover

This is the legal-engine version of the same machinery: map `429` / `5xx` / timeout / context-overflow to a **typed action** (retry same, switch tier, switch provider, halt), and never loop.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [maneeshchaturvedi/resillm](https://github.com/maneeshchaturvedi/resillm) | MIT | 2026-12-02 | 3 | Classifies failures, retries idempotent calls, **falls back across providers**, opens a circuit breaker, enforces budget. | **meets** — the mechanism. Add our own error-code table. | Go proxy | Free | Young | **reuse code** |
| [AndrewTtofi/llm-gateway](https://github.com/AndrewTtofi/llm-gateway) | MIT | 2026-12-07 | 3 | One OpenAI/Anthropic endpoint with **fallback, circuit breakers, per-key limits, cost tracking**, and provider-specific parameter rules. | **meets** switching + accounting. | Python/FastAPI; server | Free | 3★ | **toolbox** |
| [NVIDIA-NeMo/Switchyard](https://github.com/NVIDIA-NeMo/Switchyard) | Apache-2.0 | 2026-12-11 | 3,873 | Picks the model per request by cost/latency/success; a natural "switch tier" policy. | **partial** — policy, not error handling. | Rust/Python | Free | Embedding work | **toolbox** |
| [Continuum-AI-Corp/OrcaRouter-Lite](https://github.com/Continuum-AI-Corp/OrcaRouter-Lite) | MIT | 2026-12-08 | 4,301 | Provider health + spend caps; a good place to read "this provider is down/over budget". | **partial** | Server | Free | Menu-bar focus | **toolbox** |

**Recommendation.** Keep one small table in the repo: `error_class → action → backoff → next_tier`. Use `resillm` as the execution shell and `OrcaRouter`/OmniRoute health as inputs. Halt means **write the checkpoint and exit 0 to a human**, not a spin.

---

## R1-10 — D12: about 30 providers; any model the user brings

OmniRoute already claims far more than 30; the real requirement is **BYO key/endpoint without code changes** and a **catalogue we can trust**. These are the strongest BYO references.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [tashfeenahmed/freellmapi](https://github.com/tashfeenahmed/freellmapi) | MIT | 2026-12-10 | 64,355 | 87 free providers / 1,313 endpoints + **any custom OpenAI-compatible endpoint**, encrypted keys, per-key usage. | **meets** breadth + BYO. | Node/Docker | Free | Own README: personal experimentation | **toolbox** (catalogue) |
| [Portkey-AI/gateway](https://github.com/Portkey-AI/gateway) | MIT | 2026-11-20 | 13,503 | 250+ models / 40+ providers, one API, fallback and guardrails; Gateway 2.0 pre-release is merging enterprise core into open source. | **meets** breadth. | Node/Docker | Free self-host; hosted tier is paid (not needed) | 2.0 pre-release churn | **toolbox** |
| [AndrewTtofi/llm-gateway](https://github.com/AndrewTtofi/llm-gateway) | MIT | 2026-12-07 | 3 | Add **any OpenAI-compatible API** (vLLM, LM Studio, OpenRouter…) in `config/models.yaml`; native Anthropic + OpenAI adapters. | **meets** BYO with no code change. | Python/FastAPI | Free | 3★ | **toolbox** |
| [QuantumNous/new-api](https://github.com/QuantumNous/new-api) | **AGPL-3.0** | 2026-12-10 | 53,326 | 200+ models / 35+ providers, load balancing, cost accounting. | **partial** — excellent breadth. | Go/Docker | Free self-host | **AGPL → idea only** | **copy idea only** |

**Recommendation.** Do not add a second aggregator. Instead, extract `freellmapi`'s **provider catalogue fields** (auth style, base URL, model list, free-tier ceiling) and `llm-gateway`'s **config-driven adapter** shape into our own `providers.yaml`, which OmniRoute can import. Keep `new-api` only as a feature checklist.

---

## R1-11 — D14: economics — cheapest certified tier, escalation rate

The metric to optimise is **cost per certified answer**, not cost per token. That needs (a) a spend meter per agent/tier, (b) a routing policy that prefers the cheapest tier that passes, and (c) an escalation counter.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [Continuum-AI-Corp/OrcaRouter-Lite](https://github.com/Continuum-AI-Corp/OrcaRouter-Lite) | MIT | 2026-12-08 | 4,301 | Per-agent **daily budget caps** + spend view across providers; local prompts. | **meets** the meter and the cap. | Server/router | Free | Menu-bar focus | **reuse code** |
| [NVIDIA-NeMo/Switchyard](https://github.com/NVIDIA-NeMo/Switchyard) | Apache-2.0 | 2026-12-11 | 3,873 | Explicitly balances **task success, cost, latency** when choosing a model. | **meets** the cheapest-that-passes policy. | Rust/Python | Free | Embedding work | **toolbox** |
| [boolybmc/prompt-budget-router](https://github.com/boolybmc/prompt-budget-router) | MIT | 2026-12-10 | 0 | Exact header-based accounting and a hard no-overage lock; gives a trustworthy denominator for "cost per answer". | **meets** accounting honesty. | Python | Free | 0★ | **reuse code** |
| [sshnaidm/spenda](https://github.com/sshnaidm/spenda) | Apache-2.0 | 2026-10-20 | 7 | Local dashboard for **token usage, cost, models, projects, sessions** from Codex/OpenCode/Claude Code/Cursor; SQLite, no telemetry. | **partial** — reporting, not routing. | Python; phone/laptop | Free | Reads local histories only | **toolbox** |

**Recommendation.** Record three numbers per job in the log chain: `tier_used`, `cost_estimate`, `escalated?`. Then "cheapest certified tier" is a lookup: lowest-cost tier whose pass rate on the gold set is within the floor. `spenda` is the cheap way to get the first dashboard; `OrcaRouter` is the enforcement.

---

## R1-12 — APCCS F1: main brain — route ladder, swarm, session guard, approval cards

The brain is a **queue + gate**, not a model. The route ladder must be `local → free → plan`, never paid silently; the session guard must survive `/clear`; approvals must be explicit.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute) / [decolua/9router](https://github.com/decolua/9router) | MIT | 2026-12-11 | 93,447 / 33,356 | Free-first route ladder with auto-fallback and local/custom endpoints; 9router adds RTK token saving. | **meets** the ladder. | Node/Docker | Free | Large; already chosen | **toolbox** (OmniRoute) / **copy idea** |
| [OthmanAdi/planning-with-files](https://github.com/OthmanAdi/planning-with-files) | MIT | 2026-12-09 | 28,484 | Crash-proof Markdown plans; **resume after `/clear` and compaction**; per-turn re-injection against context rot; deterministic completion gate; works with 60+ agents including OpenCode/Codex. | **meets** session guard + handoff. | Agent skill, any OS | Free | Skill must be ported to our format | **reuse code** |
| [clawnify/agent-permissions](https://github.com/clawnify/agent-permissions) | MIT | 2026-11-20 | 1 | Three-bucket **allow / deny / ask** policy for tool calls, in-chat approval, `allow-always` learning. | **meets** approval cards. | Node plugin (OpenClaw) | Free | Host-specific; 1★ | **reuse code** (policy shape) |
| [sakthiharisht/mcp-policy-gateway](https://github.com/sakthiharisht/mcp-policy-gateway) | MIT | 2026-12-09 | 0 | Drop-in governance proxy: least-privilege tool policy, **human approval for destructive writes**, PII/secret redaction, runaway-loop breaker, audit log. | **meets** approvals + audit. | Python 3.12+ | Free | 0★ | **toolbox** |
| [Compresr-ai/Context-Gateway](https://github.com/Compresr-ai/Context-Gateway) | Apache-2.0 | 2026-10-21 | 646 | Background history compaction so the session does not stall. | **partial** — session guard. | Local binary | Free | Unverified compaction quality | **toolbox** |

**Recommendation.** Copy the **queue + route-ladder + approval** shape; do not adopt a framework. Use `planning-with-files`'s three-file plan as the session guard because it is plain Markdown and survives a fresh phone. Approval cards should be a small policy table (tool, risk, ask/deny) modelled on `agent-permissions`, with every decision appended to the log chain.

---

## R1-13 — APCCS F2: helpers — swappable adapters, vendor CLIs, one worktree per job, skill packs

"Isolation per job" is now a solved commodity in 2026. Use a worktree + sandbox tool rather than inventing one.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [ClipboardHealth/groundcrew](https://github.com/ClipboardHealth/groundcrew) | MIT | 2026-12-10 | 70 | Dispatching a backlog to local interactive agents, **one git worktree per task, sandboxed by default**. | **meets** worktree-per-job. | Node CLI; laptop/server | Free | Young | **reuse code** |
| [Seth-Peters/treebox](https://github.com/Seth-Peters/treebox) | Apache-2.0 | 2026-12-04 | 9 | Isolated, ready-to-run **git worktrees**, host-native or Docker-sandboxed; create/attach/tear down. | **meets** isolation. | Python 3.11+; macOS/Linux | Free | 9★ | **reuse code** |
| [mindsers/ohmyharness](https://github.com/mindsers/ohmyharness) | MIT | 2026-12-07 | 4 | Docker sandbox with your rules/skills/MCP already inside, worktree isolation, editor attach, code graph; "declare once, switch harness". | **meets** swappable adapters + skill packs. | Docker; laptop/server | Free | Early (0.16); Claude-first | **toolbox** |
| [AIDotNet/Octopus](https://github.com/AIDotNet/Octopus) | MIT | 2026-12-11 | 206 | 62 agents, worktrees, sandboxes, mobile remote. | **meets** multiple vendor adapters. | .NET desktop | Free | Desktop-only | **toolbox** |
| [gsalucci/boxd](https://github.com/gsalucci/boxd) | MIT | 2026-12-09 | 6 | One container/VM per worktree on **your own build server**, caches kept. | **partial** — server-first. | Void/Debian host | Free | Needs build server | **toolbox** |

**Recommendation.** Use `treebox` or `groundcrew` for the worktree lifecycle and `ohmyharness`'s "declare once, switch harness" idea for adapters. Skill packs should be **copied in and hash-pinned**, never fetched from the web at run time — that is the prompt-injection boundary (R1-3).

---

## R1-14 — APCCS F4: checks and safety — merge gate, independent audit, slop gates, secrets, log chain

This is where a builder earns trust. Prefer **deterministic** checks first, an **independent** model second, and a **tamper-evident log** always.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [duriantaco/skylos](https://github.com/duriantaco/skylos) | Apache-2.0 | 2026-12-11 | 964 | PR gate: deleted/skipped tests, non-existent packages, security bugs, secrets, vulnerable deps, quality regressions, dead code; local, no account. | **meets** slop + secrets + dependency gate. | Python CLI; phone/laptop/Actions | Free | Depth varies | **reuse code** |
| [ThreeMoonsLab/agents-shipgate](https://github.com/ThreeMoonsLab/agents-shipgate) | Apache-2.0 | 2026-12-07 | 87 | **Deterministic merge gate** for AI-generated capability changes: local-first, static, no LLM/network; shows exactly what the agent's change added. | **meets** "no invented capabilities" gate. | Python CLI + Action | Free | Narrow to agent capability surfaces | **reuse code** |
| [bobliang1979/code-guard](https://github.com/bobliang1979/code-guard) | MIT | 2026-08-12 | 0 | Five gates including **fake-PASS** detection and a failure ledger. | **meets** anti-fake-test + readable failure record. | Python | Free | 0★ | **reuse code** |
| [SleuthCo/clawshield-public](https://github.com/SleuthCo/clawshield-public) | Apache-2.0 | 2026-03-26 | 132 | Proxy scans every message for **prompt injection, PII and secrets**; YAML policy, audit log. | **meets** privacy filter + secret scan at the boundary. | Go/Docker | Free | Tied to OpenClaw shape | **toolbox** |
| [aliengiraffe/vigilante](https://github.com/aliengiraffe/vigilante) | Apache-2.0 | 2026-12-07 | 43 | Sandbox-first control plane: one worktree, **strict credential scoping, full audit logs**, issue→PR pipeline. | **meets** log chain + credential scoping. | Go CLI; laptop/server | Free | Young | **toolbox** |
| [jfrog/agent-belt](https://github.com/jfrog/agent-belt) | Apache-2.0 | 2026-11-18 | 19 | Independent multi-judge scoring + `pass^k` variance. | **meets** independent audit. | Python | Free | Setup weight | **toolbox** |

**Recommendation.** Gate order: `code-guard` (dangerous code, fake tests, failure ledger) → `skylos` (secrets/vulns/dead code) → `agents-shipgate` (capability diff) → tests → independent judge (`agent-belt`/second bot) → auto-merge (R1-7). Write every decision as an append-only JSONL line with a hash of the previous line; `vigilante`'s audit-log design is the reference.

---

## R1-15 — APCCS F8: prompt optimizer, Jev-style decision model, RAG token saving, VM isolation, usage meters, auto tier switching

This row is the "beyond" toolbox the product needs to stay cheap and safe. No single repo does all of it; the picks are per sub-problem.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [IvoryCanvas/QAMap](https://github.com/IvoryCanvas/QAMap) | MIT | 2026-11-30 | 23 | Local, size-limited review/context brief; 44% token cut. | **meets** RAG-to-save-tokens + prompt shaping. | Node CLI | Free | Own benchmark | **reuse code** |
| [ancyonio/ContextIQ](https://github.com/ancyonio/ContextIQ) | MIT | 2026-08-20 | 4 | AST context pack in SQLite, token-budgeted, MCP. | **meets** code RAG. | Python | Free | Young | **reuse code** |
| [Kernel-Hunter/mudroom](https://github.com/Kernel-Hunter/mudroom) | MIT | 2026-12-10 | 22 | Runs agents in a **local VM on a clone**, then review changes like a PR — strong isolation for research that may meet injection. | **meets** VM isolation. | Mac app; Linux/Windows CLI | Free | Mac-first | **toolbox** |
| [Seth-Peters/treebox](https://github.com/Seth-Peters/treebox) | Apache-2.0 | 2026-12-04 | 9 | Docker-sandboxed worktrees. | **meets** container isolation. | Python | Free | 9★ | **reuse code** |
| [sshnaidm/spenda](https://github.com/sshnaidm/spenda) | Apache-2.0 | 2026-10-20 | 7 | Local token/cost/session dashboard with SQLite. | **meets** usage meter. | Python | Free | Reporting only | **toolbox** |
| [NVIDIA-NeMo/Switchyard](https://github.com/NVIDIA-NeMo/Switchyard) | Apache-2.0 | 2026-12-11 | 3,873 | Per-request cost/latency/success routing. | **meets** auto tier switching. | Rust/Python | Free | Embedding work | **toolbox** |

**Recommendation.** Build the **Jev-style decision model** ourselves as a tiny expected-value table over `(tier, expected_pass_rate, cost, latency, escalation_penalty)` fed by `spenda`/OmniRoute and the gold set; none of the repos above is that model, and pretending otherwise would be dishonest. For isolation, use Docker worktrees (`treebox`) for normal jobs and a VM (`mudroom`) only for research that reads untrusted web/issues. Auto tier switching is `Switchyard`/OmniRoute policy plus the D4 table.

---

## Beyond what was asked

Useful tools that complement the builder and Conductor, checked the same day. Some are already used above; the rest are worth a trial.

| Tool | Licence | pushed_at | ★ | Why it complements us | Decision |
|---|---|---|---|---|---|
| [IvoryCanvas/QAMap](https://github.com/IvoryCanvas/QAMap) | MIT | 2026-11-30 | 23 | Local PR brief that cuts review tokens ~44% with no LLM call — ideal for free-model reviewers that time out. | **reuse code** |
| [duriantaco/skylos](https://github.com/duriantaco/skylos) | Apache-2.0 | 2026-12-11 | 964 | Deterministic PR gate: skipped tests, fake packages, secrets, vulns, dead code. Run before any model. | **reuse code** |
| [OthmanAdi/planning-with-files](https://github.com/OthmanAdi/planning-with-files) | MIT | 2026-12-09 | 28,484 | Plain-Markdown plan that survives `/clear`/compaction — the session guard and resume note in one. | **reuse code** |
| [bobliang1979/code-guard](https://github.com/bobliang1979/code-guard) | MIT | 2026-08-12 | 0 | Five gates + fake-PASS detection + failure ledger in one zero-dependency tool. | **reuse code** |
| [boolybmc/prompt-budget-router](https://github.com/boolybmc/prompt-budget-router) | MIT | 2026-12-10 | 0 | Hard zero-overage lock and exact header accounting — the guard against silent paid fallback. | **reuse code** |
| [Sheernox/cedr](https://github.com/Sheernox/cedr) | Apache-2.0 | 2026-12-09 | 44 | Routes work to the right agent, merges multi-vendor reviews, monitors usage/limits. | **toolbox** |
| [tokensafe-dev/tokensafe](https://github.com/tokensafe-dev/tokensafe) | Apache-2.0 | 2026-12-10 | 47 | Cuts what the agent reads, checks the running app, and gates review; one local install. | **toolbox** |
| [Compresr-ai/Context-Gateway](https://github.com/Compresr-ai/Context-Gateway) | Apache-2.0 | 2026-10-21 | 646 | Background history compaction so long runs do not stall at the context limit. | **toolbox** |
| [chipfighter/context-attachment-manager](https://github.com/chipfighter/context-attachment-manager) | MIT | 2026-12-11 | 848 | Replaces old images with IDs and re-fetches after compaction — keeps image-heavy chats fast. | **toolbox** |
| [seojoonkim/prompt-guard](https://github.com/seojoonkim/prompt-guard) | MIT | 2026-04-22 | 182 | 840+ indirect-injection patterns, 10 languages, severity scoring. | **reuse code** |
| [lasso-security/claude-hooks](https://github.com/lasso-security/claude-hooks) | MIT | 2026-01-08 | 273 | PostToolUse scan of files/web/command output for indirect injection. | **reuse code** |
| [BridgeWard](https://github.com/bridge-mind/BridgeWard) | MIT | 2026-04-30 | 40 | Provenance-tagging / skeptical-reading discipline for untrusted content. | **copy idea** |
| [DaoyuanLi2816/RepoGuardBench](https://github.com/DaoyuanLi2816/RepoGuardBench) | MIT | 2026-10-03 | 76 | Benchmarks whether a local coding agent keeps fixing the bug when repo content tries to redirect it. | **toolbox** (test suite) |
| [SleuthCo/clawshield-public](https://github.com/SleuthCo/clawshield-public) | Apache-2.0 | 2026-03-26 | 132 | Proxy for injection/PII/secrets with YAML policy and audit log. | **toolbox** |
| [jfrog/agent-belt](https://github.com/jfrog/agent-belt) | Apache-2.0 | 2026-11-18 | 19 | Independent multi-judge scoring and `pass^k` variance for agent changes. | **toolbox** |
| [ClipboardHealth/groundcrew](https://github.com/ClipboardHealth/groundcrew) | MIT | 2026-12-10 | 70 | One worktree per task, sandboxed by default. | **reuse code** |
| [Seth-Peters/treebox](https://github.com/Seth-Peters/treebox) | Apache-2.0 | 2026-12-04 | 9 | Isolated worktrees, host or Docker. | **reuse code** |
| [Kernel-Hunter/mudroom](https://github.com/Kernel-Hunter/mudroom) | MIT | 2026-12-10 | 22 | Local VM clone + PR-style review; strongest isolation for untrusted research. | **toolbox** |
| [mindsers/ohmyharness](https://github.com/mindsers/ohmyharness) | MIT | 2026-12-07 | 4 | "Declare once, switch harness" with your rules/skills/MCP inside a sandbox. | **toolbox** |
| [AIDotNet/Octopus](https://github.com/AIDotNet/Octopus) | MIT | 2026-12-11 | 206 | 62 agents, worktrees, sandboxes, encrypted phone remote. | **toolbox** |
| [yohey-w/multi-agent-shogun](https://github.com/yohey-w/multi-agent-shogun) | MIT | 2026-08-06 | 1,419 | Parallel vendor CLIs through a dispatch hierarchy; a working N7 reference. | **copy idea** |
| [sshnaidm/spenda](https://github.com/sshnaidm/spenda) | Apache-2.0 | 2026-10-20 | 7 | Local token/cost dashboard for Codex/OpenCode/Claude Code/Cursor. | **toolbox** |
| [heyuehuan/dashboard-for-claude-code](https://github.com/heyuehuan/dashboard-for-claude-code) | MIT | 2026-12-10 | 6 | Private local analytics for sessions/costs/tools. | **toolbox** |
| [nphardorworse/claude-dashboard](https://github.com/nphardorworse/claude-dashboard) | MIT | 2026-11-17 | 7 | Visualises what loads each session and tracks usage per project. | **toolbox** |
| [YigitEfe-DEV/TokenMaxxing](https://github.com/YigitEfe-DEV/TokenMaxxing) | MIT | 2026-10-28 | 12 | Rust repo-intelligence and context compression. | **toolbox** |
| [AryanGonsalves/trl-token-reduction](https://github.com/AryanGonsalves/trl-token-reduction) | Apache-2.0 | 2026-08-13 | 3 | Four measured token levers with quality-neutrality tests. | **copy idea** |
| [Portkey-AI/gateway](https://github.com/Portkey-AI/gateway) | MIT | 2026-11-20 | 13,503 | Broad BYO gateway with fallback/guardrails; useful second reference. | **toolbox** |
| [NVIDIA-NeMo/Switchyard](https://github.com/NVIDIA-NeMo/Switchyard) | Apache-2.0 | 2026-12-11 | 3,873 | Embeddable cost/latency/success model picker. | **toolbox** |
| [katanemo/plano](https://github.com/katanemo/plano) | Apache-2.0 | 2026-12-01 | 7,148 | AI-native proxy for agent routing/orchestration + guardrails; architecture reference. | **toolbox** |
| [vrajpal-jhala/langgraph-harness](https://github.com/vrajpal-jhala/langgraph-harness) | MIT | 2026-12-10 | 33 | Self-hosted PR/issue agent with project context; production history. | **toolbox** |
| [bluebear-io/baloo-bear](https://github.com/bluebear-io/baloo-bear) | MIT | 2026-12-10 | 39 | Self-hosted GitHub App for AI PR review. | **toolbox** |
| [krishagarwal314/CodeJury](https://github.com/krishagarwal314/CodeJury) | MIT | 2026-08-06 | 151 | Two-model jury from different providers — a concrete second-opinion design. | **copy idea** |
| [volekerb/hivemill](https://github.com/volekerb/hivemill) | MIT | 2026-12-10 | 53 | One session per task, gate re-runs proofs, fresh judge, known cost. | **copy idea** |
| [s0lda/hadron](https://github.com/s0lda/hadron) | Apache-2.0 | 2026-12-10 | 34 | Worktrees + OS sandbox + automated Merge Gate + append-only log. | **toolbox** |
| [ThreeMoonsLab/agents-shipgate](https://github.com/ThreeMoonsLab/agents-shipgate) | Apache-2.0 | 2026-12-07 | 87 | Deterministic merge gate for agent capability changes. | **reuse code** |
| [gossipcat-ai/gossipcat-ai](https://github.com/gossipcat-ai/gossipcat-ai) | MIT | 2026-10-13 | 40 | Cross-review mesh that demotes hallucinating reviewers. | **toolbox** |
| [arun-mi/cheapskate](https://github.com/arun-mi/cheapskate) | MIT | 2026-09-20 | 2 | Tool pruning + SLM fallback for LangChain agents. | **copy idea** |
| [mcpHQ/ai-gateway](https://github.com/mcpHQ/ai-gateway) | Apache-2.0 | 2026-11-03 | 50 | Gateway with routing, fallback, cache, budgets, threat detection. | **toolbox** |
| [miiidev/freemaxxing](https://github.com/miiidev/freemaxxing) | none | 2026-09-05 | 1 | Pools free-tier models with rate-limit failover. | **idea only** (no licence) |
| [Selen-W/Agent-Permission-Gateway-Agent-IAM](https://github.com/Selen-W/Agent-Permission-Gateway-Agent-IAM) | MIT | 2026-08-14 | 2 | IAM + policy firewall + approval workflow + audit log for agents. | **toolbox** |
| [tanmaytoraskar258-code/Ai-Agent-Permission-Firewall](https://github.com/tanmaytoraskar258-code/Ai-Agent-Permission-Firewall) | MIT | 2026-08-18 | 1 | Intercept-first policy engine with HITL approval for high-risk tool calls. | **toolbox** |
| [Sompote/tiger_cowork](https://github.com/Sompote/tiger_cowork) | MIT | 2026-07-06 | 66 | Parallel agents across providers, context compression, checkpoint recovery. | **toolbox** |
| [automerge/automerge](https://github.com/automerge/automerge) | MIT | 2026-12-11 | 6,781 | Name collision: a CRDT, not PR auto-merge. | **reject** (wrong topic) |

---

## Not picked, and why

- **AGPL / BSL / no licence (idea only, never paste):** [QuantumNous/new-api](https://github.com/QuantumNous/new-api) (AGPL), [greenfield-inc/Pane](https://github.com/greenfield-inc/Pane) (AGPL), [golutra/golutra](https://github.com/golutra/golutra) (README: BSL 1.1; API `NOASSERTION`), [huanchong-99/SoloDawn](https://github.com/huanchong-99/SoloDawn) (`NOASSERTION`), [PicadoLabs/ai-model-router](https://github.com/PicadoLabs/ai-model-router) (`NOASSERTION`; README badge claims Apache but the licence is not detected), [miiidev/freemaxxing](https://github.com/miiidev/freemaxxing) (no licence). Their architectures are useful; their code is not.
- **Paid or hosted-only:** `Portkey` hosted tier, `Mergify`-style hosted merge queues and `Compresr`'s hosted service were **not** picked. Only the self-hosted/open parts above are. Nothing here requires a subscription.
- **Wrong topic / name collision:** `automerge/automerge` is a CRDT, not shared PR automerge — rejected.
- **Too heavy for the phone path today:** `AIDotNet/Octopus` (desktop .NET), `Kernel-Hunter/mudroom` (Mac-first), `greenfield-inc/Pane` (Electron + AGPL). Keep them as laptop/server references, not phone runtime.
- **Very young (0–7★):** `prompt-budget-router`, `code-guard`, `Helix`, `PR3MM`, `sakthiharisht/mcp-policy-gateway`, `clawnify/agent-permissions`, `treebox`, `ohmyharness`. They are worth **reading and copying**, but pin/review before any goes into the phone path. The higher-star picks (`QAMap`, `skylos`, `planning-with-files`, `agent-belt`, `OrcaRouter-Lite`, OmniRoute) are the ones safe to trial first.
- **ToS note:** several gateways aggregate free tiers. Their own READMEs limit use to personal experimentation; the product must use **Micah's existing keys and local models**, not automate consumer web chats.

---


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[AIDotNet/Octopus](https://github.com/AIDotNet/Octopus/commit/76dff5dc71bd6b48f8a2167c025a69f168630b41) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[aliengiraffe/vigilante](https://github.com/aliengiraffe/vigilante/commit/b68adaa3f9974e0e4edb63155cbfa6370829a3a1) | last commit: 2026-12-07 | stable | Apache-2.0 | Independent local prototype
[ancyonio/ContextIQ](https://github.com/ancyonio/ContextIQ/commit/a5096297ca68248bdb2629d7533bf3a6e3653429) | last commit: 2026-08-20 | alpha | MIT | Independent local prototype
[AndrewTtofi/llm-gateway](https://github.com/AndrewTtofi/llm-gateway/commit/4f46c1bf5df726f551e25a67c848df7781195a16) | last commit: 2026-10-06 | stable | MIT | Independent local prototype
[arun-mi/cheapskate](https://github.com/arun-mi/cheapskate/commit/ecc2c4661e816c31f1925a1ab8fdbb4e54556d1c) | last commit: 2026-09-20 | alpha | MIT | Independent local prototype
[AryanGonsalves/trl-token-reduction](https://github.com/AryanGonsalves/trl-token-reduction/commit/86584272e347fb0228cbdc1e8c6e0b82b5949601) | last commit: 2026-08-13 | alpha | Apache-2.0 | Independent local prototype
[automerge/automerge](https://github.com/automerge/automerge/commit/d38fa0e14b66488c164d0372d50f6369f31f9a33) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[bluebear-io/baloo-bear](https://github.com/bluebear-io/baloo-bear/commit/ce72367ace64810fc369865af2119cd813851e80) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[bobliang1979/code-guard](https://github.com/bobliang1979/code-guard/commit/555285cbd80af93aafa26bfef7170a6ff09e2fc0) | last commit: 2026-08-12 | alpha | MIT | Independent local prototype
[boolybmc/prompt-budget-router](https://github.com/boolybmc/prompt-budget-router/commit/382ef1ac7cf560851c268f469907e62fc13ef03e) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[bridge-mind/BridgeWard](https://github.com/bridge-mind/BridgeWard/commit/77756767a646d34faf5b782f1df4ac4632d286d3) | last commit: 2026-04-30 | alpha | MIT | Independent local prototype
[cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute/commit/0fb41d211dedc22ffb30fcd8a6b704435fcddcb7) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[chipfighter/context-attachment-manager](https://github.com/chipfighter/context-attachment-manager/commit/7c236d9009addee7f48a8215d1853cf0d77f0c35) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[clawnify/agent-permissions](https://github.com/clawnify/agent-permissions/commit/58b975c68fdfc1a88c523f023f6bacd6d85d7b05) | last commit: 2026-11-20 | alpha | MIT | Independent local prototype
[ClipboardHealth/groundcrew](https://github.com/ClipboardHealth/groundcrew/commit/173251e1bc8903c740ac54db5de28cc30e7f0036) | last commit: 2026-12-14 | alpha | MIT | Independent local prototype
[Compresr-ai/Context-Gateway](https://github.com/Compresr-ai/Context-Gateway/commit/9f419beb0015a3c1094b1c567abd6aff196cb9ee) | last commit: 2026-06-15 | alpha | Apache-2.0 | Independent local prototype
[Continuum-AI-Corp/OrcaRouter-Lite](https://github.com/Continuum-AI-Corp/OrcaRouter-Lite/commit/7fd7b05a52cc2bdc4e5f90e52e59e962b1c6498e) | last commit: 2026-12-04 | alpha | MIT | Independent local prototype
[dakshjain-1616/Helix-Self-Healing-CI-CD-Agent](https://github.com/dakshjain-1616/Helix-Self-Healing-CI-CD-Agent/commit/5dc054633f025682a321c100d2c83c79e2008f93) | last commit: 2026-03-18 | alpha | MIT | Independent local prototype
[DaoyuanLi2816/RepoGuardBench](https://github.com/DaoyuanLi2816/RepoGuardBench/commit/49d6e51b5189f1f49a948bf360ed73d9487548a3) | last commit: 2026-10-03 | stable | MIT | Independent local prototype
[decolua/9router](https://github.com/decolua/9router/commit/44e0aa4ffabc1ea8665b12a5de2a5bfb127a9cfd) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[duriantaco/skylos](https://github.com/duriantaco/skylos/commit/d48fe58a6b16d4428a603bf1713fa017c7b6141a) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[golutra/golutra](https://github.com/golutra/golutra/commit/52dbff2b7546e099fcb60a4af2b49994fa6d3dc1) | last commit: 2026-11-19 | alpha | NOASSERTION | Independent local prototype
[gossipcat-ai/gossipcat-ai](https://github.com/gossipcat-ai/gossipcat-ai/commit/c1f2ff659614ceee88a2767b0d3e625bcfc120eb) | last commit: 2026-10-13 | alpha | MIT | Independent local prototype
[greenfield-inc/Pane](https://github.com/greenfield-inc/Pane/commit/62718c4889db38f1d58302b0c98e3cd638201d77) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[gsalucci/boxd](https://github.com/gsalucci/boxd/commit/afadb4d960fe3d6f820a3247d4a63f39a8ccf8ec) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[heyuehuan/dashboard-for-claude-code](https://github.com/heyuehuan/dashboard-for-claude-code/commit/9c53ed8f011ae71b2e6b842db2b3b35c885cf84d) | last commit: 2026-11-07 | alpha | MIT | Independent local prototype
[huanchong-99/SoloDawn](https://github.com/huanchong-99/SoloDawn/commit/11eb54609ae7c80ca160adf4c53b141df305425d) | last commit: 2026-12-14 | stable | Apache-2.0 | Independent local prototype
[IvoryCanvas/QAMap](https://github.com/IvoryCanvas/QAMap/commit/fd44eb1a103f34e0504d6a21c0ff33d9b76e90f3) | last commit: 2026-11-24 | alpha | MIT | Independent local prototype
[jfrog/agent-belt](https://github.com/jfrog/agent-belt/commit/c5acdaf06a0e86dc67c1bb39734a1af9b61df0c0) | last commit: 2026-11-16 | alpha | Apache-2.0 | Independent local prototype
[kai-linux/agent-os](https://github.com/kai-linux/agent-os/commit/9ad005b2fbad427d459c1ee4dd042aefb66221d8) | last commit: 2026-12-01 | alpha | MIT | Independent local prototype
[katanemo/plano](https://github.com/katanemo/plano/commit/b865d61fe742966a37d4000e09bb37521b327277) | last commit: 2026-12-13 | stable | Apache-2.0 | Independent local prototype
[Kernel-Hunter/mudroom](https://github.com/Kernel-Hunter/mudroom/commit/1ab9b11a5e34c4ea95e6ce8dcef6cb64510f64ef) | last commit: 2026-12-13 | alpha | MIT | Independent local prototype
[krishagarwal314/CodeJury](https://github.com/krishagarwal314/CodeJury/commit/4062ea3747e400289d7cc9dfcdf787765551ac7d) | last commit: 2026-08-06 | alpha | MIT | Independent local prototype
[lasso-security/claude-hooks](https://github.com/lasso-security/claude-hooks/commit/8fbfd14c2a2271fe58a95c416b3b31880458c7bc) | last commit: 2026-01-08 | alpha | MIT | Independent local prototype
[maneeshchaturvedi/resillm](https://github.com/maneeshchaturvedi/resillm/commit/d36ae3ad98c6d444bc05327e974f07f605a4eb56) | last commit: 2026-12-02 | alpha | MIT | Independent local prototype
[mcpHQ/ai-gateway](https://github.com/mcpHQ/ai-gateway/commit/271e58a8567e51f63d52539f3c35c1d4d9f6173b) | last commit: 2026-11-03 | alpha | Apache-2.0 | Independent local prototype
[miiidev/freemaxxing](https://github.com/miiidev/freemaxxing/commit/a0f019a10af816583a16a1e939983f008c38f40b) | last commit: 2026-09-05 | alpha | none located | Independent local prototype
[mindsers/ohmyharness](https://github.com/mindsers/ohmyharness/commit/ab7928478700a7382606aaab99343c15899e0d89) | last commit: 2026-11-11 | alpha | MIT | Independent local prototype
[nphardorworse/claude-dashboard](https://github.com/nphardorworse/claude-dashboard/commit/591d8149143246aa2cecee749349a35d6b8dcf3b) | last commit: 2026-11-17 | alpha | MIT | Independent local prototype
[NVIDIA-NeMo/Switchyard](https://github.com/NVIDIA-NeMo/Switchyard/commit/d8e4f54385c205a47426a0a40e72fd3c7f30007f) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[OthmanAdi/planning-with-files](https://github.com/OthmanAdi/planning-with-files/commit/15109ceb006076635ef57e136848e822b07661b7) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[peter-evans/enable-pull-request-automerge](https://github.com/peter-evans/enable-pull-request-automerge/commit/dc1e82b3aec8baef67bbcaee0ede17f4009a8185) | last commit: 2026-11-24 | stable | MIT | Independent local prototype
[PicadoLabs/ai-model-router](https://github.com/PicadoLabs/ai-model-router/commit/3c83be3b7f58dab2659af53c8c15925df8cabc6e) | last commit: 2026-12-14 | stable | NOASSERTION | Independent local prototype
[Portkey-AI/gateway](https://github.com/Portkey-AI/gateway/commit/669825cbe89ee51569918b8f78a9db486fd69dd4) | last commit: 2026-05-25 | stable | MIT | Independent local prototype
[PR3MM/Self-Healing-Agentic-CICD](https://github.com/PR3MM/Self-Healing-Agentic-CICD/commit/0cb6c88e243bc6f932ee76572dbb378be023295d) | last commit: 2026-06-25 | alpha | MIT | Independent local prototype
[QuantumNous/new-api](https://github.com/QuantumNous/new-api/commit/65e80c796ab47c42e0e37a27fddf6bf21c6f6b11) | last commit: 2026-12-14 | stable | AGPL-3.0 | Independent local prototype
[s0lda/hadron](https://github.com/s0lda/hadron/commit/001f106a1f8aac2043109eab356f98d5758a2505) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[sakthiharisht/mcp-policy-gateway](https://github.com/sakthiharisht/mcp-policy-gateway/commit/a546bcc3ec105627a9eec78bada6edf1a94941ac) | last commit: 2026-12-09 | alpha | MIT | Independent local prototype
[Selen-W/Agent-Permission-Gateway-Agent-IAM](https://github.com/Selen-W/Agent-Permission-Gateway-Agent-IAM/commit/5f68f9d470b6deb6d2d1868125a45bab85cd96ac) | last commit: 2026-08-14 | alpha | MIT | Independent local prototype
[seojoonkim/prompt-guard](https://github.com/seojoonkim/prompt-guard/commit/595a68449414131e97031ff35739cabeb69a4b53) | last commit: 2026-12-12 | stable | MIT | Independent local prototype
[Seth-Peters/treebox](https://github.com/Seth-Peters/treebox/commit/b3a91afd2102e5be8c94f848ce92ed0b438e49ea) | last commit: 2026-11-22 | stable | Apache-2.0 | Independent local prototype
[Sheernox/cedr](https://github.com/Sheernox/cedr/commit/f1b7e3addc4deaf38f68b0aa67e097a6d1fcf949) | last commit: 2026-12-12 | alpha | Apache-2.0 | Independent local prototype
[SleuthCo/clawshield-public](https://github.com/SleuthCo/clawshield-public/commit/ead4c8c3708edf913b87e692e73b22b0eb42bf0d) | last commit: 2026-03-16 | stable | Apache-2.0 | Independent local prototype
[Sompote/tiger_cowork](https://github.com/Sompote/tiger_cowork/commit/8fbae77d0d44dbca81eba9e3134ef711b3eb6b30) | last commit: 2026-07-06 | alpha | MIT | Independent local prototype
[sshnaidm/spenda](https://github.com/sshnaidm/spenda/commit/2643df4ab940eef2a1a3d48dc6504b6e6e63d098) | last commit: 2026-10-20 | alpha | Apache-2.0 | Independent local prototype
[tanmaytoraskar258-code/Ai-Agent-Permission-Firewall](https://github.com/tanmaytoraskar258-code/Ai-Agent-Permission-Firewall/commit/41599becc307991980d29421dd234740aa138a5d) | last commit: 2026-08-18 | alpha | MIT | Independent local prototype
[tashfeenahmed/freellmapi](https://github.com/tashfeenahmed/freellmapi/commit/dc8228cd45f498ffe37f20920af480207cc3745e) | last commit: 2026-12-11 | alpha | MIT | Independent local prototype
[ThreeMoonsLab/agents-shipgate](https://github.com/ThreeMoonsLab/agents-shipgate/commit/f588282c31faf33a463b5e5a5b2160659377f702) | last commit: 2026-12-12 | stable | Apache-2.0 | Independent local prototype
[tokensafe-dev/tokensafe](https://github.com/tokensafe-dev/tokensafe/commit/8d7121d19693bb53529bb0d5d3cf74b4fe0888af) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[volekerb/hivemill](https://github.com/volekerb/hivemill/commit/c10b1b865d382db205806e0aa41706b386e5a949) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[vrajpal-jhala/langgraph-harness](https://github.com/vrajpal-jhala/langgraph-harness/commit/1df58b71155aca7fbddd5142a3cb5f5b33a17e4d) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[YigitEfe-DEV/TokenMaxxing](https://github.com/YigitEfe-DEV/TokenMaxxing/commit/17f636b785439a893fe196ff3f608e26300362ea) | last commit: 2026-10-28 | alpha | MIT | Independent local prototype
[yohey-w/multi-agent-shogun](https://github.com/yohey-w/multi-agent-shogun/commit/aff8dc8495da26a2aad582257457655fa953b57e) | last commit: 2026-08-06 | stable | MIT | Independent local prototype

## What we would do first (build order)

1. **Route ladder + quota guard** — OmniRoute as base, `prompt-budget-router` in front, per-agent caps from `OrcaRouter-Lite`. *(P7, D4, D14, F1)*
2. **Check gate** — `code-guard` → `skylos` → `agents-shipgate` → tests → independent judge. *(P10, F4)*
3. **Session guard and resume** — `planning-with-files` three-file plan + job checkpoint. *(N12, F1)*
4. **Worktree per job** — `treebox`/`groundcrew`; skill packs hash-pinned. *(F2)*
5. **Fix-it loop** — Helix classification (fixable/flaky/human) + sandbox re-run + failure ledger. *(N1)*
6. **Review without timeouts** — `QAMap` brief + deterministic checks before any free model. *(N3, P9)*
7. **Multi-vendor throughput** — shogun-style dispatch; other CLIs/accounts. *(N7)*
8. **Safe auto-merge with undo** — native auto-merge + required checks + second bot + revert job. *(N9)*
9. **Token and isolation extras** — ContextIQ, `tokensafe`, `spenda`, `mudroom` for untrusted research. *(F8)*

---

*Every repo above came from a real GitHub API response on 2026-12-11. Repo, licence, `pushed_at` and stars are in `REPO_LEDGER_2026-12.csv` with the API URL used. No secret, key, token, IP address or private case file appears in this file.*


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Stop at the requested milestone

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
cheaper-inference/OmniRoute | N12,F1,D12 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
decolua/9router | N12,F1 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
maneeshchaturvedi/resillm | N12,D4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Swap providers without changing the task

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
Portkey-AI/gateway | D12,D4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
QuantumNous/new-api | D12 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Choose the lowest cost eligible tier

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
NVIDIA-NeMo/Switchyard | D14,D4,F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Route a capped job to an eligible worker

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
katanemo/plano | F1 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Continuum-AI-Corp/OrcaRouter-Lite | P7,D14,F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
tashfeenahmed/freellmapi | P7,D12 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
boolybmc/prompt-budget-router | P7,D14,F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Compresr-ai/Context-Gateway | F1,P9 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
tokensafe-dev/tokensafe | F8,P9 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sshnaidm/spenda | F8,D14 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
heyuehuan/dashboard-for-claude-code | F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
nphardorworse/claude-dashboard | F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ThreeMoonsLab/agents-shipgate | F4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Sheernox/cedr | P7,N7 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ClipboardHealth/groundcrew | F2 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
aliengiraffe/vigilante | F4,F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Seth-Peters/treebox | F2,F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mindsers/ohmyharness | F2,F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Kernel-Hunter/mudroom | F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
gsalucci/boxd | F2 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
SleuthCo/clawshield-public | F4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
clawnify/agent-permissions | F1 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sakthiharisht/mcp-policy-gateway | F1,F4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Selen-W/Agent-Permission-Gateway-Agent-IAM | F1 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
tanmaytoraskar258-code/Ai-Agent-Permission-Firewall | F1 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
OthmanAdi/planning-with-files | F1,N12 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
chipfighter/context-attachment-manager | F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
miiidev/freemaxxing | P7 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recover from a simulated rate limit

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
AndrewTtofi/llm-gateway | D4,D12 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mcpHQ/ai-gateway | D4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
PicadoLabs/ai-model-router | D4,D14 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Preserve a required fact under a short input budget

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
YigitEfe-DEV/TokenMaxxing | P9 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ancyonio/ContextIQ | P9,F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
arun-mi/cheapskate | P9 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
AryanGonsalves/trl-token-reduction | P9,F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
IvoryCanvas/QAMap | P9,N3,F8 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Resume only the failed step of a build

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
kai-linux/agent-os | N1 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
dakshjain-1616/Helix-Self-Healing-CI-CD-Agent | N1 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
PR3MM/Self-Healing-Agentic-CICD | N1 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Catch a missing requirement before delivery

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
bobliang1979/code-guard | P10,N1,F4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
gossipcat-ai/gossipcat-ai | P10,N3 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jfrog/agent-belt | P10,N3,F4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
krishagarwal314/CodeJury | P10 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
seojoonkim/prompt-guard | P10 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
bridge-mind/BridgeWard | P10 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lasso-security/claude-hooks | P10 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
DaoyuanLi2816/RepoGuardBench | P10,F4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recover a review after timeout

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
duriantaco/skylos | N3,F4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
bluebear-io/baloo-bear | N3 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
vrajpal-jhala/langgraph-harness | N3 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Hold an unapproved change

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
volekerb/hivemill | N9 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
s0lda/hadron | N9,F4 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
peter-evans/enable-pull-request-automerge | N9 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
huanchong-99/SoloDawn | N9 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Hand off one task without double dispatch

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
yohey-w/multi-agent-shogun | N7 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
AIDotNet/Octopus | N7,F2 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
greenfield-inc/Pane | N7,F2 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Sompote/tiger_cowork | N7 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
golutra/golutra | N7 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
