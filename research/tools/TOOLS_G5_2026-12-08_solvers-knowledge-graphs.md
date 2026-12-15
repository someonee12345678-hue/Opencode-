# TOOLS G5 (8 Dec list): Logic solvers, knowledge graphs and planning with LLMs

Checked 2026-12-12. Every link opened firsthand that day unless marked otherwise.
Directory links are marked per the 9 Dec note in issue #255 and not judged from the page.
Price, terms and difficulty are flagged, never used as a rejection reason.
No repo code was run.

## Summary

| Link | What it is | Verdict | Where it plugs in |
|---|---|---|---|
| https://github.com/Z3Prover/z3 | Microsoft Research SMT theorem prover, Python/WASM bindings | **win** | UCLRCDE step 7 verify + tier rules; APCCS cost-cap/queue constraint checks |
| https://github.com/potassco/clingo | Answer Set Programming grounder/solver | **toolbox** | APCCS job/swarm assignment; UCLRCDE keep/drop rules with exceptions |
| https://github.com/neo4j | Neo4j GitHub org | directory → inventory #278 | — |
| https://github.com/stardog-union | Stardog GitHub org | directory → inventory #278 | — |
| https://github.com/topics/prolog | GitHub topic page (2,720 repos shown) | directory → inventory #278 | — |
| https://github.com/wolframlanguagefan/wolfram-engine-desktop-linux | Docker wrapper for free Wolfram Engine | **loser** | No unique job; Z3/clingo cover symbolic checking free |
| https://github.com/sqzhang-lazy/D-PoT | Dynamic Planning of Thoughts for GUI agents (EMNLP 2024) | **toolbox** | APCCS phone runner / browser work; UCLRCDE step 3 link tapping |
| https://github.com/itl-ed/llm-dp | LLM + PDDL classical planner (LLM-DP) | **toolbox** | Verified plan before APCCS dispatch; UCLRCDE step 2 search plan |

## 1. Z3 — win (confidence: high)

- **What:** SMT/theorem prover. Quote (read 2026-12-12): "Z3 is a theorem prover from Microsoft Research" (7 words).
- **Real job:** Encode rules that must never be violated and let a solver prove
  satisfiable/unsatisfiable, instead of asking an LLM. UCLRCDE step 7 (verify) and
  tier certification: e.g. "answer cites only kept quotes", "tier X requires sources
  A+B". APCCS: child-panel cost caps, queue scheduling and tier-switching constraints
  checked deterministically before dispatch.
- **Runs where:** `pip install z3-solver` per README; also WebAssembly/TypeScript
  (`z3-solver` on npm), so GitHub Actions, a free server, or in-browser on the phone
  panel are all plausible. Pre-built binaries offered.
- **Licence:** MIT, stated in README ("It is licensed under the MIT license").
- **Stability:** 13,104 stars, 1,754 forks, 66 releases, 23,682 commits (page read
  2026-12-12). Mature, actively maintained.
- **Adds:** A non-LLM, proof-producing checker — nothing in the current pipeline
  does formal constraint verification; the step-7 critic is another LLM.
