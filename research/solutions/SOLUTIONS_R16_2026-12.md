# SOLUTIONS R16 — the offline brain: a main controller for context, memory and agents

FOR: Micah · FROM: OpenCode · DATE checked: **2026-12-11** · ABOUT: an offline "brain" that runs on the phone, keeps project memory, prunes and rotates context, supervises agents, checks quality in the background, and keeps two children's profiles apart — at $0.

This is **research batch R16** (issue #387). It is **research only**: no feature is being built here, and no pick is wired into a product. Inputs follow `gh issue view 327 --repo someonee12345678-hue/Opencode-` (repos pushed on or after 2026-01-01, licence gate, no paid picks, never invent a repo, public text only, one PR), and it feeds the same picture as R12 (#371, the child interface) and R15 (#382, the software factory).

**How this was checked (2026-12-11).** Every repo's licence, `pushed_at` and stars came from the GitHub REST API (`https://api.github.com/repos/<owner>/<repo>`) on **2026-12-11**; the API URL is in `REPO_LEDGER_2026-12.csv`. I then opened the actual files named below through the Contents API at the commit shown. I ran two free local examples: **`sqlite-vec`** (a tiny vector table, query returned rows 3 and 1 at distance 0.0707) and **`model2vec`** (`minishlab/potion-base-8M` encoded 2 sentences to 256-dim vectors, norm 1.0). I did **not** install or run Aether, SmolChat, MNN, llama.cpp, OpenHands, Letta, mem0, Zep or any cloud model. Nothing was paid for. Claims I could not confirm in code or docs are marked **NOT CHECKED**.

**Paper library.** `research/arxiv/recon.py` on this tree still defines only topics 1–7. Topic 9 (#385) has **no cards yet**, so `ask_library.py` returned no topic-9 paper. I therefore used the closest cards from topics 1, 4, 6 and 7 (each cited below) and ran `ask_library.py` on the brain's questions; the answers are named next to the findings.

**One-line answer.** Put the brain **on the phone as plain code plus SQLite plus Markdown files**, make the first routing decision with a **300M–1.7B model or, better, a static-embedding classifier (0 cloud tokens)**, escalate to free cloud lanes **only** when a code check or a calibrated threshold says so, keep the canonical plan and rules **on disk and re-injected every turn**, and give each child **a separate database and memory folder** under one read-only parent view. The local controller must fit a **4096-token** lane, so it should classify, retrieve, compact and supervise — **not** generate long answers.

---

## The brain at a glance (macro → micro)

The Owner described one controller with six jobs. The dependency order matters: memory and routing are the floor; context management and supervision sit on top; quality and child profiles are the outer shell.

```
                         ┌────────────────────────────────────────────┐
                         │  R12 child interface (#371)  ·  R15 factory │
                         │  (UI)                          (#382)       │
                         └───────────────▲────────────────────────────┘
                                         │ one plain status + approvals
        ┌────────────────────────────────┴───────────────────────────────┐
        │                    THE BRAIN (offline, on the phone)          │
        │                                                                │
        │  6. Two child profiles ── separate DB / memory / limits        │
        │        ▲                                                       │
        │  5. Background quality ── canaries, spot checks, critic        │
        │        ▲                                                       │
        │  4. Agent supervisor ─── one plan, 2–4 workers, verifier       │
        │        ▲                                                       │
        │  3. Context manager ──── prune → compact → rotate → re-pin     │
        │        ▲                                                       │
        │  2. Project memory ───── plans, logs, state cards, handoffs    │
        │        ▲                                                       │
        │  1. Local controller ─── gate → cascade → free cloud only      │
        │                                                                │
        │  base: SQLite + Markdown files + static embeddings (all local) │
        └────────────────────────────────────────────────────────────────┘
```

**Macro dependencies.** The controller (1) cannot decide without retrieval (2); retrieval is useless if the context manager (3) throws the answer away; supervision (4) needs a clean context pack; quality (5) needs a stable canary set and a ledger; the child profiles (6) are a **data-isolation** rule that must be designed into (2) from the first table, not bolted on.

**Micro dependencies.** One SQLite file per scope → FTS5 + vector table → a `route` row per request → a `run` row per agent turn → a `canary` row per check → a `profile` row that owns the file. The plain status the Owner reads is a **view** over the last N run rows, not a second system.

---

## Comparison of existing systems (the name brands, read on 2026-12-11)

These are background comparisons. Several are older than 2026 or not phone-first; per #327 rule 1 they are named as background, not picked as the build. Their numbers are quoted from their own README/papers and marked when unverified.

| System | Licence | `pushed_at` / ★ | How it manages memory | How it manages context | How it supervises agents | Offline on a phone? | Published token saving (source, date) |
|---|---|---|---|---|---|---|---|
| **Letta** (f.k.a. MemGPT) → `letta-code` | Apache-2.0 | 2026-12-11 / 4,004 (`letta-ai/letta` main is now meta only; source moved) | Memory **blocks** rewritten by the agent, **MemFS** tracked in git, `/search` over all messages, `/sleeptime` "dreaming" | Self-editing context; compaction by rewriting memory, not a fixed summariser | Built-in subagents (general, forked, recall); agents can call other agents | **Partly**: local backend exists; Node/Python; **NOT CHECKED on Android** | No official token figure found — **NOT CHECKED** |
| **mem0** | Apache-2.0 | 2026-12-11 / 70,367 | User / session / agent memory; single-pass ADD-only extraction; entity linking; multi-signal retrieval (semantic + BM25 + entity) | Retrieval injects a small memory slice rather than history | Not a supervisor; a memory layer libraries call | **No**: needs a vector store and an LLM; self-host possible, not phone-first | **6.8–7.0K tokens** per query, 94.4 LongMemEval / 92.5 LoCoMo (README, April 2026 algorithm; managed platform caveat) |
| **Zep / Graphiti** | Apache-2.0 (Graphiti; `zep` repo is examples) | 2026-12-11 / 33,486 (Graphiti) | **Bi-temporal knowledge graph**; episodes, entities, edges; incremental updates; provenance | Hybrid semantic + keyword + graph traversal; historical queries | Not a supervisor; context/service layer | **No**: Neo4j/FalkorDB + LLM + embeddings; server-class | No 2026 token figure in the repos — **NOT CHECKED** |
| **LangGraph** | MIT | 2026-12-11 / 46,203 | Short-term state + long-term store; SQLite/Postgres **checkpointers** | Persist and replay graph state; human-in-the-loop interrupts | Graph nodes/edges; supervisor and swarm patterns are libraries on top | **Partly**: Python; SQLite checkpointer helps, but not phone-first | No official token figure — **NOT CHECKED** |
| **CrewAI** | MIT | 2026-12-11 / 61,755 | Unified memory + storage; recall/analyze flows; scopes | Task context passed between agents; not an auto-compactor | `sequential` / `hierarchical` (a manager delegates) | **Partly**: Python; **NOT CHECKED on Termux** | No official token figure — **NOT CHECKED** |
| **AutoGen** | CC-BY-4.0 (**archived**) | 2026-11-12 / 61,984 | Conversation state per agent | Group-chat history; no production auto-compaction | `GroupChatManager` picks speakers | **No**; archived, reference only | None — **NOT CHECKED** |
| **OpenHands** (V1) | MIT | 2026-12-11 / 1,492 (`software-agent-sdk`) | Event history; context **View**; memory module | **Condensers**: `NoOp`, `LLMSummarizing`, `Pipeline`, rolling; `keep_first`, token/event triggers, hard-reset retries | Controller/agent loop; `subagent` registry/scope | **No**: server/desktop | No published percentage in the files read — **NOT CHECKED** |
| **Claude Code** | **No licence** (repo) | 2026-12-11 / 159,009 | Session transcript; CLAUDE.md | Auto-compaction near the window; **known bugs** in the public tracker: re-summarising drops earlier decisions, fires early/repeatedly | Hooks + subagents | **No**: cloud model | No official saving; public issues report loss — **NOT CHECKED** |
| **OpenAI Codex** | Apache-2.0 | 2026-12-11 / 137,980 | Session + AGENTS.md | Auto-compaction; session resume | CLI agent + CI runner | **No**: cloud model | No official saving — **NOT CHECKED** |
| **RouteLLM** | Apache-2.0 | **2024-08-10** (background) / 5,764 | None | Router only | None | Router code is local, but trained on 2024 data | **up to 85% cost cut at 95% GPT-4 quality**; **>40% cheaper** than commercial (README, checked 2026-12-11) |
| **Claw Orchestrator** (2026) | MIT | 2026-12-11 / 658 | Per-turn ledger; session handoff | Compaction on every engine | **Strong**: one runtime over Claude/Codex/OpenCode/A2A; delegation, councils, swarms, `maxBudgetUsd`, checks the agent did not write | **No**: Node 22, laptop/server | No published %; exposes token/cost ledger | 
| **Pi Herdsman** (2026) | Apache-2.0 | 2026-12-11 / 255 | Ownership + branch-based Leads | Session/agent scope | **Strong**: Chief → Manager → Lead → Agent, nested delegation, usage visibility | **No**: Pi + herdr | No published % | 
| **planning-with-files** (2026) | MIT | 2026-12-11 / 28,508 | `task_plan.md`, `findings.md`, `progress.md` on disk | **Re-injects the plan every turn**, re-reads after `/clear`/compaction, completion gate | Not a supervisor | **Yes by design**: plain files + hooks; OpenCode plugin | Vendor measurement: re-orientation **13.3 → 5.0 turns**; 3/3 blind A/B (README, 2026) |
| **Aether** (2026) | MIT | 2026-11-27 / 54 | Local memory repository, graph, topics, markers | `AutoCompaction` (80% default), `ContextHygiene` (truncate stale tools, keep last 6), `HistoryCompactor` | Subagents, `GoalJudge`, background runs | **Yes**: native Android + local GGUF + 9Router | No %; concrete constants only |
| **Another Brain** (2026) | MIT | 2026-12-07 / 3 | SQLite + FTS5 + local ONNX embeddings, soft-forget diary, `BRAIN_ID` | Retrieval (not compaction) | MCP memory tools | **Likely** on Termux (pure Python + CPU embeddings); **NOT CHECKED** | No % | 
| **Mind** (2026) | MIT | 2026-10-30 / 209 | SQLite, spaces/tags/links, three tiers, checkpoints | Session summaries/checkpoints | Not a supervisor | **Partly**: Bun; **NOT CHECKED on Termux** | Vendor 86.67% LongMemEval-S, no token % |

**What this table says.** The name brands are excellent at *one* layer each: Letta/mem0/Graphiti at memory, OpenHands/Claw/Pi at supervision, planning-with-files/Aether at context. **Nobody ships the closed loop on a phone at $0.** That gap is the design below.

---

## R16-1 — Local controller: a small offline model that decides and dispatches

**Constraint from the Owner.** The Nothing Phone (3) is arm64; apccs's `qwen4_local` lane has a **4096-token context**. The controller cannot be a chatbot: it must fit a classification prompt, a small state card and a retrieved slice inside ~4K.

| Candidate | Licence | `pushed_at` / ★ | What it gives us | Fit | How it would work here | Decision |
|---|---|---|---|---|---|---|
| **aether-aiagent/aether** (`1217dae32809`) | MIT | 2026-11-27 / 54 | Native Android agent: local GGUF, 9Router local model router, fallback chains, subagents, `GoalJudge`, `AutoCompaction`, `ContextHygiene` | **meets** the whole loop, on the phone | Phone: local GGUF + 9Router; the `ContextHygiene` rule (keep last **6** tool results verbatim, truncate stale to **4,000** chars, full data stays in DB) is a ready policy. Actions: the Offline brain can copy the idea; the Android app is an optional shell | **reuse code** (MIT) / **copy idea** |
| **ggml-org/llama.cpp** (`441c2309d1ba`) | MIT | 2026-12-11 / 138,827 | The runtime under most phone apps; GGUF, CPU/GPU, quantisation | **meets** the runtime | Phone: run a 0.3B–4B GGUF; Actions: not needed (the factory uses cloud) | **reuse code** |
| **alibaba/MNN** (`052fca7c26dc`) | Apache-2.0 | 2026-12-10 / 16,766 | MNN-LLM; **MNN-Pocket-0.3B** (300M, 32K ctx, INT4 **173 MB**, ~350 tok/s) | **meets** the tiny-controller option | Phone: 0.3B for classify/summarise; 4B only for hard local turns. 32K context on a 0.3B model is the one place a long local prompt is plausible | **reuse code** |
| **mlc-ai/mlc-llm** (`ca6274826acd`) | Apache-2.0 | 2026-11-21 / 23,439 | Compiled deployment across mobile/GPU | **partial** — more setup than llama.cpp | Phone/laptop: only if we need compiled GPU kernels; not the default | **toolbox** |
| **pytorch/executorch** (`81b773db75df`) | LICENSE = **BSD** (API shows NOASSERTION) | 2026-12-11 / 5,219 | PyTorch on-device runtime | **partial** — needs exported models | Phone: only if a model ships as `.pte`; otherwise skip | **toolbox** |
| **ollama/ollama** (`1d3e7b7cc6b7`) | MIT | 2026-12-11 / 189,894 | OpenAI-compatible local server; easy on Termux | **partial** — heavier than a JNI app | Phone: dev convenience; not the shipped path | **toolbox** |
| **shubham0204/SmolChat-Android** (`c604efed0815`) | Apache-2.0 | 2026-12-03 / 936 | Clean llama.cpp + JNI Android reference: `smollm/src/main/cpp`, `SmolLM.kt` | **meets** the "smallest Android integration" | Phone: borrow the JNI + database shape; it is the simplest honest Android GGUF example read here | **reuse code** |
| **aurelio-labs/semantic-router** (`ec0bc63c5e29`) | MIT | 2026-12-08 / 4,076 | Semantic intent routes with local encoders | **meets** the no-LLM gate | Phone/SQLite-side: route "chat / retrieve / build / ask-adult" without a generative call | **reuse code** (already R8) |
| **vllm-project/semantic-router** (`ede209ede9b8`) | Apache-2.0 | 2026-12-11 / 6,686 | Programmable model/compute decision layer | **partial** — server-scale | Actions/server: policy layer for the factory; not the phone | **toolbox** (already R8) |
| **lm-sys/RouteLLM** (`0b64fdafe049`) | Apache-2.0 | **2024** / 5,764 | Calibrated cost threshold between weak/strong models | **partial** — background only (old) | Actions: copy the **threshold calibration** idea, not the code | **copy idea** (background) |
| **XLIAaron/BABR** (`1c7ff02def80`) | **No licence** | 2026-12-02 / 0 | Certified multi-stage routing (commit/continue/defer) | **partial** — guarantees, no numbers | Actions: copy the policy shape; code is idea only | **idea only** |

**How small can the controller be?** The evidence points to **two sizes, not one**:

- **Gate (0 parameters):** a static embedding plus a tiny logistic classifier. `model2vec`'s static models are ~30 MB, need no torch, and are **up to 30,000× faster than transformer embeddings on CPU** (README, checked 2026-12-11). The Jinx paper (2612.07624) is the same lesson: a **small logistic model** over lexical/link signals ranked true duplicates first 0.72 and top-5 0.92, and embeddings/LLM judges did **not** improve it. So the first decision should be **non-generative** — that is where the biggest token saving is.
- **Controller (0.3B–1.7B):** MNN-Pocket-0.3B shows a **300M** model with **32K** context at **173 MB** INT4 (README 2026-11-04; paper 2611.12311). The supervisor paper (2612.00080) uses **Qwen3-1.7B and Qwen3-4B** agents with **2B–4B** supervisors. The instruction-conflict study (2610.33201) covers **0.6B–122B**. A **0.6B–1.7B** local model is enough to classify and summarise; use **4B** only for ambiguity.

**Recommendation.** Build the controller as a **cascade with a non-LLM gate**:

1. **Tier 0 — deterministic (0 tokens):** regex, file existence, tests, SQLite FTS, canary status. If a check answers, stop.
2. **Tier 1 — static embedding gate (0 cloud tokens):** model2vec/semantic-router → `chat | retrieve | build | supervise | ask_adult`. This is the phone's default.
3. **Tier 2 — local 0.3B–1.7B (0 cloud tokens):** summarise, rewrite a query, choose a route when Tier 1 is close, or draft a state card. Keep the prompt **≤ 1.5–2K tokens** so the 4096 lane has room for the retrieved slice.
4. **Tier 3 — free cloud lanes only on escalation:** OpenCode Zen free, NVIDIA, Groq, SambaNova. Escalate on a **failed check**, a **calibrated confidence threshold**, or a task class the gate marks as "generation".
5. **Tier 4 — Owner's plan only** when Tiers 0–3 cannot finish, never silently.

**Cost.** Tiers 0–2 cost **$0 API tokens**; the only "cost" is phone battery. Each call kept in Tier 0–2 removes a whole cloud prompt+completion. We have **no measured percentage for our own traffic**, so the build must record `tokens_before` / `tokens_after` per run and report the real number — do not promise a % up front.

**Complement or compete.** Complements `apccs2_router.py` and the route ladder: the brain becomes the **offline first tier** and leaves the cloud ladder authoritative above it. Complements R8's semantic-router picks (reuse, not re-research). Competes with nothing in apccs; it is the missing floor.

---

## R16-2 — Retrieval over the project's own memory

**What must be searchable:** plans, logs, state cards, handoffs and decisions — plus the rules the Owner must never repeat. It must stay fresh, work offline, and cite where an answer came from.

| Candidate | Licence | `pushed_at` / ★ | What it gives us | Fit | How it would work here | Decision |
|---|---|---|---|---|---|---|
| **asg017/sqlite-vec** (`04d28bd21773`) | Apache-2.0 | 2026-05-18 / 8,296 | Pure-C vector search **inside SQLite**; float/int8/binary; runs anywhere SQLite runs | **meets** the phone store | Phone: one `.sqlite3` per child, `vec0` table beside FTS5. **Ran here:** a 3-row table returned the two nearest rows at 0.0707 — it works with no service | **reuse code** |
| **MinishLab/model2vec** (`29c4ca8153c4`) | MIT | 2026-12-11 / 2,315 | Static embeddings, no torch, ~30 MB; dense + sparse (BM25 replacement) | **meets** offline embeddings | Phone: encode documents once; query in milliseconds on CPU. **Ran here:** `potion-base-8M` → 2 × 256-dim, norm 1.0 | **reuse code** |
| **Flowerf19/another-brain** (`1ea17192b0e1`) | MIT | 2026-12-07 / 3 | One executable: **SQLite + FTS5 + vector** + local ONNX embeddings; 8 tools; **soft-forget** with 7–365-day lifespans; `BRAIN_ID` scopes | **meets** memory + citation + two-profile isolation | Phone: single process, no daemon; `BRAIN_ID` = child id. The diary-forgets-on-purpose rule maps to "don't keep a child's data forever" | **reuse code** |
| **GabrielMartinMoran/mind** (`4e9a41e94328`) | MIT | 2026-10-30 / 209 | SQLite memory with spaces, tags, links, tiers, **checkpoints**, FTS, optional embeddings | **partial** — good shape, Bun runtime | Laptop/phone: copy the checkpoint + tier idea; check Bun on Termux before shipping | **toolbox** |
| **mem0ai/mem0** (`50d6f4435b39`) | Apache-2.0 | 2026-12-11 / 70,367 | Multi-signal retrieval, entity linking, user/session/agent scoping | **partial** — server/vector store | Actions: if the factory needs shared memory; phone uses simpler SQLite | **toolbox** |
| **getzep/graphiti** (`d34b01a4c393`) | Apache-2.0 | 2026-12-11 / 33,486 | Bi-temporal graph; facts change over time; provenance | **partial** — heavy | Actions/server later, for "what was true then" in long projects | **toolbox** |
| **qdrant/fastembed** (`523b86d6532c`) | Apache-2.0 | 2026-12-11 / 3,334 | Easy local embeddings on CPU/GPU | **partial** — Python/ONNX, heavier than model2vec | Laptop/Actions: batch re-embedding of the archive | **toolbox** |
| **neuml/txtai** / **unum-cloud/USearch** | Apache-2.0 | 2026-12-11 / 13,836; 2026-12-05 / 4,422 | All-in-one semantic search / fast vector index | **partial** | Laptop: prototyping; not the phone default | **toolbox** |
| **facebookresearch/faiss**, **chroma-core/chroma**, **qdrant/qdrant**, **quickwit-oss/tantivy** | MIT / Apache-2.0 / Apache-2.0 / MIT | all 2026-12 | Similarity / vector DB / full-text | **partial** — server or native build | Actions/server: only if the archive outgrows SQLite | **toolbox** |

**Keeping it fresh and citing it.** Every memory row gets `source_path`, `git_commit`, `section`, `valid_from`, `superseded_by`, `confidence`, `child_id`. An answer returns a **citation tuple** `(path, commit, section, snippet)`; the UI shows it, and a missing tuple means "no answer" (the same cite-or-abstain rule UCLRCDE already uses). Freshness is a **content hash** per file: on open, re-embed only changed chunks. Use **retire-after-read** (R11, paper 2607.25431: **50–87%** fewer tokens) so a file already read is not re-sent.

**Papers next to the repos.**

- **You Don't Need Long Context, You Need the Record** (2611.39334, 2026-11-29): post-compaction context had **6% exact** and **40% gist** answers; agents scored as low as **22%** on earlier work; a searchable record + one instruction raised it to **90%** vs **56%** baseline; four models scored **81%+**. → Keep the full record; retrieve it.
- **Leto: Utility-Centric Agent Memory** (2611.33005, 2026-11-24): judge memory by whether it helps the **next** request, not fidelity; +**16.3 pp** PrefEval personalisation, best on MemoryArena, fewer tokens than raw-history retrieval. → Score memories by use, expire the rest.
- **MESH** (2612.05915, 2026-12-03): multi-hop retrieval for confidential enterprise systems. → The citation/provenance shape for private project memory.

**Complement or compete.** Complements `apccs_memory_bench.py` (same metrics; mem0's 6.8–7.0K-token figure is a published baseline) and `apccs2_context.py` (state cards become retrievable rows). Competes with nothing; it replaces ad-hoc file reads.

---

## R16-3 — Automatic context management: prune, compact, watch, drift, rotate, carry rules

This is the item the Owner cares most about ("no manual handoffs and no starting new chats"). The honest finding: **compaction is lossy, and the best systems now prefer a searchable record plus re-injection over a summary.**

| Candidate | Licence | `pushed_at` / ★ | Mechanism | Fit | How it would work here | Decision |
|---|---|---|---|---|---|---|
| **OthmanAdi/planning-with-files** (`db30fd965914`) | MIT | 2026-12-11 / 28,508 | Three files (`task_plan.md`, `findings.md`, `progress.md`); **re-injected every turn**; re-read after `/clear`/compaction; hash-attested; completion gate | **meets** drift + rotation + "never repeat a rule" | Phone/Actions: the canonical state. Re-inject **rules + phase** each turn; on rotation, the new chat starts from the files, not a summary. Vendor measurement: re-orientation **13.3 → 5.0 turns** | **reuse code** |
| **aether-aiagent/aether** (`1217dae32809`) | MIT | 2026-11-27 / 54 | `ContextHygiene`: keep last **6** tool results verbatim, truncate stale to **4,000** chars in the working copy, DB keeps full; `AutoCompaction`: **80%** default, lowered when the server's context is smaller; images budget | **meets** prune + size watch | Phone: deterministic prune first; only summarise at 70–80%; never lie that the model said the summary | **reuse code** |
| **OpenHands/software-agent-sdk** (`65b1889a874c`) | MIT | 2026-12-11 / 1,492 | `context/condenser/`: `Base`, `NoOp`, `LLMSummarizing`, `Pipeline`; `keep_first`, token/event triggers, hard-reset retries; `View` is read-only | **meets** compaction architecture | Actions: the cleanest condenser interface read here; copy the **keep_first + pipeline + hard-reset** shape | **reuse idea** (MIT) |
| **Compresr-ai/Context-Gateway** (`9f419beb0015`) | Apache-2.0 | 2026-10-21 / 646 | Proxy compacts history in the background at a **75%** trigger; pre-computes the summary so compaction is instant | **partial** — needs a summariser model/key; proxy | Actions/laptop: useful pattern (pre-compute the summary while the agent works); not phone-offline | **toolbox** |
| **sdwolf4103/opencode-working-memory** (`701cf8e74672`) | MIT | 2026-10-23 / 201 | Persistent workspace memory + hot session context + compaction-based extraction, zero extra API calls | **partial** — OpenCode-specific | Phone: borrow the "extract on compaction, no extra call" rule | **toolbox** |
| **blader/baton** (`c7213e1411b6`) | MIT | 2026-06-14 / 62 | One verified Markdown handoff file between agents | **meets** handoff | Rotation: write `handoff.md`, validate it, then start fresh | **copy idea** |
| **big0lives/codex-task-pointer** (`7d9ef12c81a7`) | MIT | 2026-10-16 / 213 | Pre-compaction hook + CAS task pointer outside the compacted region | **meets** "rules not lost" | Copy the pointer-outside-context rule (already R11) | **toolbox** |
| **anishh15/WhoWins** (`4638423e017f`) | Apache-2.0 | 2026-10-27 / 2 | 1,080 code-scored instruction-conflict scenarios + 7 experiments across 0.6B–122B | **meets** drift measurement | Actions: run the **same conflict tests** against our pin order; use as a canary | **reuse idea** |

**The rules the design must follow (each with its evidence):**

1. **Prune deterministically first.** Old tool output is the bulk of a bloated context; truncate stale tool results and keep the last few verbatim (Aether's constants are a sane start). This needs no model call.
2. **Summarise only at 70–80%, and preserve reasoning + consequences.** Transparent compaction continued the pre-compaction plan significantly more often; with compaction **off**, the agent continued in **15/15** runs (2611.38421, 35 runs/arm, Pi + Qwen3.8-27B and GPT-6.1 Terra). A summary that keeps only conclusions loses the plan.
3. **Keep a searchable record, not just a summary.** 2611.39334: summaries held **6% exact / 40% gist**; retrieval restored **90%** vs **56%**. One line ("search the record") was necessary; without it agents often did not search.
4. **Prefer reversible fold/unfold to irreversible compaction.** Self-Context (2612.01681, 2026-12-01) records exploration in an editable graph and folds/unfolds history; it names "irreversible compaction" as the failure. This is the strongest argument for the **record + view** design.
5. **Gate what enters the context by marginal utility.** MUG (2612.09200, 2026-12-05) admits a passage only if it moves the answer, keeping **1.5–8.4%** of final-answer context. Confidence and self-consistency gates were worse than the best fixed policy on at least one benchmark. → Do not trust "the model feels confident".
6. **Watch drift with a rule that stays in front.** Within one message the **first** of two conflicting lines wins **72.42–94.66%**; across messages it keeps only **22.95–62.65%**; at most **2.92%** of decided pairs flag the conflict (2610.33201, 1,887,356 replies). → Re-inject the rules at the **top of every turn**, and test conflicts with WhoWins-style cases.
7. **Watch size and quality together.** Track tokens, but also a **canary pass rate** and a **rule-follow check**; a drop in either is the real signal, not the window percentage. The Claude Code tracker is the cautionary tale: public issues report compaction re-summarising and **dropping earlier decisions**, and firing at **27–58%** of a large window — the trigger is not quality.
8. **Rotate automatically from files.** The rotation is: finish the phase → write `handoff.md` + update `progress.md` → open a fresh session with `task_plan.md`, `findings.md`, pinned `rules.md` and the statement "search the record for X". No manual new chat, no lost rules.

**Papers next to this section.** 2611.38421 (compaction continuity), 2611.39334 (record), 2612.01681 (fold/unfold), 2612.09200 (MUG), 2612.14381 CARTA (2026-12-09: anticipate compaction to guide admission/cache; R11 quotes **14–32%** more throughput), 2610.33201 (instruction conflicts). Anything not in an abstract is **NOT CHECKED**.

**Complement or compete.** Complements `apccs2_context.py` (dispatch cards, handoffs, context metrics) and `apccs_prehandoff.py` (pre-handoff gate, fresh-chat starter pack): the brain **automates** the gate and the starter pack instead of asking a human. Competes with no earlier pick; R11 deliberately left measured compaction numbers as a gap, and this section uses them.

---

## R16-4 — Spinning up and supervising agents

**What the Owner asked:** the brain spins up agents on its own, routes each job to the cheapest capable model, retries, and knows when to stop.

| Candidate | Licence | `pushed_at` / ★ | Supervision model | Fit | How it would work here | Decision |
|---|---|---|---|---|---|---|
| **Enderfga/claw-orchestrator** (`9254820aa155`) | MIT | 2026-12-11 / 658 | One runtime over Claude/Codex/OpenCode/A2A; **delegation**, councils, swarms, `fallbackEngines`, `session_handoff`, `maxBudgetUsd`, **acceptance contracts the agent did not write**, per-turn token/cost ledger | **meets** nearly every requirement | Laptop/Actions: the factory runner. "A run counts as done only when checks it did not write pass" is the stopping rule to copy. Phone: too heavy (Node 22) | **reuse idea** |
| **boadij/pi-herdsman** (`0c0e774f4fdb`) | Apache-2.0 | 2026-12-11 / 255 | **Chief → Manager → Lead → Agent**; nested delegation, branch ownership, explicit authority, token/cost visibility | **meets** hierarchy + supervision | Actions: the authority model for R15. Phone: Pi/herdr is not a phone stack | **toolbox** |
| **langchain-ai/langgraph** (`2014475dc14a`) | MIT | 2026-12-11 / 46,203 | Durable graph execution; SQLite/Postgres checkpointers; interrupts; supervisor/swarm as patterns | **partial** — a framework, not a policy | Actions: use the **checkpoint + resume** idea; keep our own file plan | **toolbox** |
| **crewAIInc/crewAI** (`a9ede40f0bf3`) | MIT | 2026-12-11 / 61,755 | `hierarchical` process: a manager agent delegates to role agents | **partial** — role-play overhead | Actions later, only if the factory needs roles; not the phone | **toolbox** |
| **OpenHands/software-agent-sdk** (`65b1889a874c`) | MIT | 2026-12-11 / 1,492 | Controller/agent loop, `subagent` registry/scope, condenser, critic | **partial** — SDK, not a phone app | Actions: clean reference for subagent scope + condenser | **reuse idea** |
| **openai/openai-agents-python** (`2e9813914c7b`) | MIT | 2026-12-11 / 31,159 | Lightweight handoffs/agents/tracing | **partial** — OpenAI-leaning | Actions: a fallback framework; no offline story | **toolbox** |
| **EthanReedLabs/sulde** (`4a8cf80f4f59`) | MIT (repo says **"noncommercial"** in its description — confirm before reuse) | 2026-10-09 / 91 | Task definition → assignment → supervision → checks → rework; knowledge/memory with sources; worktree per job | **meets** the delivery loop | Actions: copy the task/acceptance/rework shape; treat code as idea only until the noncommercial wording is cleared | **toolbox / idea only** |
| **VisionForge-OU/foreman** (`92d7f7971ca4`) | LICENSE = MIT, API **NOASSERTION**; vendored skills under Matt Pocock's licence | 2026-06-29 / 361 | Gated software-delivery pipeline over headless Claude Code | **partial** | Actions: idea only (licence + host-specific) | **idea only** |
| **microsoft/autogen** (`8390985108cb`) | CC-BY-4.0, **archived** | 2026-11-12 / 61,984 | `GroupChatManager` speaker selection | **no** — archived, not a code licence | Reference only | **reject** |

**The supervisor policy (copy these, not a framework):**

1. **One coordinator writes canonical state.** Only the brain writes `task_plan.md`, the ledger and the merge. Workers get a **context pack** (objective, constraints, slice, tools, schema, budget, deadline, task id) and return **artifact + short summary + references**.
2. **Cap the fan-out.** **2–4 workers** with a verifier is the default; go wider only for independent breadth. Delegation paper 2612.02273 (2026-12-01): training-free delegation cut median cost **13.0–13.6%** (issue resolution, SWE-Bench Pro) and **44.8–82.6%** (code review, c-CRAB) with **no significant quality change**.
3. **Route each job to the cheapest capable lane:** deterministic check → local 0.3B–1.7B → free cloud → plan. Use the route ladder; never pick a paid model silently.
4. **Retry is bounded and typed.** At most **2** repairs per job, each from a fresh context pack with the failing check and the diff. After that, stop and write a plain status.
5. **Stopping is deterministic first.** Stop on: acceptance checks pass, budget exhausted, no progress for N turns (no new file, no test change), or a verifier says the same thing twice. Only ask a model "is it done?" when a deterministic check cannot decide.
6. **Record every turn.** `run_id`, model, lane, tokens in/out, cost, wall time, check result. The production study of an issue-to-merge pipeline (2612.01448, 2026-12-01) found **67.9%** of merged agent PRs needed **no human commit**, and implementation was only **31.0%** of the bill — so measure the whole loop, not just generation ($961.24 + $256.80 over five months in that study).

**Supervisor trust.** The supervisor-placement study (2612.00080, 2026-11-30) is blunt: an independent supervisor cut attack success **86% → 22%**, but only **8%** of attacked tasks finished safely because it blocked clean actions; requiring the supervisor to **quote the offending text** and cancelling unsupported blocks **in code** raised safe completion **8% → 77%** (Qwen3-4B), and a **separate-user** supervisor failed in **0** of a scripted compromised-agent run. → Put the supervisor in a **separate process/user**, make it quote, and enforce blocks in code.

**Complement or compete.** Complements R11's coordinator picks (`beadwork`, `multi-step-plan-runner`) and R15's factory: R16 supplies the **offline supervisor and router**; R11/R15 supply the build sandbox and merge gate. Claw Orchestrator is the strongest **runner** but is laptop/server, not phone — use it on Actions, not as the phone brain. Sulde/foreman are idea-only until licence wording is clear.

---

## R16-5 — Background quality checks, canaries, a critic, and one plain status

| Candidate | Licence | `pushed_at` / ★ | What it gives us | Fit | How it would work here | Decision |
|---|---|---|---|---|---|---|
| **promptfoo/promptfoo** (`e45f0f954e51`) | MIT | 2026-12-11 / 28,268 | Declarative evals, assertions, model comparison, red teaming, CI/CD; "evals run 100% locally"; Ollama + many providers | **meets** canaries + spot checks | Actions: run the canary suite on every PR; Phone: read the JSON result only | **reuse code** |
| **confident-ai/deepeval** (`945bf11d4de1`) | Apache-2.0 | 2026-12-11 / 20,194 | Pytest-like metrics: G-Eval, hallucination, task completion, tool correctness, **plan adherence**, step efficiency; local NLP judges; **JevEval** | **meets** agent-quality checks | Actions: gate the factory on plan-adherence/tool-correctness; JevEval matches the apccs Jev style | **reuse code** |
| **plii05/llm-eval-flywheel** (`9918c75d6453`) | MIT | 2026-12-09 / 0 | Turns production failures into regression tests; compares candidates; **canary release gates**; SQLite/no deps; offline demo | **meets** the "failure → test → canary" loop | Actions: copy the release-gate shape; tiny and new, so pilot only | **toolbox** |
| **OpenHands SDK `critic/`** (`65b1889a874c`) | MIT | 2026-12-11 / 1,492 | Critic module beside the agent loop | **partial** — reference | Actions: wire the R13/R14 critic into the acceptance step | **reuse idea** |
| **ReviewDebtZero/rd0-jinx** (`e1f51625aa56`) | MIT | 2026-12-11 / 1 | Duplicate-PR warnings from a **small logistic model**; ranks true duplicate first **0.72**, top-5 **0.92**, +**7.3 pts**, false alarms **1.9%** vs 4.5–5.5% | **meets** a cheap pre-PR check | Actions: run before opening a PR; no API key | **reuse idea** |
| **langfuse/langfuse** (`9daae4bb4893`) | **NOASSERTION** (mixed, `ee/` licence) | 2026-12-11 / 38,510 | Tracing, evals, prompt management | **partial** — observe | Idea only; do not vendor | **idea only** |
| **Arize-ai/phoenix** (`ef549a81fbd0`) | **Elastic License 2.0** | 2026-12-11 / 12,630 | Observability/eval | **partial** | Not in the allowed licence list → idea only | **idea only** |

**The quality design (cheap, local, readable on a phone):**

- **Canary set (10–30 known answers):** one per skill the brain claims (route, retrieve, compact, refuse, ask an adult). Run nightly and before a release; store `pass^k`, not one sample. A drop is the trigger, not a hunch.
- **Spot checks:** sample 1 in N real runs; compare the cited record to the answer; log a mismatch.
- **Critic:** only on a **failed check** or a high-risk change (R13/R14). The critic must return a **plain verdict** the Owner can read: `PASS` / `FAIL + one line + evidence`.
- **Jev-style cheap gate:** a calibrated decision model for moderation/routing; the Jev paper (2612.07408, 2026-12-04) reports **~9 F1** over Llama Guard 4 on English harm and a two-model cascade **+1.8 F1** on prompt harm while routing **~1/5** of items. Ties to the existing Jev work.
- **Explanation, not just a verdict:** SteelYourHeart (2612.05531, 2026-12-03) shows verdict-only scoring **overstates** detection by **7.7–23.6 pp**, and **22 of 421** model-case pairs approved a patch they had just called exploitable. → Score the **explanation against a reference**, not the label.
- **One plain status card:** `GREEN / AMBER / RED` + three lines: last canary, last failed check, tokens/cost today. This is the Owner's phone view, not a dashboard.

**Complement or compete.** Complements R13 (#372, code critic) and R14 (#373, conversation critic): R16 supplies the **schedule, canaries and the single status**; R13/R14 supply the critic prompts. Complements R15's merge gate. Competes with nothing.

---

## R16-6 — Two children, each with their own profile

**What the Owner asked:** each child's own memory, settings, reading level, interests and limits, kept apart; one parent view over both; safe defaults; adaptation over time.

| Candidate | Licence | `pushed_at` / ★ | What it gives us | Fit | How it would work here | Decision |
|---|---|---|---|---|---|---|
| **famclaw/famclaw** (`8fc6d43e5435`) | **AGPL-3.0** | 2026-12-11 / 7 | Family gateway: per-account profile, age groups (`under_8`, `8_12`, `13_17`, `parent`), OPA policy allow/block/approve, parent notifications, **family-knowledge memory**, parent-only subagents, **Termux** on old Android | **meets** the whole profile shape | Idea only (AGPL). Copy: policy engine, age bands, approval workflow, parent-only tools, per-user knowledge | **idea only** |
| **MaisseneJradi/KidAI** (`d0e437fe2d2f`) | **No licence** | 2026-12-10 / 0 | Ages 6–14; five safety actions **ALLOW / REWRITE / REDIRECT / ASK_ADULT / BLOCK**; RL policy (LinUCB/DQN); RAG grounded in textbooks; parent PIN; encrypted birth date/needs; per-child profile | **meets** age adaptation + safety | Idea only. Copy: the five-action policy, age-adapted prompt, encrypted child fields, parent dashboard | **idea only** |
| **Flowerf19/another-brain** (`1ea17192b0e1`) | MIT | 2026-12-07 / 3 | `BRAIN_ID`/data-dir isolation; soft-forget; per-memory lifespan | **meets** data isolation | Phone: one DB + model cache per child; never a shared table | **reuse code** |
| **mem0ai/mem0** (`50d6f4435b39`) | Apache-2.0 | 2026-12-11 / 70,367 | `user_id` / `agent_id` / `run_id` scoping | **partial** | Actions: verify no query can omit the child filter; borrow the scope names | **toolbox** |
| **letta-ai/letta-code** (`52882987c7ee`) | Apache-2.0 | 2026-12-11 / 4,004 | Per-agent memory blocks + MemFS; agents can call subagents | **partial** | Actions: one agent per child with its own memory repo; not phone | **toolbox** |
| **memex-lab/memex** (`8249adb25696`) | **GPL-3.0** | 2026-12-10 / 874 | Local-first journal; multi-agent; long-term per-character memory; Drift/SQLite | **partial** | Idea only (GPL). Copy: local-first journal + character memory + background curation | **idea only** |
| **LucknowAI/loki_llm** (`d07cad3ad59c`) | MIT | 2026-12-09 / 8 | Flutter + llama.cpp: offline chat, doc Q&A, tool-calling agent, no telemetry | **meets** offline child app shell | Phone: a reference for a no-cloud child UI; young (8★) | **toolbox** |
| **reyamm/Wahaty**, **umarpazir11/pocketsage** | **No licence** | 2026 / 1, 14 | Child-safe Arabic assistant; offline PDF RAG | **partial** | Idea only | **idea only** |

**The profile design (isolation is the feature):**

- **One SQLite file and one memory folder per child** (`brain-<child>.sqlite3`, `~/.brain/<child>/`). `profile_id` is a **partition key** on every table; every query requires it. A missing key is an error, not a wildcard. A parent query uses an explicit `parent_view` that reads the **summary** tables, never the child's raw rows.
- **Profile fields:** `age_band`, `reading_level`, `interests[]`, `limits {daily_tokens, allowed_lanes, allowed_tools, merge: false}`, `safety_policy`, `parent_contact`, `approval_required[]`. Defaults are **local/free only, no merges, small budget, content filter on**.
- **Safe defaults:** the child can chat, retrieve, and run read-only tools; anything that writes, spends, installs or contacts the network asks a parent (the famclaw/KidAI idea, re-implemented). The brain never shows a paid lane to a child.
- **Adaptation over time:** use **utility-scored memory** (Leto) and a **persona memory** injected before each sub-task (AutoPersona, 2611.36908, 2026-11-27: separate **Workspace Memory** and **Persona Memory**, a PersonaAgent turns preferences into conditions). But add **memory control**: MemCtrl (2612.16892, 2026-12-10) shows users ask for specific things to be forgotten; support **incognito** and per-memory forget. A child's data must be deletable.
- **Parent view:** one read-only aggregate: per child — last active, canary status, tokens today, flags raised, approvals waiting. No raw chat.
- **Runtime controls beat prompt wording.** The principal-agent paper (2611.15515, 2026-11-11) found prompt-level incentive framing had **no detectable effect** (p = 0.62), while **runtime allocation** raised success on the hardest task family **0.60 → 1.00** (p = 0.008) at 4.8× cost. → Enforce limits in code (budget, lane, tool), not by asking the model nicely.
- **Age-appropriate grounding.** AgeSafer (2612.16555, 2026-12-01) argues for aligning interests with age regulation rather than only filtering high-risk items; KidAI's textbook RAG is the practical version. Use a **child-safe corpus** and cite it.

**Privacy and the public repo.** Child profiles, real names, interests and any personal data **never** go into this public repository (AGENTS.md rule 3). They live on the phone or an encrypted private vault. Only **anonymised** state cards/plans may be committed. This is a hard boundary, not a preference.

**Complement or compete.** Complements R12 (#371, the child interface): R12 designs **what the child sees**; R16 designs **what is kept and enforced**. Complements R15 (the factory): the child's build jobs use the same supervisor but a restricted lane. Competes with nothing.

---

## One design that works offline now at $0

**The "phone brain" (v1, this month):** plain Python on Termux + SQLite + Markdown, no service, no key.

| Layer | What runs | Where | Cost / tokens |
|---|---|---|---|
| **Store** | `brain-<child>.sqlite3` with FTS5 + `sqlite-vec`; `task_plan.md`, `findings.md`, `progress.md`, `handoff.md`, `rules.md` | Phone | $0 |
| **Embeddings** | `model2vec` static model (~30 MB) or `sqlite-lembed` GGUF | Phone CPU | $0 |
| **Gate** | model2vec + logistic classifier / `semantic-router` → chat / retrieve / build / supervise / ask-adult | Phone | **0 cloud tokens** |
| **Controller** | 0.3B–1.7B GGUF (MNN-Pocket-0.3B, Qwen3-1.7B) for classify/summarise/route; 4B only for ambiguity; **prompt ≤ 2K** inside the 4096 lane | Phone | $0 |
| **Context** | deterministic prune (last 6 tools verbatim, stale → 4K chars); compact at 70–80% with reasoning + consequences; **re-pin rules every turn**; searchable record; fold/unfold | Phone | $0 |
| **Supervisor** | one coordinator, 2–4 workers, context packs, acceptance checks, max 2 retries, stop on pass/budget/no-progress; ledger row per turn | Phone (small) / Actions (build) | $0 local; free lanes only on escalation |
| **Quality** | 10–30 canaries nightly; spot checks; critic on failure; `GREEN/AMBER/RED` card | Phone + Actions | $0 |
| **Profiles** | one DB + one memory folder per child; parent aggregate; safe defaults; runtime budgets | Phone | $0 |
| **Cloud** | OpenCode Zen free, NVIDIA, Groq, SambaNova — **only** when Tier 0–2 fails | Actions | Free tier |

**The loop, in one line.** Gate → retrieve cited rows → if a deterministic check answers, done; else local controller plans → if generation is needed, free lane → supervisor runs 2–4 workers with context packs → checks the agent did not write → write ledger + state card → prune at 70–80% → rotate from files when the phase ends → nightly canaries → status card.

**How it grows (without a rewrite):**

1. **Phone → laptop:** the same SQLite schema and files run on the Dell; only the model path changes (llama.cpp CPU/Vulkan).
2. **Laptop → Actions:** the same supervisor and ledger run headless; the factory (R15) uses the phone's state cards as input. Memory snapshots travel in a **private** encrypted vault, never this repo.
3. **Add vector scale:** switch `sqlite-vec` brute force to USearch/FAISS only when the archive outgrows it; keep the citation tuple identical.
4. **Add a second child:** new DB + new folder + new profile row; no code change.
5. **Add shared memory across the family:** a read-only `parent_view` and an opt-in `shared` table; child rows never join it by default.

---

## Recommended builder job

A short, buildable next job (research → a small prototype, **not** part of this PR):

1. **`phone/brain/` prototype (standard library + optional deps):**
   - `store.py`: SQLite schema (profiles, memories, plans, runs, canaries, citations) with `profile_id` required.
   - `embed.py`: model2vec encode + `sqlite-vec` insert/search (fall back to FTS5 if the extension is absent).
   - `gate.py`: deterministic checks + static-embedding classifier; a JSON route decision.
   - `compact.py`: deterministic prune + a pluggable summariser interface; `keep_first` and "reasons + consequences" preserved.
   - `supervise.py`: one coordinator, context pack, acceptance checks, max 2 retries, stop rules.
   - `status.py`: the `GREEN/AMBER/RED` card.
2. **Wire it to the existing apccs seams by name only:** `apccs2_context.py` (state card + context metrics), `apccs_prehandoff.py` (the automated gate/starter pack), `apccs_memory_bench.py` (run the same memory questions), `apccs2_router.py` + `plan/lane_profiles.json` (add the brain lane and per-child fields, owner-only models untouched).
3. **Measure, don't promise:** run a 20-task sweep at 4K/8K/16K, log `tokens_before/after`, canary pass rate, and re-orientation turns. Publish the real numbers in the next batch.

**Stop conditions for the job:** the prototype runs on Termux with no key; the schema isolates two profiles; the canary suite passes; the ledger shows a measured token delta; no secret, IP, real case file or child data is committed.

---

## Not picked, and why

- **No licence / unclear (idea only):** `XLIAaron/BABR`, `veyselalevcan/agent-supervisor-placement`, `MaisseneJradi/KidAI`, `reyamm/Wahaty`, `umarpazir11/pocketsage`. Never paste their code into this public repo.
- **GPL / AGPL (idea only):** `famclaw/famclaw` (AGPL), `memex-lab/memex` (GPL). Copy the design, not the code.
- **Not in the allowed licence list:** `Arize-ai/phoenix` (Elastic License 2.0), `langfuse/langfuse` (mixed/`ee/`).
- **Archived / reference:** `microsoft/autogen` (CC-BY-4.0, archived).
- **Ambiguous "noncommercial" wording:** `EthanReedLabs/sulde` (MIT LICENSE but the repo description says noncommercial) — idea only until cleared.
- **Too heavy for the phone now:** `Enderfga/claw-orchestrator` (Node 22), `boadij/pi-herdsman` (Pi/herdr), `getzep/graphiti` (Neo4j/FalkorDB), `mem0ai/mem0` (vector store + LLM), `langchain-ai/langgraph`/`crewAIInc/crewAI` (Python frameworks). Good on laptop/Actions later.
- **Old background only:** `lm-sys/RouteLLM` (last push 2024-08-10) — copy the threshold idea, not the code.
- **Cloud-only:** `anthropics/claude-code` (no repo licence; cloud model), `openai/codex` (cloud model), `OpenHands` (server/desktop). They are **comparisons**, not offline picks.

---

## Provenance and the ledger

- **Repos read or opened (commits at 2026-12-11):** Aether `1217dae32809` (README; `AutoCompaction.kt`, `ContextHygiene.kt`, `NineRouterManager.kt`), SmolChat `c604efed0815` (README), MNN `052fca7c26dc` (README), llama.cpp `441c2309d1ba`, MLC `ca6274826acd`, ExecuTorch `81b773db75df`, Ollama `1d3e7b7cc6b7`, sqlite-vec `04d28bd21773`, model2vec `29c4ca8153c4`, another-brain `1ea17192b0e1` (README), mind `4e9a41e94328` (README), mem0 `50d6f4435b39` (README; `mem0/memory`), Graphiti `d34b01a4c393` (README; `graphiti_core`), Zep `5e9f35d7c7dc` (README), Letta `8816d3a85168` (main is meta only; README says source moved), Letta Code `52882987c7ee` (README; memory tree), LangGraph `2014475dc14a` (README; checkpointer/prebuilt dirs), CrewAI `a9ede40f0bf3` (`process.py`, memory dir), AutoGen `8390985108cb`, OpenHands `7ff6819a0cb4`, OpenHands SDK `65b1889a874c` (`context/condenser/base.py`, `llm_summarizing_condenser.py`, `subagent/`), Claude Code `893f3ddb7d81` (public issue titles), Codex `eddf6d54f2ba`, RouteLLM `0b64fdafe049` (README), OpenAI Agents `2e9813914c7b`, planning-with-files `db30fd965914` (README), Context-Gateway `9f419beb0015` (README), working-memory `701cf8e74672`, Baton `c7213e1411b6`, Claw Orchestrator `9254820aa155` (README), Pi Herdsman `0c0e774f4fdb` (README), Sulde `4a8cf80f4f59` (README), Foreman `92d7f7971ca4`, promptfoo `e45f0f954e51` (README), DeepEval `945bf11d4de1` (README), Flywheel `9918c75d6453` (README), famclaw `8fc6d43e5435` (README), KidAI `d0e437fe2d2f` (README), Memex `8249adb25696` (README), loki_llm `d07cad3ad59c`, Jinx `e1f51625aa56`, BABR `1c7ff02def80`, WhoWins `4638423e017f`, supervisor-placement `43024f66470d`.
- **Free runs:** `sqlite-vec` 3-row KNN (rows 3 and 1, distance 0.0707); `model2vec` `potion-base-8M` (2 × 256-dim, norm 1.0); `ask_library.py` on five brain questions (no topic-9 cards).
- **Papers:** 2611.38421, 2611.39334, 2611.33005, 2612.05915, 2612.01681, 2612.09200, 2612.14381, 2612.02027, 2610.33201, 2612.00080, 2612.01448, 2612.02273, 2611.36908, 2611.15515, 2612.16892, 2612.05531, 2612.07624, 2612.07408, 2611.12311, 2612.16555. Quotes are from the abstract/card only.
- **Ledger:** every repo above is appended to `research/solutions/REPO_LEDGER_2026-12.csv` with batch `R16`, requirement ids `R16-1`…`R16-6`, licence, `pushed_at`, stars, decision, reason and API URL.

**Nothing was installed or run that needed a key or a payment. No secret, key, token, IP address, real case file or child data appears in this file.**

---

## Beyond what was asked

Useful 2026 tools that complement the brain (all API-checked 2026-12-11; licence/`pushed_at`/★ in the ledger):

| Tool | Licence | `pushed_at` / ★ | Why it complements us | Decision |
|---|---|---|---|---|
| **OthmanAdi/planning-with-files** | MIT | 2026-12-11 / 28,508 | The cleanest "plan on disk, re-injected every turn" skill, with an OpenCode plugin | **reuse code** |
| **aether-aiagent/aether** | MIT | 2026-11-27 / 54 | A phone-native agent with local models, 9Router, subagents and context hygiene | **reuse code** |
| **Flowerf19/another-brain** | MIT | 2026-12-07 / 3 | SQLite + FTS5 + vector + local embeddings in one process; soft-forget; per-brain id | **reuse code** |
| **Enderfga/claw-orchestrator** | MIT | 2026-12-11 / 658 | The strongest "checks the agent did not write" runner; use on Actions, not the phone | **toolbox** |
| **boadij/pi-herdsman** | Apache-2.0 | 2026-12-11 / 255 | Clear Chief/Manager/Lead/Agent authority + token/cost visibility | **toolbox** |
| **promptfoo** + **deepeval** | MIT / Apache-2.0 | 2026-12-11 | Canaries, red teaming, plan adherence, tool correctness, JevEval | **reuse code** |
| **ReviewDebtZero/rd0-jinx** | MIT | 2026-12-11 / 1 | A tiny, keyless duplicate-PR precheck that beats embeddings/LLM judges | **reuse idea** |
| **LucknowAI/loki_llm** | MIT | 2026-12-09 / 8 | A no-cloud Flutter + llama.cpp shell for a child's offline app | **toolbox** |
| **anishh15/WhoWins** | Apache-2.0 | 2026-10-27 / 2 | Ready-made instruction-conflict scenarios to prove the re-pin rule | **reuse idea** |
| **MNN-Pocket-0.3B** (alibaba/MNN) | Apache-2.0 | 2026-12-10 / 16,766 | A 300M, 32K-context, 173 MB on-device model — the tiny-controller candidate | **reuse code** |

---


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[aether-aiagent/aether](https://github.com/aether-aiagent/aether/commit/6f3d555285d3a64557ae51185fa0c31ae6d242fd) | last commit: 2026-12-14 | stable | MIT | Independent local prototype
[alibaba/MNN](https://github.com/alibaba/MNN/commit/65b14fd142563977f72bb140bede48f487a65877) | last commit: 2026-12-14 | stable | Apache-2.0 | Independent local prototype
[anishh15/WhoWins](https://github.com/anishh15/WhoWins/commit/4638423e017f6d018777ac315ba610af0731099b) | last commit: 2026-10-27 | alpha | Apache-2.0 | Independent local prototype
[anthropics/claude-code](https://github.com/anthropics/claude-code/commit/6bed66eec4443b6f9a10b2353724a0215890ee23) | last commit: 2026-12-15 | stable | none located | Independent local prototype
[Arize-ai/phoenix](https://github.com/Arize-ai/phoenix/commit/01ebcd4fefd7d4e9d0f42635144e00f49e2d85f7) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[asg017/sqlite-vec](https://github.com/asg017/sqlite-vec/commit/04d28bd21773981e2d266bbf6aa4efbd011eb4f6) | last commit: 2026-05-18 | stable | Apache-2.0 | Independent local prototype
[aurelio-labs/semantic-router](https://github.com/aurelio-labs/semantic-router/commit/ec0bc63c5e295babf3bed6b627098b25fb6ef0d5) | last commit: 2026-12-08 | stable | MIT | Independent local prototype
[big0lives/codex-task-pointer](https://github.com/big0lives/codex-task-pointer/commit/7d9ef12c81a789cd1cd52fcd311be6bc0c1eb0f5) | last commit: 2026-10-16 | alpha | MIT | Independent local prototype
[blader/baton](https://github.com/blader/baton/commit/c7213e1411b6fb1c9cc8d2d5fb8e7744319fb208) | last commit: 2026-06-14 | alpha | MIT | Independent local prototype
[boadij/pi-herdsman](https://github.com/boadij/pi-herdsman/commit/ca1adc221745b746f25279782868188359c30042) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[chroma-core/chroma](https://github.com/chroma-core/chroma/commit/de23e66316caa9edbc571427c9d9e617a8abf458) | last commit: 2026-11-28 | stable | Apache-2.0 | Independent local prototype
[Compresr-ai/Context-Gateway](https://github.com/Compresr-ai/Context-Gateway/commit/9f419beb0015a3c1094b1c567abd6aff196cb9ee) | last commit: 2026-06-15 | alpha | Apache-2.0 | Independent local prototype
[confident-ai/deepeval](https://github.com/confident-ai/deepeval/commit/aefa74102d0f865919349aff45f8bc67bf97c98b) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[crewAIInc/crewAI](https://github.com/crewAIInc/crewAI/commit/17a3510d6b7d180f4148200ae7d33549e695006f) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[Enderfga/claw-orchestrator](https://github.com/Enderfga/claw-orchestrator/commit/29267f64fd06f6bbb05229ace868134041276986) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[EthanReedLabs/sulde](https://github.com/EthanReedLabs/sulde/commit/4a8cf80f4f5953febf18f4b4452ffe36bc007418) | last commit: 2026-10-09 | alpha | MIT | Independent local prototype
[facebookresearch/faiss](https://github.com/facebookresearch/faiss/commit/c2d2811c9ef740490333a3f1532c6a13b9c770c2) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[famclaw/famclaw](https://github.com/famclaw/famclaw/commit/bad1dc89fe4e0193033243d221997f48369c0529) | last commit: 2026-12-15 | alpha | AGPL-3.0 | Independent local prototype
[Flowerf19/another-brain](https://github.com/Flowerf19/another-brain/commit/1ea17192b0e118bf5957b52eac4ea7d1a375c031) | last commit: 2026-10-27 | alpha | MIT | Independent local prototype
[GabrielMartinMoran/mind](https://github.com/GabrielMartinMoran/mind/commit/4e9a41e9432810269553e7a369d05d0bd1f36852) | last commit: 2026-10-27 | stable | MIT | Independent local prototype
[getzep/graphiti](https://github.com/getzep/graphiti/commit/7a8efd5b27a24be9f9e9201568b7d3a09a67a6bf) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[getzep/zep](https://github.com/getzep/zep/commit/5e9f35d7c7dcc7eb1d92f180d9296f39a8c64de8) | last commit: 2026-11-17 | stable | Apache-2.0 | Independent local prototype
[ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp/commit/08c00f2becc85024ef5cb4d705e402bf9a65b0a0) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[langchain-ai/langgraph](https://github.com/langchain-ai/langgraph/commit/e9711e6a0177877dde3ba2dfa08dbba69f678a7e) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[langfuse/langfuse](https://github.com/langfuse/langfuse/commit/b113ad6592ede65ae8b206669edac98e7907db3f) | last commit: 2026-12-15 | stable | NOASSERTION | Independent local prototype
[letta-ai/letta](https://github.com/letta-ai/letta/commit/8816d3a8516893bfdc0fa14bfb1235226012e295) | last commit: 2026-10-18 | stable | Apache-2.0 | Independent local prototype
[letta-ai/letta-code](https://github.com/letta-ai/letta-code/commit/c6a522a6e4010e93682062339795614bb77f75f9) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[lm-sys/RouteLLM](https://github.com/lm-sys/RouteLLM/commit/0b64fdafe049e596a3f5657c219329f24af24198) | last commit: 2024-08-10 | alpha | Apache-2.0 | Independent local prototype
[LucknowAI/loki_llm](https://github.com/LucknowAI/loki_llm/commit/5f135c45fe8e64ffbe0b6b32cf60edbc2e53b04a) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[MaisseneJradi/KidAI](https://github.com/MaisseneJradi/KidAI/commit/d0e437fe2d2f46da4954eef9ae247628086b3caf) | last commit: 2026-12-10 | alpha | none located | Independent local prototype
[mem0ai/mem0](https://github.com/mem0ai/mem0/commit/50d6f4435b39a94fcc410fc25b45e237849d3bc5) | last commit: 2026-12-08 | stable | Apache-2.0 | Independent local prototype
[memex-lab/memex](https://github.com/memex-lab/memex/commit/8249adb25696c9fcc8c5b60d01d4f564d05b80f5) | last commit: 2026-12-10 | stable | GPL-3.0 | Independent local prototype
[microsoft/autogen](https://github.com/microsoft/autogen/commit/8390985108cb1e3881f5f7297765758d8ad2540c) | last commit: 2026-11-12 | abandoned | CC-BY-4.0 | Independent local prototype
[MinishLab/model2vec](https://github.com/MinishLab/model2vec/commit/aeb7b0c23bf19a99954c115c1e5e54b07869cfec) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[mlc-ai/mlc-llm](https://github.com/mlc-ai/mlc-llm/commit/f84d991c7da97a210af740e670f451b01662f5e1) | last commit: 2026-12-12 | stable | Apache-2.0 | Independent local prototype
[neuml/txtai](https://github.com/neuml/txtai/commit/a5028668ff81ca2b568ed0cd6fc3c402bab2b054) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[ollama/ollama](https://github.com/ollama/ollama/commit/dcf10c03d909ec6efcd2fd3bfd5b97539d6bbbec) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[openai/codex](https://github.com/openai/codex/commit/709e721fb1c718dc7c5d126693015fa08b3497b7) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[openai/openai-agents-python](https://github.com/openai/openai-agents-python/commit/856612f2e23919237bc4514acbc9f072d5134c07) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[OpenHands/OpenHands](https://github.com/OpenHands/OpenHands/commit/484c5984b6c58ddf3ba132a4c525bb4356ebcbe0) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[OpenHands/software-agent-sdk](https://github.com/OpenHands/software-agent-sdk/commit/9df2299e7174e7cd527bfb5e42c96ee18d3a0584) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[OthmanAdi/planning-with-files](https://github.com/OthmanAdi/planning-with-files/commit/15109ceb006076635ef57e136848e822b07661b7) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[plii05/llm-eval-flywheel](https://github.com/plii05/llm-eval-flywheel/commit/bdabbc6c8baa348a6a1c0bd0b3f264a7ce64a810) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[promptfoo/promptfoo](https://github.com/promptfoo/promptfoo/commit/fe106340735f72245690793f6125a087002f72d2) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[pytorch/executorch](https://github.com/pytorch/executorch/commit/5c1e0df609ffae5c6373f5fbbebb28de1ddb6efd) | last commit: 2024-08-02 | alpha | NOASSERTION | Independent local prototype
[qdrant/fastembed](https://github.com/qdrant/fastembed/commit/f4cf05edae68311f28cbc279ae5dad5384791112) | last commit: 2026-12-14 | stable | Apache-2.0 | Independent local prototype
[qdrant/qdrant](https://github.com/qdrant/qdrant/commit/f3b7a4fba9f7876d436d11018c106e1f2f14e926) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[quickwit-oss/tantivy](https://github.com/quickwit-oss/tantivy/commit/ce201d5ed094d9fc220d872f3ee48f28a77839e3) | last commit: 2026-12-11 | stable | MIT | Independent local prototype
[ReviewDebtZero/rd0-jinx](https://github.com/ReviewDebtZero/rd0-jinx/commit/e1f51625aa56a8a52f65f8835c51c783b7e7bf60) | last commit: 2026-12-05 | alpha | MIT | Independent local prototype
[reyamm/Wahaty](https://github.com/reyamm/Wahaty/commit/b8399e3289da0cab37885a6a5d5a4068ccd3b431) | last commit: 2026-05-19 | alpha | none located | Independent local prototype
[sdwolf4103/opencode-working-memory](https://github.com/sdwolf4103/opencode-working-memory/commit/701cf8e74672ca62f14c77a89686ae0a25a4c808) | last commit: 2026-10-23 | stable | MIT | Independent local prototype
[shubham0204/SmolChat-Android](https://github.com/shubham0204/SmolChat-Android/commit/76b947b302a1a6334a69002cc46a5efb6a2949d1) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[umarpazir11/pocketsage](https://github.com/umarpazir11/pocketsage/commit/85cf43229ba980f98426894e9b66f3e676a41924) | last commit: 2026-05-08 | alpha | none located | Independent local prototype
[unum-cloud/USearch](https://github.com/unum-cloud/USearch/commit/6c0fe56fa225ff597a12fec719bb23ffec2643bf) | last commit: 2026-12-12 | stable | Apache-2.0 | Independent local prototype
[veyselalevcan/agent-supervisor-placement](https://github.com/veyselalevcan/agent-supervisor-placement/commit/43024f66470dd38cf18609287938148fb6977d96) | last commit: 2026-12-03 | alpha | none located | Independent local prototype
[VisionForge-OU/foreman](https://github.com/VisionForge-OU/foreman/commit/92d7f7971ca40442f95d552e167d214939a0390d) | last commit: 2026-06-24 | alpha | NOASSERTION | Independent local prototype
[vllm-project/semantic-router](https://github.com/vllm-project/semantic-router/commit/3eb53ac228a6288cd82fad3348b45152189aa015) | last commit: 2026-12-15 | stable | Apache-2.0 | Independent local prototype
[XLIAaron/BABR](https://github.com/XLIAaron/BABR/commit/1c7ff02def802ce74f07509484dc3b88def1a048) | last commit: 2026-12-02 | alpha | none located | Independent local prototype

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this research. When you want the prototype, the one decision to make is which lane the child profiles may use by default (local-only, or local plus the free cloud lanes). Until then, nothing here changes a product.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Dispatch a local task offline

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
aether-aiagent/aether | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
alibaba/MNN | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mlc-ai/mlc-llm | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
pytorch/executorch | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
shubham0204/SmolChat-Android | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
XLIAaron/BABR | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ggml-org/llama.cpp | R16-1;R16-3 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ollama/ollama | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
aurelio-labs/semantic-router | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
vllm-project/semantic-router | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
lm-sys/RouteLLM | R16-1 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Retrieve the current project note

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
asg017/sqlite-vec | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
MinishLab/model2vec | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Flowerf19/another-brain | R16-2;R16-6 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
GabrielMartinMoran/mind | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
mem0ai/mem0 | R16-2;R16-6 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
getzep/graphiti | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
getzep/zep | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
qdrant/fastembed | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
neuml/txtai | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
unum-cloud/USearch | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
facebookresearch/faiss | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
chroma-core/chroma | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
qdrant/qdrant | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
quickwit-oss/tantivy | R16-2 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Retain a rule after compaction

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
OpenHands/software-agent-sdk | R16-3;R16-4;R16-5 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
sdwolf4103/opencode-working-memory | R16-3 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
blader/baton | R16-3 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
anishh15/WhoWins | R16-3 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
OthmanAdi/planning-with-files | R16-3 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Compresr-ai/Context-Gateway | R16-3 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
big0lives/codex-task-pointer | R16-3 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recover a stalled worker

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
Enderfga/claw-orchestrator | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
boadij/pi-herdsman | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
langchain-ai/langgraph | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
crewAIInc/crewAI | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
openai/openai-agents-python | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
EthanReedLabs/sulde | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
VisionForge-OU/foreman | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
letta-ai/letta-code | R16-4;R16-6 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
anthropics/claude-code | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
letta-ai/letta | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
veyselalevcan/agent-supervisor-placement | R16-4 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Detect a known bad result

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
plii05/llm-eval-flywheel | R16-5 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
ReviewDebtZero/rd0-jinx | R16-5 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
langfuse/langfuse | R16-5 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
Arize-ai/phoenix | R16-5 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
promptfoo/promptfoo | R16-5 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
confident-ai/deepeval | R16-5 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Isolate two child profiles

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
MaisseneJradi/KidAI | R16-6 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
memex-lab/memex | R16-6 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
LucknowAI/loki_llm | R16-6 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
umarpazir11/pocketsage | R16-6 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
reyamm/Wahaty | R16-6 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
famclaw/famclaw | R16-6 | Chat can propose steps from pasted text but cannot enforce profile isolation. | More correct completions | Cross-profile leaks | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
