# SOLUTIONS R11 — context engineering and multi-agent orchestration

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: how much context a project really needs, when to hold a conversation versus run batch work from files, one coordinator with worker swarms, a context budget versus auto-compaction, and what GitHub Copilot coding agents and Agent HQ actually cost.

This is **research batch R11** (issue #342, requirement **N14**). Inputs are `gh issue view 327` (repos pushed on or after 2026-01-01, the licence gate, no paid picks, never invent a repo) and the Owner's 10 Dec note: *"At what point do you need a conversation … A control panel … swarms or multi-agents taking on the task … coordinating cursory checking that it's all going according to plan … my kid doing a Roblox project … The main contenders are GitHub Copilot agents at different cost … saving 20 to 40% tokens and also getting a better result."* It builds on two in-repo design notes: `research/architecture/ROUTER_SWARM_2026-12.md` (which listed compaction as **NOT PUBLISHED**) and `research/architecture/COPILOT_BACKEND_2026-12.md`.

**How this was checked.** Every repository below was opened through the GitHub REST API on **2026-12-11** (`https://api.github.com/repos/<owner>/<repo>`). `pushed_at`, stars and licence are that day's values from the API. Every paper below came from the arXiv API on 2026-12-11 and is quoted only from its abstract. Copilot prices come from GitHub Docs (`docs.github.com`, fetched 2026-12-11) and the Agent HQ blog. **Nothing was installed, run, or paid for.** Every repo's API URL is in `REPO_LEDGER_2026-12.csv`.

**Licence gate (issue #327 rule 2).** MIT, Apache-2.0, BSD, MPL and ISC = `reuse code` allowed. GPL/AGPL = flag, **idea only**. No licence / `NOASSERTION` = **idea only**. CC lists = reference only.

**One-line answer.** Run **one task per fresh context**, carry the plan in **plain files** (`spec.md`/`plan.md`/`tasks.md` + a `handoff.md`), give each task a **small working budget (~16–32K tokens, not the model's whole window)**, and use **compaction only as a safety net** because it is lossy and can *raise* cost under prefix caching. Keep **one coordinator** that only it writes canonical state; workers get **context packs** and return **artifact + summary**. Use **repo-map/grep retrieval**, not whole-repo stuffing. **No new paid plan is needed**: the only paid gate is third-party agents (Claude/Codex on Agent HQ) at **Pro+ $39/mo** or higher, and we already have Codex through Micah's ChatGPT plan plus free OpenCode/NVIDIA/Groq lanes.

---

## Summary table

| # | Requirement | Best pick | Honest decision |
|---|---|---|---|
| R11-1 | Context budget per task; fresh session + handoff vs auto-compaction | Papers 2611.02017, 2611.34147, 2612.02484 + `big0lives/codex-task-pointer`, `Adamchanadam/agent-handoff-kit` | **reuse/copy** the handoff pattern; compaction is a fallback only |
| R11-2 | Coordinator + workers, one plan in files, cheap progress checks | `jallum/beadwork` + `sfc-gh-dkahn/multi-step-plan-runner` + `Kainotomic/agent-chief-of-staff` | **copy idea**; `ZaxbyHub/opencode-swarm` and `ParadevAI/Paradev` as toolbox |
| R11-3 | Retrieve only the relevant files (repo maps, code graphs) | `redhat-et/ripwire` + `tirth8205/code-review-graph` + paper 2612.13150 | **reuse code** (Apache/MIT) |
| R11-4 | Measured savings from compaction, GC, pruning, tool batching | Papers 2612.02484, 2611.34147, 2612.14381, 2611.22238, 2610.15093; `fkiene/llmtrim-herdr` | **reuse code**; savings are real but cache-dependent |
| R11-5 | Copilot coding agent / Agent HQ cost and limits | GitHub Docs + Agent HQ blog | **no paid plan needed**; Agent HQ third-party agents need Pro+ |
| R11-6 | How small a context a Roblox/Luau task needs | `EL4CTEO/roblox-skills` + `MSayib/roblox-dev-skill` + paper 2610.33958 | **reuse code** for skills; budget is an **estimate to measure** |

---

## The recommended policy (the numbers)

| Rule | Number | Why / source |
|---|---|---|
| **One task = one fresh context** | Never interleave two unfinished tasks in one session | Interleaving unfinished tasks costs **11.5 percentage points** of resolution (range **6.0–15.0**) across 7 agents (arXiv 2611.02017) |
| **Working context per task** | Target **≤ 32K tokens** of *working* context; **16K** for small tasks | Models at a 32K budget can nearly **triple** with model-managed context (21%→56%); tight budgets reward good management (2611.34147) |
| **Compaction trigger** | At **~70–80%** of the working budget, never at the model's advertised window | Copilot compacts at **~80%**; "some detail is inevitably lost" and "you can't reverse a completed compaction" (`COPILOT_BACKEND_2026-12.md`, GitHub Docs) |
| **Handoff before compaction / sleep** | Write `handoff.md`: done, decided, open, next, pinned tests, artifact refs | Intent must be a **versioned artifact**, not a prompt lost when the session ends (2612.14807) |
| **Retrieval budget** | Repo outline **1–2K**, retrieved code **4–8K**, plan/tests **1–2K**, tool results **last few only** | Median observations are only **118–286 tokens**; huge logs are p99 (2610.15093) |
| **Prefix discipline** | Keep early blocks stable; batch reads into one turn | **98.6%** of input tokens are prefix-cached; flat pricing overestimates loop cost ~**7×** (2610.15093) |
| **Swarm spawn cap** | **2–4 workers** with a verifier; **>10** only for high-value breadth | Multi-agent ≈ **15×** chat tokens (Anthropic, in `ROUTER_SWARM`); delegation cut cost **13.0–13.6%** (issues) and **44.8–82.6%** (review) with no significant quality change (2612.02273) |
| **Cheap progress check** | Deterministic only: test exit code, task-file `DONE` lines, `git diff` size, lease/hash | No LLM call to ask "is it going to plan"; escalate to a verifier only on a failed check |
| **Roblox/Luau task budget** | **~8–16K** working context per small feature | **Estimate, not measured**; closest evidence is 2610.33958 + 2611.07286 (see R11-6) |
| **Copilot** | **No new plan**; optional Copilot Free lane only | Third-party agents on Agent HQ need **Pro+ $39/mo** or Enterprise; we already have Codex on the ChatGPT plan and free lanes |

**The 20–40% claim is plausible but conditional.** Published measured savings: retrieval/search **8–27%** tokens with no accuracy loss (2612.02484); model-managed context **up to 41%** fewer input tokens (2611.34147); grep-ranking **10%** fewer tokens / **59.7%** cheaper than plain grep (2612.13150); pruning old observations **19–36%** *without* a cache discount (2611.22238); a measured trimmer at **-31% input / -74% output** (`llmtrim-herdr`). But pruning **raises cost 38–116%** when it breaks a 10×-price prefix cache (2611.22238), so gate every saving behind a real cache-aware measurement.

---

## R11-1 — Context budget per task; fresh session + handoff notes vs auto-compaction

The Owner's question is "at what point do you need a conversation". The evidence says: a conversation is needed while a task is **open and coupled**; the moment you switch to a second unfinished task, start a new session and hand off through files. Auto-compaction is a seatbelt for staying inside one task, not a way to work on two.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [big0lives/codex-task-pointer](https://github.com/big0lives/codex-task-pointer) | MIT | 2026-10-16 | 213 | Pre-compaction hooks plus a CAS-guarded task pointer that keeps an agent on-goal across auto-compaction. | **meets** — pins the task outside the summarised context, exactly the "pinned plan" rule. | Codex/agent host | Free | Codex-specific | **reuse code** |
| [Adamchanadam/agent-handoff-kit](https://github.com/Adamchanadam/agent-handoff-kit) | MIT | 2026-11-21 | 16 | Session relay: leaves progress, decisions and next step **in the project folder** so a different AI can continue. | **meets** — the exact fresh-session handoff we want, agent-agnostic. | Any agent; plain files | Free | Small project | **copy idea** |
| [salmanzafar949/claude-code-handoff](https://github.com/salmanzafar949/claude-code-handoff) | MIT | 2026-12-01 | 4 | Before auto-compaction the agent writes its own handoff file, then "takes off" in a clean session. | **meets** — handoff-before-compaction. | Claude Code | Free | 4★, tiny | **toolbox** |
| [TobiasLogic/stratavell](https://github.com/TobiasLogic/stratavell) | Apache-2.0 | 2026-11-30 | 87 | Provider-agnostic context engine: asynchronous compaction, lossless recall. | **partial** — good compaction engine, not a handoff policy. | Python | Free | Young | **toolbox** |
| [0xhimanshu/governor](https://github.com/0xhimanshu/governor) | MIT | 2026-12-10 | 133 | Context slimming, tool-output filtering, telemetry, compact output. | **partial** — the slimming/telemetry half. | Claude Code | Free | Host-specific | **toolbox** |
| [NightFrost42/dsh-compaction-weave](https://github.com/NightFrost42/dsh-compaction-weave) | MIT | 2026-12-11 | 121 | Cache-friendly compaction with requirement/task retention for DeepSeek Harness. | **partial** — keeps requirements, but DeepSeek lane only. | DeepSeek Harness | Free | Host-specific | **toolbox** |
| [mengwEX/dsh-block-ptc](https://github.com/mengwEX/dsh-block-ptc) | MIT | 2026-11-09 | 104 | The agent decides when to compact and what to retain. | **partial** — model-driven, matches 2611.34147 but unproven. | DeepSeek Harness | Free | Host-specific | **toolbox** |
| [Wanqiu12345/dsh-session-matrix](https://github.com/Wanqiu12345/dsh-session-matrix) | MIT | 2026-12-04 | 17 | Multi-session console with a parent-session graph and peak/overhead view. | **partial** — useful to *see* parallel sessions, not to share one plan. | DeepSeek Harness | Free | Young | **toolbox** |
| [handyutils/sctxx](https://github.com/handyutils/sctxx) | Apache-2.0 | 2026-09-11 | 20 | Standalone, agent-agnostic **Session Context Extractor**. | **partial** — helps build handoffs from a session. | CLI | Free | Young | **toolbox** |

**Recommendation.** Adopt **fresh-session-per-task** with a written handoff, and keep compaction as a safety net:

1. **One open task per context.** If a second task must start, open a new session (paper 2611.02017: interleaving costs 11.5 pp).
2. **Budget the task, not the window:** start with a **16K** working budget for a small task and **32K** for a normal one; treat the model's 200K/1M window as capacity, not a target.
3. **Write `handoff.md` before you compact or stop** — done, decided, open questions, next action, pinned tests, artifact refs. Copy the `agent-handoff-kit` shape and `codex-task-pointer`'s rule that the task pointer lives *outside* the compacted region.
4. **Compaction only when you stay in the same task:** summarise, keep decisions/open bugs/last files, clear old tool results, and re-pin the plan and tests. Never rely on the summary to keep a quote or an exact value (docs: irreversible, detail lost).
5. **Re-anchor after every compaction** with the pinned plan before the next tool call.

---

## R11-2 — Coordinator + workers, one plan in files, cheap plain-code progress checks

The Owner wants "something coordinating cursory checking that it's all going according to plan" and "swarms or multi-agents taking on the task at a batch level". The pattern that survives is **one coordinator, many workers, one plan in files**: the coordinator is the only writer of canonical state; workers get a **context pack** and return **artifact + summary + references**; progress is checked by **plain code** (tests, task-file state, diff size, leases), not by asking another model.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [jallum/beadwork](https://github.com/jallum/beadwork) | MIT | 2026-11-27 | 88 | Git-native work management for humans **and** agents: plans, progress and decisions live in the repo. | **meets** — one plan in plain files with git as the progress log. | Git + CLI | Free | Young | **copy idea** |
| [sfc-gh-dkahn/multi-step-plan-runner](https://github.com/sfc-gh-dkahn/multi-step-plan-runner) | MIT | 2026-07-28 | 0 | Orchestrates a plan to completion using **one fresh sub-agent per step**, coordinating through the plan. | **meets** — exactly "fresh session per task" + coordinator. | Cortex Code | Free | 0★, reference only | **copy idea** |
| [Kainotomic/agent-chief-of-staff](https://github.com/Kainotomic/agent-chief-of-staff) | MIT | 2026-11-25 | 9 | Vendor-neutral design: one coordinator, a durable ledger, guarded dispatch. | **meets** — the coordinator/ledger design in words. | Design | Free | 9★, design only | **copy idea** |
| [ZaxbyHub/opencode-swarm](https://github.com/ZaxbyHub/opencode-swarm) | MIT | 2026-12-11 | 557 | Architect-centric **hub-and-spoke** swarm plugin for OpenCode with SME consultation. | **meets our lane** — works inside OpenCode; young. | OpenCode plugin | Free | Fast-moving | **toolbox** |
| [ParadevAI/Paradev](https://github.com/ParadevAI/Paradev) | MIT | 2026-12-11 | 17,352 | Open-source Codex App/Conductor alternative; orchestrates many coding agents in parallel. | **partial** — strong UI/queue, heavier than a kid panel needs. | Desktop/server | Free | Large surface | **toolbox** |
| [open-mercato/cezar](https://github.com/open-mercato/cezar) | MIT | 2026-12-11 | 1,241 | Orchestrator/ADE for Claude Code, Codex, **OpenCode**, Pi in parallel. | **partial** — good runner, not a file-plan policy. | Node | Free | Young | **toolbox** |
| [seropaski/lets-build](https://github.com/seropaski/lets-build) | MIT | 2026-10-19 | 383 | Spec-driven skills; **task state lives in the repo**. | **meets** the plan-in-files half. | Agent skills | Free | Process-heavy | **toolbox** |
| [zhu1090093659/spec_driven_develop](https://github.com/zhu1090093659/spec_driven_develop) | MIT | 2026-07-26 | 990 | Architecture-first planning, task decomposition, GitHub integration. | **partial** — planning, less progress checking. | Agent workflow | Free | Template-heavy | **toolbox** |
| [skyf0xx/hedgehog](https://github.com/skyf0xx/hedgehog) | MIT | 2026-12-10 | 51 | Builds a task dependency graph to code cleaner and with fewer tokens. | **partial** — dependency planning for token savings. | Agent skill | Free | Young | **toolbox** |
| [avksp/agent-lifecycle-kit](https://github.com/avksp/agent-lifecycle-kit) | Apache-2.0 | 2026-12-08 | 19 | Reviewed specs, **frozen plans**, bounded execution, adapter checks, final proof. | **meets** the "frozen plan" idea. | CLI/agent | Free | Young | **toolbox** |
| [hnaymyh123-henry/claude-dev-skill](https://github.com/hnaymyh123-henry/claude-dev-skill) | MIT | 2026-05-27 | 105 | A skill that turns the model into a Tech Lead coordinating parallel **Worker Agents**. | **meets** coordinator/worker wording. | Claude Code | Free | Host-specific | **copy idea** |

**Recommendation.** Build the coordinator from **files + deterministic checks**, and borrow the coordinator/worker shape:

1. **The plan is three files:** `spec.md` (what and why), `plan.md` (ordered steps and boundaries), `tasks.md` (one row per task with `TODO / DOING / DONE / BLOCKED`, owner, lease, artifact link). Copy `beadwork`'s git-native model.
2. **One writer:** only the coordinator writes `tasks.md` and merges. Workers may write only their own artifact branch.
3. **Context pack per worker:** objective, constraints, the slice of inputs, allowed tools, output schema, token budget, deadline, and the ledger task ID. Workers return **artifact + short summary + references**, never their full trace.
4. **Cheap cursory check (no LLM):** after each worker returns, run the tests, check the artifact exists, check the diff size is sane, confirm the `tasks.md` row moved to `DONE`, and release the lease. A model verifier is called **only if** a deterministic check fails. This is the "coordinating cursory checking" the Owner asked for.
5. **Fresh sub-agent per step** (copy `multi-step-plan-runner`): each worker starts clean from the context pack, so one worker's mess never becomes the next worker's context.
6. **Spawn cap 2–4** with a verifier; only go to 10+ for independent breadth with a measured coordination cost. Prefer **cheap read-only delegates** for search/review (paper 2612.02273: 13.0–13.6% and 44.8–82.6% cheaper with no significant quality change), and keep the frontier model as coordinator. **Caveat:** TurnCost (2610.15093) found delegation *increased* cost in half of the settings it measured, so delegate only well-bounded, read-only subtasks and measure the overhead.

---

## R11-3 — Retrieve only the relevant files (repo maps, code graphs)

Whole-repo stuffing is the expensive default. The winning 2026 pattern is a **small persistent repo outline plus grep/embedding ranking that retires candidates after they are read**. Google's paper is blunt: *"context pays most when it is taken back."*

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [redhat-et/ripwire](https://github.com/redhat-et/ripwire) | Apache-2.0 | 2026-12-11 | 2,604 | "The ripgrep of AI context": zero-dependency C++23 CLI + MCP server that cuts agent token costs. | **meets** — tiny retrieval tool, no service to run. | CLI/MCP; laptop/server | Free | C++ binary | **reuse code** |
| [tirth8205/code-review-graph](https://github.com/tirth8205/code-review-graph) | MIT | 2026-11-16 | 33,125 | Local-first persistent code-intelligence graph for MCP/CLI so agents stop re-reading the repo. | **meets** — the repo map that survives sessions. | MCP/CLI; laptop/phone | Free | Large but local | **reuse code** |
| [aeroxy/ast-bro](https://github.com/aeroxy/ast-bro) | MIT | 2026-12-04 | 249 | Fast AST navigation: file shapes, public APIs, call graphs. | **meets** — the "shape" view that keeps context small. | CLI | Free | Young | **toolbox** |
| [zilliztech/claude-context](https://github.com/zilliztech/claude-context) | MIT | 2026-11-24 | 12,770 | Semantic code-search MCP over the whole codebase. | **partial** — strong recall, needs an embedding index/vector store. | MCP + vector DB | Free self-host | Index cost/setup | **toolbox** |
| [elara-labs/code-context-engine](https://github.com/elara-labs/code-context-engine) | MIT | 2026-08-23 | 474 | Index the codebase; agents **search instead of reading** files. Claims 94% token savings. | **partial** — claim is a vendor claim, not measured here. | MCP | Free | 94% unverified | **toolbox** |
| [glincker/stacklit](https://github.com/glincker/stacklit) | MIT | 2026-11-19 | 137 | Maps the repo once and keeps the map fresh; reports a 450-session study. | **partial** — map freshness is the right idea. | CLI | Free | Vendor study | **toolbox** |
| [cyanheads/repo-map](https://github.com/cyanheads/repo-map) | Apache-2.0 | 2026-11-13 | 66 | Repository as a Markdown tree with LLM-written notes per file. | **meets** the 1–2K outline. | MCP | Free | Needs refresh | **copy idea** |
| [JaredStewart/coderlm](https://github.com/JaredStewart/coderlm) | MIT | 2026-10-04 | 310 | Tree-sitter indexing with precise on-demand symbol access. | **partial** — good symbol index. | MCP/server | Free | Extra service | **toolbox** |
| [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify) | Apache-2.0 | 2026-12-09 | 159,625 | Code + docs + SQL + PDFs into a queryable knowledge graph. | **partial** — powerful, heavy for a phone-first job. | Server | Free | Very large | **toolbox** |
| [aoci-spec/aoci-code](https://github.com/aoci-spec/aoci-code) | **NOASSERTION** | 2026-12-11 | 3,302 | Git-versioned map of code + DB schema that agents read first. | **partial** | Agent | Free | Licence unclear → idea only | **idea only** |
| [gsd-build/gsd-2](https://github.com/gsd-build/gsd-2) | MIT | 2026-05-22 | 7,716 | Meta-prompting/context-engineering/spec-driven system. | **partial** | Agent | Free | **Archived** | **reject** |

**Recommendation.** Use a **two-level map + ranked retrieval**:

1. **Level 1 — outline (1–2K):** top-level dirs, key files, entry points, and the task's likely files, generated once and refreshed on change (copy `repo-map`/`stacklit`).
2. **Level 2 — ranked code:** grep/embedding candidates, ranked by the **current trajectory** (which files this task already touched). Reuse **ripwire** as the cheap retrieval primitive and **code-review-graph** as the persistent map.
3. **Retire after read:** once the agent opens a file, drop it from the candidate list so it is not re-sent (paper 2607.25431: this policy resolved the most issues, beating on-demand exploration and a classic repo map).
4. **Prefer an embedding index over a fancy code graph for small models:** the gain came from the embedding index, not the graph, for 0.6B–14B models (2610.33958). Code maps are most useful when **localization** is the bottleneck (2611.07286), not when the hard step is writing the patch.
5. Do not depend on `aoci-code` code (no clear licence) or `gsd-2` (archived).

---

## R11-4 — Measured savings from compaction, context GC, pruning and tool batching

This section **fills the "NOT PUBLISHED" gap** left by `ROUTER_SWARM_2026-12.md`. The short version: savings are real, but they depend on **cache state** and on **what** you remove. Removing old tool output can save 19–36% *without* caching and **increase cost 38–116%** when it invalidates a 10×-price prefix cache (2611.22238). So measure in the cache-aware regime we actually run.

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [fkiene/llmtrim-herdr](https://github.com/fkiene/llmtrim-herdr) | MPL-2.0 | 2026-07-02 | 62 | Compresses every agent pane's requests; measured **-31% input / -74% output**. | **meets** — a concrete measured trimmer. | Herdr host | Free | Host-specific | **reuse code** |
| [Ruya-AI/cozempic](https://github.com/Ruya-AI/cozempic) | MIT | 2026-07-03 | 430 | Prunes bloated sessions and protects Agent Teams from context loss. | **meets** the prune-without-losing-team-state goal. | Claude Code | Free | Older (Jul) | **toolbox** |
| [championswimmer/pi-context-prune](https://github.com/championswimmer/pi-context-prune) | MIT | 2026-12-06 | 258 | Prunes tool-call **trees** rather than individual messages. | **meets** the "drop dead branches" rule. | Pi agent | Free | Host-specific | **toolbox** |
| [jjuraszek/pi-condense](https://github.com/jjuraszek/pi-condense) | MIT | 2026-12-08 | 26 | Context management plus tool-call pruning for Pi. | **partial** | Pi agent | Free | Young | **toolbox** |
| [adigulalkari/Jev_GC](https://github.com/adigulalkari/Jev_GC) | MIT | 2026-09-25 | 4 | Real-time **context garbage collection** from the OTel spans the agent already emits. | **meets** the "GC" idea and ties to our Jev-style model. | OTel + agent | Free | 4★ | **copy idea** |
| [Erlin0220/context-gc](https://github.com/Erlin0220/context-gc) | MIT | 2026-09-02 | 0 | Agent-agnostic GC with **reversible** tool-result eviction. | **meets** reversible pruning. | Any agent | Free | 0★ | **copy idea** |
| [Kalpitadhao77/contextlens](https://github.com/Kalpitadhao77/contextlens) | MIT | 2026-07-12 | 0 | Rule-based compaction + semantic GC: drop dead-ends, pin schemas. | **partial** | LLM app | Free | 0★ | **toolbox** |
| [juyterman1000/entroly](https://github.com/juyterman1000/entroly) | Apache-2.0 | 2026-12-06 | 495 | Local-first budget-and-recover context layer. | **partial** — budget/recover idea. | Coding agents | Free | Young | **toolbox** |
| [yaswanthme007/tokenscope](https://github.com/yaswanthme007/tokenscope) | MIT | 2026-07-15 | 9 | Token profiler: finds repeated content in session logs. | **meets** the measurement prerequisite. | CLI | Free | 9★ | **toolbox** |
| [GlitterKill/sdl-mcp](https://github.com/GlitterKill/sdl-mcp) | **NOASSERTION** | 2026-10-29 | 505 | Symbol-graph context budget with a delta ledger. | **partial** | MCP | Free | Licence unclear → idea only | **idea only** |

**Measured numbers to quote (all from abstracts):**

| Technique | Measured saving | Quality effect | Paper |
|---|---|---|---|
| Search-tuned context (prompt + tool budget + return size) | **8–27%** fewer tokens | no significant accuracy loss | 2612.02484 |
| Model-managed context at tight budgets | **up to 41%** fewer input tokens | accuracy up (GPT 6.1 21%→56% at 32K) | 2611.34147 |
| KV reuse after a context edit | **up to 15%** less prefill compute | no measurable accuracy change | 2611.34147 |
| Grep-centric ranked retrieval | **10%** fewer tokens; cost **40.3%** of plain grep; calls **-42.2%** | highest NDCG; most SWE-bench issues resolved | 2612.13150 |
| Retire code candidates after first read | **50–87%** fewer tokens than grep/read | 78/90 runs vs 65; 79 vs 66 vs 56 issues | 2607.25431 |
| Repo view (RepoAtlas) | **5.8%** fewer input tokens, **7.8%** fewer calls | **+2.4 pts** resolve rate | 2609.16936 |
| Remove old observations (no cache / 10× cache) | **19–36%** saved / **38–116%** *more* cost | no measured resolution gain | 2611.22238 |
| Add retrieved code under 10× cache | reads **-18–34%** but cost **+33–42%** | no measurable resolution gain | 2611.22238 |
| Compaction-aware admission (CARTA) | **14–32%** more throughput | serves more sessions | 2612.14381 |
| Git-native harness | **16%** lower mean API cost; **0.55%** git overhead | 79/89 vs 76/89 on Terminal-Bench | 2611.40368 |
| Trimmer | **-31% input / -74% output** | vendor-measured | `llmtrim-herdr` |

**Recommendation.** Do **not** sell a blanket "20–40%". Implement and measure in this order: (1) retrieval + retire-after-read; (2) stable prefix / batch reads; (3) prune dead tool branches only when it is large or you are already changing the prefix; (4) compaction last. Use `tokenscope`/`governor` telemetry to prove the saving on our own tasks. Gate quality with the acceptance tests from R8.

---

## R11-5 — GitHub Copilot coding agent and Agent HQ: costs and limits (paid or not)

**Clear answer: nothing in our plan needs a new paid subscription.** Copilot's own coding agent can be tried on **Copilot Free** (credit-limited, auto-model only). The **only hard paywall** is **third-party coding agents (Claude Code, OpenAI Codex) on Agent HQ**, which require **Copilot Pro+ ($39/mo)** or **Copilot Enterprise ($39/seat/mo)**. We already have Codex through Micah's ChatGPT plan and free OpenCode/NVIDIA/Groq lanes, so skip Agent HQ's paid gate.

**Current billing unit (GitHub Docs, 2026-12-11):** usage is measured in **GitHub AI Credits, 1 credit = $0.01 USD**, billed per input/output/cached token at the model's rate. The old flat **premium-request** unit (and its ~$0.04 overage) is the **legacy request-based model**; Agent HQ's Feb 2026 launch wording ("each coding agent session consumes one premium request") predates the credit meter, so treat "one session = one premium request" as historical.

| Plan | Price / mo | Total credits / mo | Dollar value | Third-party agents on Agent HQ? |
|---|---|---|---|---|
| Copilot Free | $0 | an allowance (number not published) | — | No; auto model only, 2,000 completions/mo |
| Copilot Pro | $10 | 1,500 (1,000 base + 500 flex) | $15 | **No** (comparison table) |
| **Copilot Pro+** | **$39** | **7,000** (3,900 + 3,100) | **$70** | **Yes** |
| Copilot Max | $100 | 20,000 (10,000 + 10,000) | $200 | Yes |
| Copilot Business | $19/seat | 1,900/seat | $19/seat | Per admin policy |
| Copilot Enterprise | $39/seat | 3,900/seat | $39/seat | **Yes** |

**Pricing-page caveat.** The plans marketing blurb lists "Access to 3rd party agents (Claude Code and Codex)" under **Pro**, but the feature-comparison table on the same page and the Agent HQ launch post require **Pro+ or Enterprise**. Plan for **Pro+** and verify at checkout; don't buy **Pro** expecting Agent HQ.

**Limits that matter for dispatch:**
- **Coding-agent session:** async in a sandbox or Actions, **max 59 minutes, one branch, one PR** (`COPILOT_BACKEND_2026-12.md` §1).
- **Compaction** starts at **~80%** of the window; it is **lossy and irreversible**.
- **Long-context tiers cost more:** a 216K-token question on Claude Haiku 5.5 prices at the **>100K** tier ($0.50/$2.50 per M) not the ≤100K tier ($0.10/$0.50) (`COPILOT_BACKEND` §3c). Our own `CASELAW_COST`-style 216K/17.5K question costs about **$0.03** on GPT-6 Luna and **$0.15–$0.61** on Claude tiers.
- **Free / existing lanes stay $0:** OpenCode Zen free model, NVIDIA, Groq, SambaNova, and Micah's existing ChatGPT/Codex plan. Route Copilot only if Micah already has a seat; never make it a dependency.

**Recommendation.** Keep **Copilot Free** as an optional second reviewer/PR lane on Micah's own repos, under the AUP (no resale). Do **not** buy Pro+ just for Agent HQ — we get the same "run Claude/Codex" effect from the ChatGPT plan and our free lanes. If a paid Copilot lane is ever wanted, **Pro+ $39** is the cheapest that unlocks third-party agents; treat it as optional, never silent.

---

## R11-6 — How small a context a Roblox/Luau task needs

**Be honest: no 2026 source measures Luau/Roblox context directly.** The arXiv searches for Roblox/Luau return game-generation, search and safety-moderation papers, not coding-context budgets. So the number below is a **policy estimate** built from the general evidence, and the build plan must measure it.

The closest evidence: **localization dominates** small game tasks (find the right script, RemoteEvent, DataStore call), and that is exactly where repo maps and tools help most (2611.07286). Small models gain from tools **+0.06 to +0.10 Acc@10**, but a **4B model with tools does not match a 32B without them** (2610.33958); the **embedding index**, not the code graph, carried the gain. CodeNib shows **50–87%** fewer tokens when the agent gets the right views and retires them (2607.25431).

| Candidate | Licence | pushed_at | ★ | What it solves | Fit | Runs on | Cost | Risk | Decision |
|---|---|---|---|---|---|---|---|---|---|
| [EL4CTEO/roblox-skills](https://github.com/EL4CTEO/roblox-skills) | MIT | 2026-12-01 | 222 | 23 agent skills that keep AI-written Roblox code current, secure and correct. | **meets** — a small Luau/API skill card. | Claude/Codex/Cursor/OpenCode | Free | Skill quality varies | **reuse code** |
| [MSayib/roblox-dev-skill](https://github.com/MSayib/roblox-dev-skill) | MIT | 2026-12-06 | 154 | Turns the assistant into a Roblox dev expert: Luau, engine APIs, architecture. | **meets** — the domain card for a small task. | Agent skill | Free | Single skill | **reuse code** |
| [frrazer/roblox-game-boilerplate](https://github.com/frrazer/roblox-game-boilerplate) | Unlicense | 2026-11-10 | 124 | Rojo/Wally boilerplate, typed Packet networking, ProfileStore, strict Luau. | **meets** — the file layout that keeps retrieval small. | Rojo | Free | Boilerplate only | **reuse code** |
| [Chrrxs/robloxstudio-mcp](https://github.com/Chrrxs/robloxstudio-mcp) | MIT | 2026-12-07 | 423 | Studio MCP for runtime debugging, playtest control, screenshots, multiplayer. | **partial** — verification/playtest tool. | MCP + Studio | Free | Studio needed | **toolbox** |
| [genex-games/genex-desktop](https://github.com/genex-games/genex-desktop) | MIT | 2026-12-11 | 942 | AI-native game-dev desktop for Unreal/Unity/Godot/**Roblox**/Three.js. | **partial** — heavy app, not a small-task budget. | Desktop | Free | Large | **toolbox** |
| [SyphoDev-yt/roblox-ai-skills](https://github.com/SyphoDev-yt/roblox-ai-skills) | **NOASSERTION** | 2026-12-10 | 316 | 18 Roblox agent skills. | **partial** | Agent skills | Free | Licence unclear → idea only | **idea only** |
| [S4US/Roqer](https://github.com/S4US/Roqer) | **AGPL-3.0** | 2026-11-29 | 229 | Roblox Studio agent that builds and playtests. | **partial** | Agent | Free | AGPL → idea only | **idea only** |
| [sebattfg/ZeroScript-Free](https://github.com/sebattfg/ZeroScript-Free) | **GPL-3.0** | 2026-11-25 | 480 | Turns web chats (ChatGPT/DeepSeek/Gemini…) into a Roblox Studio agent. | **no fit** — web-chat automation is a **tos: avoid** under rule 4. | Web chats | Free | TOS risk | **reject** |
| [Roblox/studio-rust-mcp-server](https://github.com/Roblox/studio-rust-mcp-server) | MIT | 2026-04-03 | 513 | Standalone Roblox Studio MCP server. | **partial** | MCP | Free | **Archived** | **reject** |
| [boshyxd/robloxstudio-mcp](https://github.com/boshyxd/robloxstudio-mcp) | MIT | 2026-06-06 | 506 | Agentic workflows in Studio. | **partial** | MCP | Free | **Archived** | **reject** |

**Recommended Roblox/Luau budget (estimate to verify):** a small feature (e.g. "coin pickup that saves to DataStore") gets **~8–16K tokens** of working context:

- **1–2K:** project outline + the 2–3 relevant scripts (`ServerScriptService`, `ReplicatedStorage`).
- **2–4K:** the **Luau/API skill card** from `roblox-dev-skill`/`roblox-skills` (engine invariants, security, current APIs).
- **1–2K:** the plan and the acceptance tests.
- **Remainder:** the last few tool results (Studio/output). Do **not** paste the whole place file or every script.

Then **split** anything that needs more than one system (e.g. combat + shop + saves) into separate fresh tasks with a handoff. Run a **10-task token sweep at 8K/16K/32K** on real small Luau tasks before fixing the number; the sweep is the measurement the issue asks for.

---

## Papers consulted (arXiv API, 2026-12-11)

These are the measured sources behind the policy numbers; each was quoted only from its abstract.

| arXiv | Date | Title | Key measured number used here |
|---|---|---|---|
| [2612.02484](https://arxiv.org/abs/2612.02484) | 2026-11-25 | Search-Based Context Engineering for AI Agents | **8–27%** fewer tokens, no significant accuracy loss |
| [2611.34147](https://arxiv.org/abs/2611.34147) | 2026-11-25 | Letting Models Manage Their Own Context | **41%** fewer input tokens; 21%→56% at 32K; **15%** less prefill |
| [2611.02017](https://arxiv.org/abs/2611.02017) | 2026-11-01 | Switch-SWE: Do Coding Agents Hold Focus… | **11.5 pp** resolution gap (6.0–15.0) when tasks interleave |
| [2611.22238](https://arxiv.org/abs/2611.22238) | 2026-11-17 | Context Has a Price (prefix caching) | pruning **19–36%** saved vs **38–116%** more cost with 10× cache |
| [2610.15093](https://arxiv.org/abs/2610.15093) | 2026-10-10 | TurnCost: Turns, Not Observations | median observation **118–286** tokens; **98.6%** cached; **~7×** overestimate |
| [2612.14381](https://arxiv.org/abs/2612.14381) | 2026-12-09 | CARTA: Session Admission + Compaction + Cache | **14–32%** more request throughput |
| [2611.40368](https://arxiv.org/abs/2611.40368) | 2026-11-30 | Everything Is a Commit: git-harness | **16%** lower mean API cost; **0.55%** git overhead |
| [2612.13150](https://arxiv.org/abs/2612.13150) | 2026-12-08 | Agentic-Grep | cost **40.3%** of grep; calls **-42.2%**; **10%** fewer tokens |
| [2607.25431](https://arxiv.org/abs/2607.25431) | 2026-07-28 | CodeNib: Serving Repository Context | **50–87%** fewer tokens; **79 vs 66 vs 56** issues |
| [2609.16936](https://arxiv.org/abs/2609.16936) | 2026-09-15 | RepoAtlas | **+2.4 pts** resolve; **-5.8%** input tokens |
| [2610.33958](https://arxiv.org/abs/2610.33958) | 2026-10-25 | How Much Do Structural Tools Help Small Coding Agents? | **+0.06–0.10 Acc@10**; 4B+tools ≠ 32B; embedding index carries gain |
| [2611.07286](https://arxiv.org/abs/2611.07286) | 2026-11-05 | How Should Agents See Code? | maps are token-savers when localization is the bottleneck |
| [2612.02273](https://arxiv.org/abs/2612.02273) | 2026-12-01 | Training-Free Delegation for Cost Efficiency | **13.0–13.6%** / **44.8–82.6%** cheaper, no significant quality change |
| [2612.03504](https://arxiv.org/abs/2612.03504) | 2026-12-02 | Code as Orchestration | **+2.37 / +21.67 pp** over strongest baselines |
| [2611.04169](https://arxiv.org/abs/2611.04169) | 2026-11-03 | Length Is Cheap, Competition Is Not | **length explains ≤8%** of loss; rival evidence is the real rot |
| [2612.01681](https://arxiv.org/abs/2612.01681) | 2026-12-01 | Self-Context: Graph-Based Context Self-Management | fold/unfold beats irreversible compaction |
| [2612.09200](https://arxiv.org/abs/2612.09200) | 2026-12-05 | Marginal-Utility Gating | keeps **1.5–8.4%** of final-answer context |
| [2612.14807](https://arxiv.org/abs/2612.14807) | 2026-12-09 | Preserving Developer Intent | intent as a **versioned artifact**, not a lost prompt |

---

## Beyond what was asked

These are useful, 2026-pushed tools that complement R11. All were checked through the API on 2026-12-11.

| Tool | Licence | pushed_at | ★ | Why it complements us | Decision |
|---|---|---|---|---|---|
| [muratcankoylan/Agent-Skills-for-Context-Engineering](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering) | MIT | 2026-11-27 | 18,512 | A ready catalogue of context-engineering and multi-agent skills — a source for our skill packs. | **reference** |
| [Meirtz/Awesome-Context-Engineering](https://github.com/Meirtz/Awesome-Context-Engineering) | MIT | 2026-05-28 | 3,348 | Survey + reading list for context engineering; good background for the policy. | **reference** |
| [Windy3f3f3f3f/how-claude-code-works](https://github.com/Windy3f3f3f3f/how-claude-code-works) | MIT | 2026-11-29 | 3,877 | Teardown of a production agent loop and its context handling — a control for our own loop. | **reference** |
| [aeroxy/ast-bro](https://github.com/aeroxy/ast-bro) | MIT | 2026-12-04 | 249 | Lightweight AST shape/call-graph view for the retrieval layer. | **toolbox** |
| [yaswanthme007/tokenscope](https://github.com/yaswanthme007/tokenscope) | MIT | 2026-07-15 | 9 | Profiles session logs so the 20–40% claim can be proven or dropped. | **toolbox** |

---

## Not picked, and why

- **Licence unclear / `NOASSERTION` (idea only):** `aoci-spec/aoci-code`, `GlitterKill/sdl-mcp`, `SyphoDev-yt/roblox-ai-skills`. Never paste their code into this public repository.
- **AGPL / GPL (idea only):** `S4US/Roqer` (AGPL), `sebattfg/ZeroScript-Free` (GPL), and it also automates web chats → **tos: avoid**.
- **Archived:** `gsd-build/gsd-2`, `Roblox/studio-rust-mcp-server`, `boshyxd/robloxstudio-mcp` — reference only.
- **Too heavy for the phone-first path now:** `ParadevAI/Paradev`, `Graphify-Labs/graphify`, `genex-games/genex-desktop`. Useful on a laptop/server later.
- **Paid:** nothing was picked that needs payment. Agent HQ third-party agents need Pro+ ($39) or Enterprise; we do not need them.

---


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[0xhimanshu/governor](https://github.com/0xhimanshu/governor/commit/709ddcd71350afa83d610b403bd74d73abb1eb04) | last commit: 2026-12-10 | alpha | MIT | Independent local prototype
[Adamchanadam/agent-handoff-kit](https://github.com/Adamchanadam/agent-handoff-kit/commit/03470b1de68952de7972a715b74f8ec36b04c210) | last commit: 2026-11-21 | alpha | MIT | Independent local prototype
[adigulalkari/Jev_GC](https://github.com/adigulalkari/Jev_GC/commit/1829c33b594ebc2b302a96ad4d15e8c1d9883f4a) | last commit: 2026-09-25 | alpha | MIT | Independent local prototype
[aeroxy/ast-bro](https://github.com/aeroxy/ast-bro/commit/9af90194d699ad7591f2772a2abffad4aee1a059) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[aoci-spec/aoci-code](https://github.com/aoci-spec/aoci-code/commit/2bdf27238765dd77e8866efb776b664de8d5d2ba) | last commit: 2026-12-13 | alpha | NOASSERTION | Independent local prototype
[avksp/agent-lifecycle-kit](https://github.com/avksp/agent-lifecycle-kit/commit/271236aa6031ac820d9623166e7b0a3aa4c460e3) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[big0lives/codex-task-pointer](https://github.com/big0lives/codex-task-pointer/commit/7d9ef12c81a789cd1cd52fcd311be6bc0c1eb0f5) | last commit: 2026-10-16 | alpha | MIT | Independent local prototype
[boshyxd/robloxstudio-mcp](https://github.com/boshyxd/robloxstudio-mcp/commit/2e4345d2c1d3f7d80c39d3745997dd3c0a901d47) | last commit: 2026-06-06 | abandoned | MIT | Independent local prototype
[championswimmer/pi-context-prune](https://github.com/championswimmer/pi-context-prune/commit/88ab36ea77ec63dc17ebff026725eeffcf9ae15d) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[Chrrxs/robloxstudio-mcp](https://github.com/Chrrxs/robloxstudio-mcp/commit/232acbb6527d0e45d5047733a098a91f9c97cb1d) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[cyanheads/repo-map](https://github.com/cyanheads/repo-map/commit/566de3a84076dbbc349a634f11acd326a063691c) | last commit: 2026-11-13 | stable | Apache-2.0 | Independent local prototype
[EL4CTEO/roblox-skills](https://github.com/EL4CTEO/roblox-skills/commit/726361be30971bc58076b9fc0d3b71b089c1e54c) | last commit: 2026-12-01 | stable | MIT | Independent local prototype
[elara-labs/code-context-engine](https://github.com/elara-labs/code-context-engine/commit/75071156e08a145fab17c8ce30bb5f418286f434) | last commit: 2026-08-23 | alpha | MIT | Independent local prototype
[Erlin0220/context-gc](https://github.com/Erlin0220/context-gc/commit/2b02a88214df7f541e0406168adea16f1816fa16) | last commit: 2026-09-02 | alpha | MIT | Independent local prototype
[fkiene/llmtrim-herdr](https://github.com/fkiene/llmtrim-herdr/commit/88ed6fbeab1cfc1224bece3744b207659bc1123b) | last commit: 2026-07-02 | alpha | MPL-2.0 | Independent local prototype
[frrazer/roblox-game-boilerplate](https://github.com/frrazer/roblox-game-boilerplate/commit/d389bbd44a6f83b01cc2a58a2b0cabe1b7112cce) | last commit: 2026-10-08 | alpha | Unlicense | Independent local prototype
[genex-games/genex-desktop](https://github.com/genex-games/genex-desktop/commit/9b4e4b2e4c8bd0364d2f9365a489b32c3047ab65) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[glincker/stacklit](https://github.com/glincker/stacklit/commit/a0e4e1aac1101cf6b36a79a71aef350328470291) | last commit: 2026-11-19 | alpha | MIT | Independent local prototype
[GlitterKill/sdl-mcp](https://github.com/GlitterKill/sdl-mcp/commit/2a20acbd283a5edf8290fb217eee0ecff86b31f5) | last commit: 2026-10-14 | alpha | NOASSERTION | Independent local prototype
[Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify/commit/27692ddcecec0e183315329e8f418a7c1ff62244) | last commit: 2026-12-13 | alpha | Apache-2.0 | Independent local prototype
[gsd-build/gsd-2](https://github.com/gsd-build/gsd-2/commit/33c00aaffa56e5d394bccce1c8df59fb842e84c5) | last commit: 2026-05-22 | abandoned | MIT | Independent local prototype
[handyutils/sctxx](https://github.com/handyutils/sctxx/commit/37d60265877e79724dd5412096659fccc0eaf31e) | last commit: 2026-09-11 | alpha | Apache-2.0 | Independent local prototype
[hnaymyh123-henry/claude-dev-skill](https://github.com/hnaymyh123-henry/claude-dev-skill/commit/3e87db0c71ff51ad19c932a6849777e66398f556) | last commit: 2026-05-27 | stable | MIT | Independent local prototype
[jallum/beadwork](https://github.com/jallum/beadwork/commit/5d4527e713dffbacc88f6df3c13256b88f948806) | last commit: 2026-09-14 | alpha | MIT | Independent local prototype
[JaredStewart/coderlm](https://github.com/JaredStewart/coderlm/commit/37535f702ab0320919d4be8d84e37e9dcb9bfac1) | last commit: 2026-10-04 | alpha | MIT | Independent local prototype
[jjuraszek/pi-condense](https://github.com/jjuraszek/pi-condense/commit/4838d01326d6222b25689a948087140c45aed770) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[juyterman1000/entroly](https://github.com/juyterman1000/entroly/commit/b398ebde39978813ee2565e863a479051aee37f2) | last commit: 2026-12-14 | alpha | Apache-2.0 | Independent local prototype
[Kainotomic/agent-chief-of-staff](https://github.com/Kainotomic/agent-chief-of-staff/commit/a40c1e38925a9af25dc9fd8ff902acd02ff711e1) | last commit: 2026-11-25 | alpha | MIT | Independent local prototype
[Kalpitadhao77/contextlens](https://github.com/Kalpitadhao77/contextlens/commit/fa160e12d945efe30e4ad1bfb99ca6e1dbf97ce9) | last commit: 2026-07-12 | stable | MIT | Independent local prototype
[krumpstead/opencode-neverending-story](https://github.com/krumpstead/opencode-neverending-story/commit/b6336e8a66b1e8d12fc6360e3973439fda93d129) | last commit: 2026-09-06 | alpha | MIT | Independent local prototype
[Meirtz/Awesome-Context-Engineering](https://github.com/Meirtz/Awesome-Context-Engineering/commit/8b6ede2b5e610774e01d74902d65a51000d671a4) | last commit: 2026-05-28 | stable | MIT | Independent local prototype
[mengwEX/dsh-block-ptc](https://github.com/mengwEX/dsh-block-ptc/commit/91de32fe9aef7b53d1bb3121f8da48babf2b210d) | last commit: 2026-11-09 | alpha | MIT | Independent local prototype
[MSayib/roblox-dev-skill](https://github.com/MSayib/roblox-dev-skill/commit/b0e07a352a16d66967dea62d11c6d0d1fb563be4) | last commit: 2026-12-06 | alpha | MIT | Independent local prototype
[muratcankoylan/Agent-Skills-for-Context-Engineering](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/commit/9f062cad10b9d2d46c0aa4206b025be6bb5a85b1) | last commit: 2026-11-27 | stable | MIT | Independent local prototype
[NightFrost42/dsh-compaction-weave](https://github.com/NightFrost42/dsh-compaction-weave/commit/caf37c0ef22ae384c8388fc7d289b5c47225f363) | last commit: 2026-12-14 | alpha | MIT | Independent local prototype
[open-mercato/cezar](https://github.com/open-mercato/cezar/commit/11b2ce4b53eb3bea6e587cc82a9b3112732c4145) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[ParadevAI/Paradev](https://github.com/ParadevAI/Paradev/commit/4ffd4e3f76eadf5ab2e4fcb5849c456b30197852) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[redhat-et/ripwire](https://github.com/redhat-et/ripwire/commit/3648c0b57922260457d45a0d15f77478441d4f11) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[Roblox/studio-rust-mcp-server](https://github.com/Roblox/studio-rust-mcp-server/commit/b0b6474f55eb1772254d98533e40e8f5abc2260b) | last commit: 2026-04-03 | abandoned | MIT | Independent local prototype
[Ruya-AI/cozempic](https://github.com/Ruya-AI/cozempic/commit/fd41e95b85f283286eaca9419c19825abb6d053b) | last commit: 2026-07-03 | stable | MIT | Independent local prototype
[S4US/Roqer](https://github.com/S4US/Roqer/commit/6981b70446df4df56a8a3d989d0c9048e2f9208e) | last commit: 2026-11-29 | alpha | AGPL-3.0 | Independent local prototype
[salmanzafar949/claude-code-handoff](https://github.com/salmanzafar949/claude-code-handoff/commit/cffcc7a88e378a3f606191327fa669b7bd0a8fe2) | last commit: 2026-12-01 | alpha | MIT | Independent local prototype
[sebattfg/ZeroScript-Free](https://github.com/sebattfg/ZeroScript-Free/commit/32dd8463580ac49fba5434bcc6fb2207aa14a45c) | last commit: 2026-09-10 | stable | GPL-3.0 | Independent local prototype
[seropaski/lets-build](https://github.com/seropaski/lets-build/commit/9e7eef94f8fca62b062a9625025e1b8be870cd4d) | last commit: 2026-10-19 | alpha | MIT | Independent local prototype
[sfc-gh-dkahn/multi-step-plan-runner](https://github.com/sfc-gh-dkahn/multi-step-plan-runner/commit/d351ee3de0e9072b3993642d2bb77a022da4b286) | last commit: 2026-07-28 | alpha | MIT | Independent local prototype
[skyf0xx/hedgehog](https://github.com/skyf0xx/hedgehog/commit/08a354d74eacda4fab74441e93d6eff9864d5609) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[SyphoDev-yt/roblox-ai-skills](https://github.com/SyphoDev-yt/roblox-ai-skills/commit/cf6891a952c9dff7c6d102fc4fcedac8947bb90c) | last commit: 2026-12-10 | stable | NOASSERTION | Independent local prototype
[tirth8205/code-review-graph](https://github.com/tirth8205/code-review-graph/commit/6298c4e714e767dc737e116f5915678e8e752c71) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[TobiasLogic/stratavell](https://github.com/TobiasLogic/stratavell/commit/94bb1a42608a816ccad6389b983367a809048fca) | last commit: 2026-11-30 | alpha | Apache-2.0 | Independent local prototype
[Wanqiu12345/dsh-session-matrix](https://github.com/Wanqiu12345/dsh-session-matrix/commit/7d46ba54f3208e220446cded49e6a0c86490576e) | last commit: 2026-12-13 | alpha | MIT | Independent local prototype
[Windy3f3f3f3f/how-claude-code-works](https://github.com/Windy3f3f3f3f/how-claude-code-works/commit/b578d1279f6461ab0deccf3b82c9dd0deaceff3b) | last commit: 2026-11-29 | alpha | MIT | Independent local prototype
[wrg32786/aigent-os](https://github.com/wrg32786/aigent-os/commit/33139bd98fb8f5ba0781d58ee8e64cd4a22a5d30) | last commit: 2026-12-12 | stable | MIT | Independent local prototype
[yaswanthme007/tokenscope](https://github.com/yaswanthme007/tokenscope/commit/6fe9aca7832f60769fd72de27c502fab270b11f5) | last commit: 2026-07-15 | alpha | MIT | Independent local prototype
[ZaxbyHub/opencode-swarm](https://github.com/ZaxbyHub/opencode-swarm/commit/fcf939bddeb3281d23214fbf93238f82d4ca4b52) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[zhu1090093659/spec_driven_develop](https://github.com/zhu1090093659/spec_driven_develop/commit/14f8c0f2be4421d11b8eb7474cde3ee00fb52b14) | last commit: 2026-07-26 | stable | MIT | Independent local prototype
[zilliztech/claude-context](https://github.com/zilliztech/claude-context/commit/c5326ccb8e2417ce0d512435cdd76ea6bad8f688) | last commit: 2026-11-24 | stable | MIT | Independent local prototype

## Build order

1. **File plan + handoff** — `spec.md` / `plan.md` / `tasks.md` / `handoff.md`; one open task per session. *(R11-1, R11-2)*
2. **Deterministic progress check** — tests + task-row state + diff size + lease; verifier only on failure. *(R11-2)*
3. **Retrieval layer** — 1–2K outline + ripwire/grep ranking + retire-after-read. *(R11-3)*
4. **Cache-aware budget** — stable prefix, batch reads, compact at ~70–80%, measure with tokenscope/governor. *(R11-1, R11-4)*
5. **Swarm behind the coordinator** — context packs, artifact+summary, cap 2–4 workers; cheap read-only delegates for search/review. *(R11-2)*
6. **Roblox/Luau skill card + 10-task 8K/16K/32K sweep** — fix the budget from data. *(R11-6)*
7. **Copilot** — optional Copilot Free lane only; never buy Pro+ for Agent HQ. *(R11-5)*

---

*Every repo above came from a real GitHub API response on 2026-12-11; repo, licence, `pushed_at` and stars are in `REPO_LEDGER_2026-12.csv` with the API URL used. Papers came from the arXiv API on the same day. No secret, key, token, IP address or private case file appears in this file.*


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Preserve an early constraint through a long handoff

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
big0lives/codex-task-pointer | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Adamchanadam/agent-handoff-kit | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
salmanzafar949/claude-code-handoff | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
TobiasLogic/stratavell | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
0xhimanshu/governor | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
NightFrost42/dsh-compaction-weave | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mengwEX/dsh-block-ptc | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Wanqiu12345/dsh-session-matrix | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
handyutils/sctxx | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
wrg32786/aigent-os | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
krumpstead/opencode-neverending-story | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
muratcankoylan/Agent-Skills-for-Context-Engineering | BEYOND | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Meirtz/Awesome-Context-Engineering | BEYOND | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Windy3f3f3f3f/how-claude-code-works | BEYOND | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Combine worker results without losing constraints

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
jallum/beadwork | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sfc-gh-dkahn/multi-step-plan-runner | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Kainotomic/agent-chief-of-staff | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ZaxbyHub/opencode-swarm | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ParadevAI/Paradev | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
open-mercato/cezar | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
seropaski/lets-build | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
zhu1090093659/spec_driven_develop | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
skyf0xx/hedgehog | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
avksp/agent-lifecycle-kit | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
hnaymyh123-henry/claude-dev-skill | R11-2 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Retrieve only the relevant passage

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
redhat-et/ripwire | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
tirth8205/code-review-graph | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
aeroxy/ast-bro | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
zilliztech/claude-context | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
elara-labs/code-context-engine | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
glincker/stacklit | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
cyanheads/repo-map | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
JaredStewart/coderlm | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Graphify-Labs/graphify | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
aoci-spec/aoci-code | R11-3 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Retain all required facts after compression

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
fkiene/llmtrim-herdr | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Ruya-AI/cozempic | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
championswimmer/pi-context-prune | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
jjuraszek/pi-condense | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
adigulalkari/Jev_GC | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Erlin0220/context-gc | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Kalpitadhao77/contextlens | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
juyterman1000/entroly | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
yaswanthme007/tokenscope | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
GlitterKill/sdl-mcp | R11-4 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Retain a Roblox build constraint in a small context

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
EL4CTEO/roblox-skills | R11-6 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
MSayib/roblox-dev-skill | R11-6 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
frrazer/roblox-game-boilerplate | R11-6 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Chrrxs/robloxstudio-mcp | R11-6 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
genex-games/genex-desktop | R11-6 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
SyphoDev-yt/roblox-ai-skills | R11-6 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
S4US/Roqer | R11-6 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
