# T4 tool test: Monitoring, evals, guardrails and safety — 2026-12-12

Issue: Opencode- #493 (96 tools: 18 rated 3/3, 78 rated 2/3). Checked 2026-12-12.
Companion file: `T4_TOOLTEST_SAFETY_2026-12.csv` (one row per tool, 96 rows).

## Honest limits first (GRAY, not PASS)

- **57 of 96 repos opened firsthand** on github.com on 2026-12-12.
- **39 NOT CHECKED**: `browser.open` returned HTTP 429 rate-limit for those repos in this run; they were not retried. Their CSV rows say NOT CHECKED with the reason and verdict `skip` meaning "skip for now, recheck later" — not a judgement on the tool. Notably **langfuse/langfuse** and **langwatch/langwatch** (both 3/3) are in the NOT CHECKED set, so the observability-platform comparison is incomplete.
- **0 installed, 0 measured.** No third-party code was installed or run in this run, so every `installed` cell is "not tried" and every `measured` cell is NOT CHECKED. The issue asked for installs of the 3/3 tools; that part still needs a separate install/measure pass.
- GitHub pages as fetched showed commit counts, releases, stars and created dates, but not last-commit dates, so `alive` records those counts and says the last-commit date was not shown. Licence is from the repo page/README as shown; where no licence was visible it is flagged in the CSV.
- Tokens: estimated about 600,000 for this bundle (coordinator + 8 chunk checkers, rough estimate). Running Muse research estimate about 9,825,000; largest stated programme total found is 18,500,000 (Opencode- PR #439 body, 2026-12-12). Well under Micah's 200,000,000 stop.

## The compiled picture, macro to micro

The question: which tools watch every bot run, catch drops in quality, enforce rules outside the model, and keep keys/secrets away from the bots — for a controller whose main lane is GitHub Copilot, backup is local Qwen4 through Ollama on a Windows laptop, with one swappable adapter layer (automation engines such as n8n, agent frameworks such as Hermes, MCP and other tool protocols, APIs/webhooks, app surfaces, local runtimes — examples only).

Four layers came out of the 57 checked repos:

### 1. Enforce outside the model (the gate layer) — strongest area

This is where the checked 3/3 tools are best, and it is the layer a plain chatbot cannot give you: a deterministic permit/deny decision before a tool call runs.

- **faramesh/faramesh-core** (Apache-2.0) — local daemon, permit/defer/deny per tool call, declarative policy with rate/budget limits, hash-chained decision log; MCP/HTTP proxy/SDK routes. Borrow-idea verdict only because nothing was installed.
- **Chimera-Protocol/csl-core** (Apache-2.0, 134 commits, 15 releases) — discovers agents and their reach/escalation graph before policy, proof checks, "unmapped tool is denied".
- **PredicateSystems/predicate-secure** (MIT OR Apache-2.0) — YAML default-deny policy, fail-closed strict mode, verification predicates, WORM audit receipts; sidecar binaries macOS/Linux only, so Windows needs the laptop/WSL route.
- **madkatomega-sys/aegis-local** (Apache-2.0) — Windows 11 verified, OpenAI-compatible router, out-of-process MCP firewall with taint/quarantine, approval holds, loop breakers; alpha and Docker/GPU heavy.
- **gensecaihq/mcpscc** (Apache-2.0, verdict use) — audits the adapter surface itself: maps MCP/skills/memory into graded exposure paths, toxic-flow scan, lock/verify drift, policy-as-code SARIF gate, local-only. The only checked tool that watches the connectors rather than the model.

Ideas to copy even if none is adopted: default-deny for unmapped tools; permit/defer/deny (defer = ask Micah, not just yes/no); hash-chained decision log; taint tracking so untrusted page text cannot become an instruction; approval holds outside the model.

### 2. Watch and score every run (the eval layer)

- **tjromack/spancheck** (MIT, verdict use) — deterministic citation provenance and support, abstention correctness, groundedness, cost/latency, offline rescore, versioned audit log, CI gate. Small and checkable; best fit for "catch drops in quality" without another model judging.
- **constructorfabric/reference-audit** (Apache-2.0) — deterministic-first citation verification, optional LLM through any OpenAI-compatible endpoint, `--no-llm` mode; four verdicts with UNABLE TO VERIFY kept separate from hallucination, failures never cached.
- **future-agi/future-agi** — trace–eval–simulate loop, Windows installer shown, heavy Docker, enterprise licence terms NOT CHECKED.
- **vllm-project/guidellm** (Apache-2.0, verdict use) — the mature measurement tool in the list (1,484 commits, 21 releases): SLO-aware benchmarking (TTFT/ITL, load profiles) against any OpenAI-compatible endpoint. This is how the Ollama/Qwen lane gets measured honestly; Linux/macOS per README, so container/WSL on Windows.
- NOT CHECKED here: langfuse and langwatch — the two obvious tracing platforms. Recheck them before choosing this layer; spancheck + guidellm cover scoring and speed, but not full trace storage.

### 3. Cheap local judgement (the decision layer)

A cluster of small local models that answer yes/no/choice/score with calibrated probabilities, so routine gating does not burn Copilot/Claude tokens:

- **feder-cr/jev** (MIT, verdict use, Windows binary), **alanhuangyoo/OpenJev** (Apache-2.0, verdict use), **allebee/jevk5** (Apache-2.0, verdict use), **pawanptu/dev-decide** (MIT, verdict use; typed choose/score/verify, confidence gates, MCP/HTTP/CLI), **rupeshpoojary9/poorjev** (MIT, verdict use; calibrated confidence + conformal abstention, honest benchmarks including a loss).
- Caveat: several serve `/v1/systemone`, not an OpenAI-compatible chat endpoint, so the adapter layer needs a small decision-route type, not just chat. None was installed or measured here; their benchmark numbers are README claims.

### 4. Rules that stay true (the rulebook layer)

- **anefzaoui/ai-rulebook** (CC-BY-4.0) — every miss becomes a rule; builder is never the judge. Cheapest borrow in the bundle and matches Micah's RULEBOOK already.
- **danielcinome/rulix** (MIT) — one source of rules synced to each tool's format, zero-LLM validation, token budgets.
- **compiled-ai-labs/semgrep-rule-compiler** (Apache-2.0) — compile prose rules into deterministic checks, written only if they flag the bad fixture and pass the good one; UNEXPRESSIBLE instead of forcing a rule. Anthropic-locked.
- **heaprip/agent-rule-corpus** — honest proof-of-concept (only 1/21 and 1/52 norms expressible); borrow the three-valued verdict, not the engine.
- **rendermani/PR-Distiller** — mine PR reviews into deduplicated rules via MCP, redaction before any LLM sees text; BSL-1.1 until 2030-04-13 (flagged, not dropped).

## Main pick, in one line

Build the gate layer first from borrowed ideas (default-deny + permit/defer/deny + hash-chained log, faramesh/csl-core shape), score runs with spancheck-style deterministic checks, measure the local lane with guidellm, and recheck langfuse/langwatch before buying into any tracing platform.

## Against plain chatbots

ChatGPT/Claude/DeepSeek/Muse can judge an answer after the fact, but none can sit between a bot and its tools and refuse a call, keep a tamper-evident decision log, or score citations deterministically for free on every run. That enforcement + cheap scoring is the win; everything that is only "another model gives an opinion" (several panel/second-opinion tools) is toolbox at best, and **igorsaevets/ai-second-opinion** (MIT, Windows) is the best of those, with the caveat that many voices need paid keys and documents go to vendors — never for case/personal data.

## Verdict counts (96 rows)

- use: 8 (spancheck, OpenJev, jevk5, jev, mcpscc, dev-decide, poorjev, guidellm) — all still need the install/measure pass before real use.
- borrow idea: 46.
- skip: 42, of which 39 are NOT CHECKED (429) and only 3 are assessed skips. Do not read the skip count as 42 bad tools.

## Dependencies and branches

- Gate layer depends on the adapter layer exposing every tool call in one place (MCP proxy or HTTP proxy); without that choke point, policy is advice.
- Decision layer depends on a `/v1/systemone`-style route in the adapter spec (B9 A1 territory).
- Eval layer: spancheck/guidellm are standalone; a tracing platform (langfuse/langwatch, NOT CHECKED) is the branch to decide after recheck.
- Licence flags to respect: future-agi EE terms NOT CHECKED; PR-Distiller BSL-1.1; AuditorProcessual PolyForm Noncommercial; traceops-ai licence unclear (Other/NOASSERTION vs README badge); several repos show no licence at all (flagged per row — borrow the idea, not the code).

## What is left

1. Recheck the 39 NOT CHECKED repos (list in the CSV, verdict skip + NOT CHECKED in evidence).
2. Install/measure pass for the 8 use verdicts and the 3/3 gate tools, recording the exact command for each.
3. ChatGPT verifies/critiques this area in #497 — every row gives its source URL and checked date for that.

Sources: each CSV row's `source`/`url` is the GitHub repo page opened on 2026-12-12; nothing here rests on a search snippet.