- **Complements/competes:** Complements the different-company critic (step 7) and
  second-bot review (PR #228): solver checks the formal part, LLM checks meaning.
  Competes with clingo/Prolog below for the same "rules engine" slot — pick Z3 first
  for arithmetic/date/cost constraints.

## 2. clingo (Potassco) — toolbox (confidence: medium-high)

- **What:** Answer Set Programming solver. Quote (2026-12-12): "A grounder and solver
  for logic programs" (7 words); README: ASP describes "combinatorial problems as
  logic programs" and clingo "computes answer sets".
- **Real job:** Combinatorial assignment with defaults and exceptions — APCCS swarm/
  job-queue allocation (which bot, which tier, cost cap), and UCLRCDE step 4 keep/drop
  where legal rules have exceptions ("keep unless superseded, unless…"). ASP's
  negation-as-failure fits defeasible legal rules better than Z3.
- **Runs where:** Binary/source releases linked from README; Python library present
  in repo (`libpyclingo`); an online version is linked. GitHub Actions/free server
  fine; phone unlikely, copy-the-idea = rule files are plain text.
- **Licence:** MIT (repo details and README, read 2026-12-12).
- **Stability:** 874 stars, 108 forks, 21 releases, 2,074 commits. Established
  academic project (Potassco).
- **Adds:** Default/exception reasoning Z3 does awkwardly. Kept toolbox, not win,
  only because Z3 covers the first pilot; promote if keep/drop rules get exception-heavy.
- **Complements/competes:** Competes with Z3 and the Prolog directory (#278) for the
  rules slot; complements LLM-DP (planning) below.

## 3. neo4j org — directory → inventory #278

Opened 2026-12-12. Org page; pinned repos include the graph database ("Graphs for
Everyone"), graph-data-science, drivers, and `neo4j-graphrag-python` (1,349 stars,
updated Dec 12, 2026 on the page). Not judged here per the directory note; entries
are inventoried/scored in #278. Knowledge-graph/GraphRAG relevance to UCLRCDE
(citation graph between cases/statutes) should be judged from that inventory.

## 4. stardog-union org — directory → inventory #278

Opened 2026-12-12. Org page; pinned items include JS framework, Python bindings
("Python bindings for the Stardog Knowledge Graph platform", 6 words), an MCP server
for Stardog Cloud, and LangChain integration. Not judged here per the directory
note; see #278. Flag for that pass: platform itself appears cloud/commercial from
the org page wording — free path would need checking there, not assumed here.

## 5. prolog topic — directory → inventory #278

Opened 2026-12-12. Topic page: "Here are 2,720 public repositories matching this
topic" (9 words). Entries shown include SWI-Prolog, Logica (logic programming
compiling to SQL), Tau Prolog (JS), ProbLog. Not judged here per the directory
note; see #278. Note for that pass: a JS Prolog (Tau) is the phone-friendly angle,
and Logica-to-SQL overlaps the clingo/Z3 rules slot.

## 6. wolfram-engine-desktop-linux — loser (confidence: high)

- **What:** A Dockerfile + instructions to run the "Free Wolfram Engine for
  Developers" in Docker. Quote (2026-12-12): "available for non-production software
  development" (5 words, Wolfram licence note quoted in README).
- **Real job:** None unique. Symbolic maths/logic checking is already covered by
  Z3 (win above) and clingo, without an account.
- **Runs where:** Docker on a server; activation needs a Wolfram ID email+password
  entered into the container (README TLDR) — a credential-handling step APCCS hard
  limits exclude, and it will not run on the phone or sensibly in Actions.
- **Licence/terms (flagged, not the rejection reason):** Wrapper repo is Unlicense;
  the engine binary is Wolfram-licensed, free tier non-production only. Free path:
  Z3/clingo (MIT) for the same job.
- **Stability:** 4 stars, 2 forks, 1 commit, created 2021-01-28, no releases —
  a stale one-shot wrapper (README example shows Wolfram Language 12.2.0, 2021).
- **Adds:** Nothing over Z3/clingo for UCLRCDE/APCCS.
- **Complements/competes:** Competes with Z3 and loses on licence, activation and
  maintenance. Loser because no unique job + stale wrapper, not because of price.

## 7. D-PoT — toolbox (confidence: medium)

- **What:** Research code for "Dynamic Planning for LLM-based Graphical User
  Interface Automation" (Findings of EMNLP 2024). Quote (2026-12-12): "Plan for the
  screen in front of you" (7 words). Each turn it revises the plan from screenshot,
  screen description, goal and execution history, then predicts the next action —
  two model calls per step.
- **Real job:** The idea, not the code: APCCS phone runner / browser tasks and
  UCLRCDE step 3 (tap links in A2AJ) both fail when a fixed plan meets a changed
  screen. Replan-every-turn with explicit execution history is directly copyable
  into the runner's prompt loop. Reported paper result: 46.47 vs 34.66 overall
  action-matching vs GPT-4V zero-shot (README table; paper numbers, not rerun here).
- **Runs where:** Needs a vision model API (README uses `gpt-4-vision-preview`,
  user-supplied credentials) plus AITW data prep; no pinned lockfile. Cost flag:
  two calls/step doubles vision spend — solution: replan only on screen-change or
  failure, act from cached plan otherwise. Copy-the-idea needs no code.
- **Licence:** No licence shown in repo details/README as read 2026-12-12 —
  NOT CHECKED; treat as borrow-the-idea only until verified.
- **Stability:** 6 stars, 1 fork, 4 commits, created 2024-06-09, no releases.
  Paper artefact, alpha as software.
- **Adds:** A tested replanning loop shape; current APCCS/UCLRCDE browsing has no
  named equivalent.
- **Complements/competes:** Complements the phone runner and step-3 tapping;
  competes with plain ReAct prompting (its own baseline) and with LLM-DP below
  (reactive replanning vs verified upfront plan — they can stack).

## 8. llm-dp (LLM Dynamic Planner) — toolbox (confidence: medium)

- **What:** Combines an LLM with PDDL classical planners for embodied tasks
  (ALFWorld). Quote (2026-12-12): "Combining LLM with PDDL Planners" (5 words).
  Config shows planner solvers `bfs_f`/`ff`, `top_n` plans, planner timeout.
- **Real job:** The pattern: LLM drafts a formal plan, a classical planner verifies
  it is executable before anything runs. Copy into APCCS dispatch (plan of
  issue→branch→PR→review steps verified against preconditions) and UCLRCDE step 2
  (search plan checked for coverage constraints before searching).
- **Runs where:** Python + Docker image for the LAPKT planner; needs an OpenAI API
  key per README config (cost flag — free path: swap in any already-available model
  lane; the planner itself is local/free). Actions/free server fine.
- **Licence:** MIT (repo details, read 2026-12-12).
- **Stability:** 50 stars, 6 forks, 36 commits, created 2023-05-02, no releases.
  Research code, alpha; default model in config is an old GPT-3.5 snapshot.
- **Adds:** Plan verification, distinct from Z3 constraint checking and from
  D-PoT's reactive replanning.
- **Complements/competes:** Complements Z3/clingo (planning vs solving) and D-PoT
  (verified plan, then replan on surprise); competes with unaided LLM planning in
  the current swarm work (PR #227).

## Toolbox concepts from G5 (for the summary file)

- Formal constraint checking with Z3 (win) before dispatch/answering.
- ASP default/exception rules (clingo) for keep/drop and assignment.
- Replan-every-turn GUI loop with execution history (D-PoT idea).
- LLM-drafts, classical-planner-verifies (LLM-DP/PDDL pattern).
- Knowledge-graph entries (Neo4j, Stardog, Prolog) deferred to inventory #278.
