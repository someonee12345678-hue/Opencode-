# T3 tool test: token cutting, running agents and local models, reasoning engines

Issue: someonee12345678-hue/Opencode- #492. Checked 2026-12-12.
Companion data: `T3_TOOLTEST_AGENTS_2026-12.csv` (one row per tool, 155 rows).

## Honest scope first

- **111 of 155 tools opened firsthand** on github.com on 2026-12-12.
- **44 NOT CHECKED**: `browser.open` returned HTTP 429 (rate limit) or an access
  failure for those repos; they were not retried in this run and nothing about
  them is guessed. Their CSV rows say NOT CHECKED with the reason. This includes
  `ollama/ollama` and `sgl-project/sglang`, so this report makes **no checked
  claim** about either in this run.
- **0 tools installed or run, 0 measured.** Third-party code was not executed in
  this run, so every row's installed/measured fields say so plainly. All token
  savings below are the repos' own claims, not Muse measurements.
- Verdicts among the 155 rows: 8 use, 84 borrow idea, 63 skip (44 of the skips
  are the NOT CHECKED rows, pending a recheck pass).
- This bundle is therefore **partly done**: it needs a recheck pass for the 44
  and an install/measure pass for the picks before it can be called finished.

## The compiled picture, macro to micro

### Main pick for this area

**hung12ct/culi** (MIT, checked 2026-12-12) — token-budgeted relevant-card
injection (about 300 tokens per prompt claimed), zero model calls in the prompt
path, fail-open hooks, MCP pull for depth, an explicit Windows zip, and Ollama
embeddings optional. It is the closest direct fit for a controller that must
keep Copilot and local Qwen prompts small.

Against plain chatbots: ChatGPT/Gemini/Claude cannot inject a fixed token budget
of local cards into another bot's prompt with no model call; culi's value is
exactly that deterministic, model-free context rationing.

### What complements it (the token-cutting stack)

- **nagendra-kon/repodigest** (3/3, MIT) — local AST + call-graph + BM25 context
  packer, token budgeting, signature-only stubs, skip-never-truncate packing.
  Cuts code context before either lane sees it. Caveat: 10 commits, test badge
  is a local snapshot, no CI seen.
- **tigreau/catclip** (MIT, native Windows) — paths/metadata-first selection,
  smallest enclosing unit snippets, token-cost preview, all-or-nothing unpack.
- **omnirogue/omniseek** (3/3, Apache-2.0) — deterministic no-model default,
  citation verifier with grounding score that drops hallucinated file:line
  claims, `OPENAI_BASE_URL` accepts OpenAI-compatible/local servers, MCP + CLI.
  The verification gate before Copilot spends tokens.
- **9pings/notjev** (Apache-2.0, Windows binaries) — 1-token closed-choice
  decision with margin and abstention over any OpenAI-compatible logprobs
  endpoint including Ollama; escalate only thin-margin cases.
- **thesyedyahya/llev** (Apache-2.0) — self-hosted llama.cpp classifier
  (Qwen/Gemma GGUF), small-to-big cascade, decisions in code; README benchmark
  table (56 cases) is author-reported, not independently verified.
- **hemipaska-maker/bricks-ai** (MIT, Windows setup, Ollama/OpenAI via LiteLLM,
  MCP) — compose once with a local model, AST-whitelist validation, cached
  blueprint costs 0 tokens on repeats.
- **tang-vu/airules** (MIT) — one `.airules.yml` generates/syncs rules for 16+
  tools including `.github/copilot-instructions.md` and `.qwenrules`, keeping
  Copilot and local-Qwen instructions identical at zero token cost.

### What competes, and which to choose

- Context packers compete: repodigest vs catclip vs prompt-tower
  (backnotprop/prompt-tower, **AGPL-3.0 flagged**). Choose repodigest for code,
  catclip for files on Windows; borrow prompt-tower ideas only.
- Cheap routers compete: notjev (1-token logprobs choice) vs llev (classifier
  cascade). Choose notjev where logprobs are available (Ollama), llev where a
  standalone GGUF classifier is easier.
- Workflow compilers compete: enestanerr/Amber (3/3, Apache-2.0, Claude-only as
  read, 5.9–12.9x fewer tokens claimed on synthetic mocks) vs bricks-ai.
  Borrow Amber's compile pattern; bricks-ai fits the Windows/Ollama setup now.
- Agent harnesses compete: GobbyAI/gobby (3/3, Apache-2.0 per README, local
  daemon under Claude Code/Codex/Gemini/Qwen, self-reported 30–40K tokens per
  session saved) vs aotol/AI_AUTOMATION (MIT, Node+Ollama, cached workflow
  templates skip the planning call). Borrow both patterns; neither adopted
  whole in this run.

### Ideas to borrow from the rest (selection)

- adrianwedd/rlm-mcp (3/3, MIT): long prompt as external environment, BM25,
  span provenance, budget caps.
- axiom-llc/axiom-apex (3/3, MIT): SQLite effect ledger, SHA-bound plans,
  `FAILED_UNKNOWN` blocks unsafe recovery, reuse `SUCCEEDED` results free.
- Git-Kapish/Scout (3/3, MIT): five-dimension per-run budget ledger with
  admission control; citations validated verbatim against fetched text.
- arponbiswasanik/state-compiler (MIT): deterministic typed state machine,
  exact token check forcing a CONTEXT_LIMIT route, anti-loop cap.
- spotrunner1/agent-dialectic-resolver (CC0): deterministic adjudication over
  typed evidence instead of token-hungry LLM-judge loops.
- daradija/logitration (3/3, **BSL 1.1 source-available, becomes AGPL-3.0**):
  borrow the idea only, do not adopt under those terms without a ruling.

### Licence flags (flagged, never a rejection reason)

GPL/AGPL examples checked: ahmed-khalil-hafsi/P2CLPFD (GPL-3.0),
backnotprop/prompt-tower (AGPL-3.0), CodeTonight-SA/inception (AGPL-3.0-only),
archestra-ai/archestra (AGPL-3.0/Enterprise open-core). Source-available:
daradija/logitration (BSL 1.1), qazaq-ai/adam (BUSL-1.1),
ronininc/kingmaker (PolyForm Noncommercial), antconsales/antonio-evo (BSL-1.1),
abhayjnayakk/synthcode-pro (paid commercial). No licence found on page for
several (named per-row in the CSV): borrow ideas, copy no code. Free path in
every case: reimplement the pattern in own plain code, which is also the
standing preference.

### Dependencies and branches

- The stack above depends on an OpenAI-compatible local endpoint (Ollama) and
  MCP; both are adapter routes, not lock-in, matching the widened interface
  scope (n8n/Hermes are examples only).
- Next branch 1: recheck the 44 NOT CHECKED rows when the GitHub rate limit
  clears, starting with ollama/ollama and sgl-project/sglang.
- Next branch 2: install/measure pass for the 8 use picks in an isolated
  environment with made-up data, recording commands and timings.
- ChatGPT critique (#497) can check every row: each CSV row carries the exact
  URL opened and the 2026-12-12 checked date.

## Tokens

Estimated Muse tokens for this run (coordinator + 8 chunk checkers, rough
estimate): about 1,200,000. Running Muse research estimate and the stated
programme total (18,500,000, Opencode- PR #439, 2026-12-12) are recorded in the
research state file; neither is near Micah's 200,000,000 stop. Permission
prompts: GitHub writes only (claim label, branch, files, draft PR, reply,
blocked label); reading github.com needed no approval prompts in this run.
