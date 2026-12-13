# DeepSeek research for #500: DeepSeek check D1: T1 interface and model routing, strong-fit tools part 1 of 2

Third backup lane (Muse -> ChatGPT -> DeepSeek via Kado), sources-given mode. Answers come only from the pages listed below.

- Model: kado
- Questions answered: 5 of 5
- Tokens used: 189,246

## Source pages

- https://github.com/caozhiyuan/copilot-api
- https://github.com/cheaper-inference/OmniRoute
- https://github.com/cpamp-hq/cpamp
- https://github.com/elsium-ai/elsium-ai
- https://github.com/foryourhealth111-pixel/Vibe-Skills
- https://github.com/katanemo/plano
- https://github.com/kerpopule/hermes-jev-skills
- https://github.com/lidge-jun/opencodex
- https://github.com/LiteLLM-Labs/litellm-agent-control-plane
- https://github.com/mozilla-ai/otari
- https://claude.ai/code

Fetch notes:
- https://claude.ai/code: could not be read (HTTPError)

## 1. Is each tool still maintained: the date of the last commit or release the page shows, and is it archived?

None of the pages answer the question. **NOT CHECKED** for all ten tools, for these reasons:

**No dates shown on any page.** Every repo page's file listing has a "Last commit date" column header, but the actual dates are not rendered in the captured text for any repository. So the date of the last commit cannot be read from these pages.

**No release dates shown.** All ten pages show a "Releases" link in the sidebar, but none of the captured text includes release names, version tags with dates, or release timestamps. Two repos mention version strings in prose (e.g., Vibe-Skills "v4.1.0", OmniRoute branch "release/v3.8.56", Plano's `version: v0.3.0` config sample, Otari's "Otari 1.0.0 is running"), but these are not release dates and do not establish maintenance status.

**Archived status appears absent, not confirmed.** None of the pages show an "Archived" or "This repository has been archived" banner. However, the absence of such text in these captures is not affirmative proof that a repo is unarchived — the pages only show normal repository UI (Code, Issues, Pull requests, etc.) consistent with active repos. I will not assert "not archived" as a confirmed fact beyond noting no archive notice appears.

Per-repo summary of what the pages *do* show:

1. **caozhiyuan/copilot-api** — 1,961 commits listed; no commit date visible; no release date visible; no archive notice. Not checked.
2. **cheaper-inference/OmniRoute** — 20,712 commits; no commit date visible; no release date visible; no archive notice. Not checked.
3. **cpamp-hq/cpamp** — 3,320 commits; no commit date visible; no release date visible; no archive notice. Not checked.
4. **elsium-ai/elsium-ai** — 236 commits; no commit date visible; no release date visible; no archive notice. Not checked.
5. **foryourhealth111-pixel/Vibe-Skills** — 1,498 commits; no commit date visible; no release date visible; no archive notice. Not checked.
6. **katanemo/plano** — 761 commits; no commit date visible; no release date visible; no archive notice. Not checked.
7. **kerpopule/hermes-jev-skills** — 198 commits; no commit date visible; no release date visible; no archive notice. Not checked.
8. **lidge-jun/opencodex** — 14,224 commits; no commit date visible; no release date visible; no archive notice. Not checked.
9. **LiteLLM-Labs/litellm-agent-control-plane** — 1,359 commits; no commit date visible; no release date visible; no archive notice. Not checked.
10. **mozilla-ai/otari** — 3,074 commits; no commit date visible; no release date visible; no archive notice. Not checked.

Note: all pages are copyright "© 2026 GitHub, Inc." and several READMEs reference 2026 dates in prose (e.g., CPAMP "Copyright 2026 Seakee", Elsium "Copyright (c) 2026 Eric Utrera"), but these are license/prose strings, not commit or release dates, and I won't use them as maintenance evidence.


## 2. What licence does each tool's page show: permissive (MIT, Apache, BSD), copyleft (GPL, AGPL), something else, or none?

## Licences shown on each page

| Tool (URL) | Licence shown | Where the page shows it |
|---|---|---|
| **copilot-api** — https://github.com/caozhiyuan/copilot-api | **MIT** (permissive) | Sidebar "Resources: Readme **MIT license**"; README footer "MIT license"; file list includes `LICENSE` |
| **OmniRoute** — https://github.com/cheaper-inference/OmniRoute | **MIT** (permissive) | Sidebar "Resources: Readme **MIT license**" plus "Code of conduct"; README/repo description "Free and open source (**MIT**)"; file list includes `LICENSE` |
| **cpamp** — https://github.com/cpamp-hq/cpamp | **MIT** (permissive) | Sidebar "Resources: Readme **MIT license**"; README footer "License **MIT** — Copyright 2026 Seakee." |
| **elsium-ai** — https://github.com/elsium-ai/elsium-ai | **MIT** (permissive) | Sidebar "Readme **MIT license**"; README footer "License **MIT** - Copyright (c) 2026 Eric Utrera" |
| **Vibe-Skills** — https://github.com/foryourhealth111-pixel/Vibe-Skills | **Apache-2.0** (permissive) | Sidebar "Readme **Apache-2.0 license**"; README header/footer "**Apache-2.0 license**"; includes `LICENSE`, `NOTICE`, `THIRD_PARTY_LICENSES.md` |
| **plano** — https://github.com/katanemo/plano | **Apache-2.0** (permissive) | Sidebar "Readme **Apache-2.0 license**"; README header/footer "**Apache-2.0 license**" |
| **hermes-jev-skills** — https://github.com/kerpopule/hermes-jev-skills | **MIT** (permissive) | Sidebar "Readme **MIT license**"; README "License **MIT** ( LICENSE )" |
| **opencodex** — https://github.com/lidge-jun/opencodex | **MIT** (permissive) | Sidebar "Readme **MIT license**"; README "License **MIT**" |
| **litellm-agent-control-plane** — https://github.com/LiteLLM-Labs/litellm-agent-control-plane | **MIT** (permissive) | Sidebar "Readme **MIT license**"; README header "**MIT license**" |
| **otari** — https://github.com/mozilla-ai/otari | **Apache-2.0** (permissive) | Sidebar "Readme **Apache-2.0 license**" (also Code of conduct); README footer "License **Apache 2.0**. See LICENSE ." |

### Summary
- **MIT:** copilot-api, OmniRoute, cpamp, elsium-ai, hermes-jev-skills, opencodex, litellm-agent-control-plane.
- **Apache-2.0:** Vibe-Skills, plano, otari.
- **Copyleft (GPL/AGPL):** none of these pages shows a GPL/AGPL licence for the repository itself. (One aside, for completeness: the cpamp README's "More Projects" section describes a *different* project, MaskRail, as "AGPL-3.0" — that is not cpamp's own licence, which is MIT.)

### Answers NOT CHECKED
- **None of the pages states a date** (publish or last-updated date) alongside its licence claim, so no date can be given. Each table entry is therefore cited by URL only, not by date.
- **Exact licence text/version numbers** (e.g., "Apache License 2.0" vs "Apache 2.0", MIT copyright year) beyond what is quoted above: NOT CHECKED — the `LICENSE` files themselves were not opened, only the README/sidebar labels quoted above.


## 3. Does each tool run on Windows, and can it talk to an OpenAI-compatible endpoint so a local Ollama model or GitHub Copilot can drive it?

## Per-tool answer (Windows support and OpenAI-compatible endpoint / local Ollama / GitHub Copilot driving it)

### 1. copilot-api (caozhiyuan/copilot-api) — link: https://github.com/caozhiyuan/copilot-api
- **Windows: YES.** "Windows x64 (.exe), macOS Apple Silicon (.dmg), and Linux x64 (.AppImage) packages are published in GitHub Releases." It also gives "cross-platform terminal commands (macOS / Linux and Windows PowerShell)." (No publication date is shown on the page.)
- **OpenAI-compatible endpoint: YES.** It serves "OpenAI-compatible Chat Completions (/v1/chat/completions)" and has an "OpenAI-compatible clients" row marked "✅ Native" in its client matrix.
- **Local Ollama: NOT CHECKED.** The README lists third-party providers (Kimi, DeepSeek, DashScope, OpenRouter, OpenCode Go, Google Gemini, "a custom provider from models.dev") and an `openai-compatible` protocol type — but Ollama is never named on the page. The page does not confirm Ollama.
- **GitHub Copilot: YES (as the provider).** The gateway routes to GitHub Copilot; "A Copilot subscription is needed only for the GitHub Copilot provider." Note the direction here is the gateway *connecting to* Copilot, not Copilot driving the tool.

### 2. OmniRoute (cheaper-inference/OmniRoute) — link: https://github.com/cheaper-inference/OmniRoute
- **OpenAI-compatible endpoint: YES.** "One OpenAI-compatible endpoint"; "a single /v1 API … along with your paid keys and any custom OpenAI-compatible or Anthropic endpoint." It "Works with Claude Code, Codex, Cursor, Cline and Copilot."
- **Windows: NOT CHECKED.** The supplied page content is truncated and shows no explicit Windows installer/platform statement. (A `docker-compose.ollama-local.yml` file is listed in the repo file tree, but its contents are not shown, so I won't infer from it.)
- **Local Ollama: NOT CHECKED.** Ollama appears only as a filename (`docker-compose.ollama-local.yml`) in the file listing; no prose claims Ollama support.

### 3. cpamp (cpamp-hq/cpamp) — link: https://github.com/cpamp-hq/cpamp
- **Windows: YES.** "Run CPAMP Full Mode as one Docker container or a native Linux, macOS, or Windows package for amd64/arm64."
- **OpenAI-compatible: PARTIAL.** It manages "CPA provider configurations, including … OpenAI-compatible providers," and is tagged `openai-compatible`. Critically, "CPAMP manages and observes traffic through CPA / CLIProxyAPI. It is not a replacement proxy and does not forward model traffic by itself." So it is a management/observability panel over an OpenAI-compatible gateway, not itself the endpoint.
- **Local Ollama / GitHub Copilot driving it: NOT CHECKED.** Neither Ollama nor GitHub Copilot appears anywhere in the page.

### 4. ElsiumAI (elsium-ai/elsium-ai) — link: https://github.com/elsium-ai/elsium-ai
- **Windows: NOT CHECKED.** The runtime support table lists Node.js ≥20, Bun, Deno, Cloudflare Workers, Vercel Edge, and Browser — no Windows row and no Windows mention anywhere on the page.
- **OpenAI-compatible endpoint / Ollama: YES (as a client adapter).** "Custom providers — OpenAI-compatible adapter for Ollama, Groq, Together, any OpenAI-compatible API." Also "AI Proxy — OpenAI-compatible proxy with cost tracking, caching, audit."
- **GitHub Copilot: NOT CHECKED.** GitHub Copilot is not mentioned as a provider; providers named are anthropic, openai, google (plus OpenAI-compatible endpoints).

### 5. Vibe-Skills (foryourhealth111-pixel/Vibe-Skills) — link: https://github.com/foryourhealth111-pixel/Vibe-Skills
- **Windows: PARTIAL/LIKELY, not stated explicitly.** The repo root lists `install.ps1`, `uninstall.ps1`, `update.ps1`, `check.ps1` — PowerShell scripts imply Windows — but the page never states Windows support in prose. I will not assert it beyond that.
- **OpenAI-compatible endpoint: NOT CHECKED.** Skills run inside AI apps ("any AI application that supports local Skills"), and its benchmarks use OpenHands/DeepSeekV4Flash-VE and Claude Code/Codex. No OpenAI-compatible endpoint is described.
- **Local Ollama / GitHub Copilot driving it: NOT CHECKED.** Neither is mentioned.

### 6. Plano (katanemo/plano) — link: https://github.com/katanemo/plano
- **OpenAI-compatible endpoint: YES.** "Your agents are just HTTP servers that implement the OpenAI-compatible chat completions endpoint," and it runs an LLM gateway at `http://localhost:12000/v1`. Providers shown are `openai/gpt-4o` and `anthropic/claude-3-5-sonnet`.
- **Windows: NOT CHECKED.** No OS/platform statement on the page.
- **Local Ollama: NOT CHECKED.** Ollama is not mentioned. (It says Plano's own routing LLMs can be "run locally," but that is about Plano-Orchestrator, not Ollama.)
- **GitHub Copilot: NOT CHECKED.**

### 7. hermes-jev-skills (kerpopule/hermes-jev-skills) — link: https://github.com/kerpopule/hermes-jev-skills
- **Windows: NOT CHECKED.** The page is explicitly macOS/Linux-oriented where it says anything: the secret store is "macOS Keychain, or secret-tool on Linux, or a 0600 file." No Windows claim.
- **OpenAI-compatible endpoint / Ollama / Copilot: NOT CHECKED.** It's a decision-model plugin (TypeSafe Jev) for Hermes/Claude Code/Codex; it says "A plugin can swap the model, not the provider connection." Ollama is not mentioned; GitHub Copilot is mentioned only as a GitHub product in the site chrome, not as a supported driver.

### 8. opencodex (lidge-jun/opencodex) — link: https://github.com/lidge-jun/opencodex
- **Windows: YES.** Supported platforms table: "Windows (x64) — Fully supported — Task Scheduler (hidden) / opt-in native service (--native, WinSW) — x64 .msi." Also "no WSL needed on Windows." Windows (PowerShell) source-install steps are given.
- **OpenAI-compatible endpoint: YES.** "Any other tool — Set a custom OpenAI-compatible base URL of http://localhost:10100/v1." "add providers (40+ built-ins, or any OpenAI-compatible endpoint)."
- **Local Ollama: YES.** Listed as a provider: "OpenAI (ChatGPT login or API key), Anthropic, Google Gemini, xAI, Kimi, Azure OpenAI, Ollama (local + Cloud)…" and the routing example `codex -m "ollama/llama3" "Refactor this function"`.
- **GitHub Copilot: NOT explicitly confirmed as a driver.** The page covers Codex, Claude Code, Claude Desktop, Grok Build, and managed clients (OpenCode, Pi, Qoder, WorkBuddy, Kilo, Cline, T3 Code). "GitHub Copilot" does not appear as a supported client anywhere on this page.

### 9. LiteLLM Agent Control Plane (LiteLLM-Labs/litellm-agent-control-plane) — link: https://github.com/LiteLLM-Labs/litellm-agent-control-plane
- **Windows: NOT CHECKED.** It is Docker Desktop / docker-compose based ("Prerequisite: Docker Desktop"); no OS-specific claim is made either way.
- **OpenAI-compatible endpoint: NOT CHECKED.** The page describes a unified agent API, but does not state OpenAI-compatibility. It says "Add provider credentials in Settings before running agents against a hosted model provider" — no protocol detail.
- **Local Ollama / GitHub Copilot driving it: NOT CHECKED.** Neither appears on the page.

### 10. Otari (mozilla-ai/otari) — link: https://github.com/mozilla-ai/otari
- **Windows: YES.** "On Windows, and for every option, see Set up coding tools with one command."
- **OpenAI-compatible endpoint: YES.** "One OpenAI and Anthropic-compatible endpoint"; routes `POST /api/v1/chat/completions`; "OpenAI clients work by setting base_url to http://localhost:8000/api/v1."
- **Local Ollama: NOT CHECKED.** Ollama is not mentioned. It routes "to 40+ providers" (via any-llm) and to otari.ai's hosted open-weight models, with `openai:gpt-4o-mini` as the example model — but the page never names Ollama.
- **GitHub Copilot: NOT CHECKED.** Only Claude Code, Codex, OpenCode and pi are named as connected tools.

---

### Bottom line
- **Clear "yes" on both Windows and OpenAI-compatible endpoint:** opencodex, copilot-api, Otari, cpamp (with the caveat that cpamp is a panel over CPA, not the proxy itself).
- **Ollama explicitly supported:** only **opencodex** (and ElsiumAI, via its OpenAI-compatible adapter — but ElsiumAI makes no Windows claim).
- **GitHub Copilot as the driving client:** the source pages do **not** confirm this for any tool. copilot-api and OmniRoute use GitHub Copilot as an upstream *provider*, not as a client that drives the gateway.

**NOT CHECKED items and why:** Windows support is unstated on the OmniRoute, ElsiumAI, Plano, hermes-jev-skills, and LiteLLM-ACP pages (no platform statement present in the supplied content); Ollama is unnamed on the copilot-api, OmniRoute, cpamp, Plano, hermes-jev-skills, LiteLLM-ACP, and Otari pages; GitHub Copilot as a driving client is unconfirmed everywhere. OmniRoute's page was also truncated mid-sentence, and several Ollama/Copilot details may live on linked sub-pages ("/llms.txt", provider docs) that were not among the source pages.


## 4. What does each tool claim to do, and does the page show real evidence (benchmarks, tests, measured numbers) or only claims?

# Tools Compared: What Each Claims vs. What Evidence the Pages Show

**Note on dates:** None of the nine README pages displays a publication or last-updated date in the supplied text. I therefore cannot date any claim, and none is given below. Commit counts are shown where the page states them, but they are not dates. Where the answer is not on the page, I mark it NOT CHECKED.

---

## 1. copilot-api — https://github.com/caozhiyuan/copilot-api

**Claim:** A local AI gateway exposing OpenAI Chat Completions, OpenAI Responses, Anthropic Messages, and Gemini REST from one address, translating to GitHub Copilot, built-in codex/xAI providers, and third-party providers; plus an Electron desktop app and web console with cost/quota tracking.

**Evidence:** **Claims only.** The page shows feature bullets, a protocol/client compatibility matrix, and screenshots/demo video — no benchmarks, test results, or measured numbers (latency, throughput, accuracy). It cites no methodology. The repo lists a `tests` folder and 1,961 commits, but the page reports no test results or pass rates.

---

## 2. OmniRoute — https://github.com/cheaper-inference/OmniRoute

**Claim:** Puts free tiers of dozens of providers behind one `/v1` API, with smart routing, quota-aware fallback, caching, prompt compression, and encrypted keys. Headline: "~11.8B free tokens a month," 423 providers (75 free), 284 free models.

**Evidence:** **Claims only, and internally inconsistent.** The repository "About" text says 423 providers / 66 free / 284 free models, while the README body says 477 providers / 75 with free access / 296 free models. The "~11.8B" figure carries an asterisk and the supplied text is truncated mid-sentence ("free forev…"), so the basis of the number is not shown. No benchmark, test result, or measurement methodology appears in the supplied portion. Treat the headline numbers as unverified marketing claims.

---

## 3. cpamp — https://github.com/cpamp-hq/cpamp

**Claim:** A self-hosted management panel and observability dashboard for CPA/CLIProxyAPI — request history, cost analytics, credential/quota health, account automation. Explicitly **not** a proxy and does not forward model traffic itself.

**Evidence:** **Claims only for results; process evidence is present but no measured outcome.** The page shows screenshots and links to a Live Demo (which it states uses fictional data), plus a development section listing real test commands (`go test ./...`, `go test -race`, `npm run test`, `npm run lint`, `npm run type-check`). It reports no pass counts, coverage, performance numbers, or benchmarks. Note that the repo README refers to `raw.githubusercontent.com/seakee/CPA-Manager-Plus`, a different org/name than the page URL — worth flagging but it may be a rename.

---

## 4. elsium-ai — https://github.com/elsium-ai/elsium-ai

**Claim:** A "production-grade" TypeScript AI runtime with three pillars — Reliability (circuit breakers, bulkheads, dedup, graceful shutdown), Governance (policy engine, RBAC, approval gates, hash-chained audit trail), and Reproducible AI (seed propagation, output pinning, determinism assertions).

**Evidence:** **The strongest in this set — it shows measured numbers and states its method.** The page gives a performance table: core completion path P50 2.3μs / P95 5.5μs; full governance stack 6.2μs / 9.5μs; under concurrency 5.0μs / 6.4μs; cold start <3ms; bundle 504 KB; ~10MB per 10K requests; circuit breaker >5M ops/sec. It states these are "measured with zero-latency mock provider to isolate framework cost," with "full methodology and reproduction steps in `benchmarks/`" and frozen per-release baselines "checked for regressions in CI." Caveats: (a) the methodology itself is on a separate page not supplied here, so I could not inspect it — NOT CHECKED; (b) a 15-star repo self-describing as "production-grade" is a claim, not proof of production use; (c) it honestly notes determinism caveats (Anthropic has no seed parameter; OpenAI rotates system_fingerprint), which is a mark of candor.

---

## 5. Vibe-Skills (vibeskills) — https://github.com/foryourhealth111-pixel/Vibe-Skills

**Claim:** Intelligent skill routing/orchestration for AI agents. Headline: "+21.12 pp reward, −29.6% tokens on SkillsBench with DeepSeekV4Flash-VE."

**Evidence:** **Shows measured numbers with stated provenance — the most concrete in this set.** Details given:
- Benchmarked on SkillsBench (skillsbench.ai) using DeepSeekV4Flash-VE and OpenHands as baseline; v4.1.0.
- +21.12 pp mean verifier reward; −29.6% tokens; −33.1% tool calls.
- "82 paired reward tasks · 81 paired resource tasks"; "39 to 57 full-score tasks"; tokens "491.122M to 345.756M"; tool calls "9,954 to 6,664."
- Cites a "Publication commit: ef907ebf8370" and "machine-readable results and provenance."

Caveats: the page notes the benchmark was **adapted** into a "large-scale multi-Skill setting" (all 195 skills loaded), so results are not the stock SkillsBench leaderboard — a legitimate but non-standard modification the reader should weigh. The underlying study/logs are external and not in the supplied text — NOT CHECKED.

---

## 6. Plano — https://github.com/katanemo/plano

**Claim:** AI-native proxy/data plane for agentic apps — smart LLM routing, observability (Agentic Signals, OTEL), agent orchestration, guardrails; built on Envoy. Uses a "4B-parameter orchestrator" for routing.

**Evidence:** **Claims only.** The page asserts "production-grade routing at a fraction of the cost and latency" but provides no benchmark table, latency figures, cost figures, or test results. The architecture claims (Envoy-based, "backed by industry-leading LLM research") are assertions, not measurements. No metrics are shown — NOT CHECKED for actual routing accuracy/latency.

---

## 7. hermes-jev-skills — https://github.com/kerpopule/hermes-jev-skills

**Claim:** Wires TypeSafe's "Jev" decision model into an agent for routing, memory, compaction, skill selection, computer/browser use, mail triage, etc.

**Evidence:** **Shows many measured numbers, with mixed honesty — best-in-class candor on limitations.** Table entries include:
- Model routing: ~0.4s per turn
- Search: ~1.9s per round (median of five live runs; states the request sequence)
- Web screening: "70 of 79 caught, against 11 for Hermes's own pattern scan; 0 of 1,520 clean chunks withheld; ~0.2s per result" — **in-distribution planted attacks only**, explicitly "Not portable recall."
- Handoffs: 58.7% recall alone, 75.0% with one search (vs 37.5% / 68.3% before)
- Turn selection: "71 turns in 0.95s; beat recency 11 questions to 4"
- Skill selection: 377 skills in ~2.8s
- Mail triage: ~0.44s p50, $0.00002 each
- Video QA: states "no general review-time saving is established."

This page is notably careful to say what *didn't* work (e.g., Jev-based handoffs recalled *less* than plain transcript; the 33-frame video holdout yielded "no confident clears"). That said, most benchmarks are the authors' own on their own data; the "scorecard" and "evals" live in the repo but are not in the supplied text — NOT CHECKED. Its statement that "tests are offline and every Jev reply is faked" means the automated tests do **not** validate live behavior.

---

## 8. opencodex — https://github.com/lidge-jun/opencodex

**Claim:** Lightweight local gateway translating Responses/Chat Completions/Anthropic Messages to any of 40+ providers, for Codex, Claude Code, Claude Desktop, Grok Build; combos, sub-agents, account pools.

**Evidence:** **Claims only + hardening/ops detail, no benchmarks.** The page provides substantiated *engineering* detail (memory ownership bounds: "15 retained stores… default 256 MiB"; byte caps; `/api/system/memory` endpoint; health/readiness semantics; digest-pinned Docker build) — this is concrete and checkable in code, but it is **not** performance/quality evidence. Notably, it honestly states: "Automated tests use a mocked TypeSafe endpoint and do not validate a live JEV account," and carries explicit disclaimers that some providers (Anthropic) may suspend accounts for proxy routing. No throughput, latency, or accuracy numbers are presented.

---

## 9. LiteLLM Agent Control Plane — https://github.com/LiteLLM-Labs/litellm-agent-control-plane

**Claim:** "1 place to call all your agents" — a control plane over runtimes (OpenCode, Hermes, Claude Managed Agents, Cursor Agents API, DeepAgents, OpenClaw) providing a unified API, access control, session management, CRON schedules, and memory.

**Evidence:** **Claims only.** The README is a short feature list plus a Docker quickstart (compose profiles, `sk-local` master key, localhost:4000). It discloses no benchmarks, test results, or measured numbers at all — NOT CHECKED for any performance or reliability claim.

*(Also supplied: **otari** — https://github.com/mozilla-ai/otari — claims a self-hosted gateway for 40+ providers with virtual keys, budgets, usage tracking. Evidence: claims only; it lists `make test`, `make lint`, `make typecheck` and has a `loadtest/` folder, but the page reports no measured results, so performance/accuracy are NOT CHECKED.)*

---

## Summary Table

| Tool | Claim | Evidence shown on page |
|---|---|---|
| copilot-api | Local multi-protocol gateway + desktop app | **Claims only** (matrix, screenshots, 1,961 commits; no benchmarks) |
| OmniRoute | 11.8B free tokens/mo, 423–477 providers | **Claims only; internally inconsistent counts** |
| cpamp | Observability panel (not a proxy) | **Claims only**; test *commands* listed, no results-reported demo uses fictional data |
| elsium-ai | Reliable/governed/reproducible TS runtime | **Measured numbers + stated method** (mock-provider μs latencies, CI regression gate); methodology page NOT CHECKED |
| Vibe-Skills | +21.12 pp, −29.6% tokens on SkillsBench | **Measured numbers + provenance** (paired task counts, token totals, commit hash); adapted benchmark, external study NOT CHECKED |
| Plano | Envoy-based AI proxy/orchestrator | **Claims only** (no latency/cost/accuracy numbers) |
| hermes-jev-skills | Jev decision model for many agent tasks | **Many measured numbers per task**, with explicit non-portability and null-result disclosures; repo evals NOT CHECKED; tests use faked replies |
| opencodex | Universal provider proxy for Codex/Claude | **Claims + verifiable engineering constraints**, no performance benchmarks; tests explicitly don't validate live |
| LiteLLM Agent Control Plane | One UI/API for all agent runtimes | **Claims only** (feature list + quickstart; nothing measured) |
| otari | Self-hosted 40+ provider gateway | **Claims only** (test commands listed, no results) |

**Bottom line:** Only **elsium-ai** and **Vibe-Skills** show actual measured numbers with an explanation of where they came from; **hermes-jev-skills** shows the most per-feature numbers and is the most explicit about failures and limits. The other six/seven present features as claims without benchmarks, and OmniRoute's headline figures even contradict each other on the same page. For every tool, the linked benchmark/study/methodology artifacts sit on other pages I do not have, so the substance behind the numbers is **NOT CHECKED**.


## 5. Verdict for each tool: keep, maybe or drop for this controller, with one sentence why, and say plainly where the page didn't show enough to decide.

# Verdicts — but first, a problem with the question

**NOT CHECKED: "this controller."** None of the nine pages names your controller, your stack, your existing tooling, or your requirements. So there is no source basis for a keep/maybe/drop verdict *relative to your setup*. Auto-recommending would be guessing. What I *can* do honestly is report what each page shows and flag where it falls short of a decision. That's below.

**Caveat on dates:** No page shows a publication or last-commit date in the fetched text. GitHub's date columns appear only as headings ("Last commit message", "Last commit date") with no values, and no release timestamps are visible. So **no date can be cited for any claim** — that is a page limitation, not an omission on my part.

---

## 1. copilot-api — **maybe**
Source: https://github.com/caozhiyuan/copilot-api

Reason: It is the only page here that explicitly serves Claude Code, Codex, OpenCode, and Antigravity CLI (agy) from one local endpoint across OpenAI Chat Completions, OpenAI Responses, Anthropic Messages, and Gemini REST, with a documented per-client protocol matrix.

Not enough to decide: The page gives no evidence of comparative performance, no test results, no benchmark, and no statement of what problem it solves *versus* your alternatives — only feature claims and a CVE-2026-111497 runtime warning requiring Node 22.23.4+/24.22.1+/26.12.1+ or Bun 1.4.4+.

---

## 2. OmniRoute — **maybe**
Source: https://github.com/cheaper-inference/OmniRoute

Reason: The page claims ~11.8B free tokens/month across third-party free tiers, 423+ providers (477 in the README body vs 423 in the repo description — the page contradicts itself), 284–296 free models, with quota-aware fallback and an OpenAI-compatible endpoint that "Works with Claude Code, Codex, Cursor, Cline and Copilot."

Not enough to decide: The fetched text is **truncated mid-sentence** ("Here everything is free forev…"), so setup, licensing enforcement, provider terms, and security posture are not shown. The provider/model counts are stated inconsistently on the same page. The "11.8B" figure carries an asterisk whose footnote is cut off.

---

## 3. cpamp — **drop (for the gateway role)**
Source: https://github.com/cpamp-hq/cpamp

Reason: The page states plainly, "CPAMP manages and observes traffic through CPA / CLIProxyAPI. It is not a replacement proxy and does not forward model traffic by itself," so it cannot serve as the controller itself.

Keep-adjacent note: It is explicitly an observability/management layer — request history, cost analytics by model/provider/account/API key/project/channel/time range, quota windows, and redacted failure evidence — so it is a plausible *companion*, not a gateway. Requires CPA v7.3.4+ (v6.10.8+ for the HTTP usage queue).

Not enough to decide: Nothing on the page addresses whether its monitoring assumptions fit a non-CPA gateway; it is scoped to CPA/CLIProxyAPI throughout.

---

## 4. elsium-ai — **drop**
Source: https://github.com/elsium-ai/elsium-ai

Reason: It is a TypeScript *framework/runtime* (gateway + agents + RAG + workflows + policy engine) with 15 stars, and its "AI Proxy" is listed as one feature, not the product — nothing on the page describes it as a drop-in multi-client controller.

Not enough to decide: Its differentiators are governance (RBAC, approval chains, hash-chained audit, EU AI Act / OWASP Agentic compliance reporting, information-flow control) with self-benchmarked overhead (P95 <10μs, "0.01% of total request time") measured "with zero-latency mock provider" — i.e., its own harness, not an independent test. Whether any of that matters for you is not answerable from the page.

---

## 5. Vibe-Skills — **drop**
Source: https://github.com/foryourhealth111-pixel/Vibe-Skills

Reason: It is skill routing and workflow orchestration (SKILL.md files, L/XL task levels), not a gateway — it routes *skills*, not model traffic or client protocols.

Not enough to decide: Its headline claim (+21.12 pp reward, −29.6% tokens, −33.1% tool calls) is measured on one model, DeepSeekV4Flash-VE, with OpenHands as baseline, on its own modified large-scale SkillsBench setting (all 195 skills loaded) at commit `ef907ebf8370`. It is not evaluated on the clients named on the other pages.

---

## 6. Plano — **maybe**
Source: https://github.com/katanemo/plano

Reason: It is explicitly an Envoy-based AI-native proxy with smart LLM routing, zero-code OTEL tracing, and filter-chain guardrails, configured by YAML, and its agents are "just HTTP servers that implement the OpenAI-compatible chat completions endpoint."

Not enough to decide: The page documents OpenAI-compatible chat completions and a unified LLM API, but does **not** show Anthropic Messages or Gemini REST client-facing endpoints, nor a named Claude Code / Codex compatibility matrix like other pages here. Also, "Plano and the Plano family of LLMs (like Plano-Orchestrator) are hosted free of charge in the US-central region" — production requires self-hosting the routing LLM or requesting API keys on Discord, and the page does not show the terms or cost of that.

---

## 7. hermes-jev-skills — **drop**
Source: https://github.com/kerpopule/hermes-jev-skills

Reason: It is a decision-model integration (routing/memory/compaction/skill-selection/computer-use) for Hermes agents, and its core router (Jev) is a **cloud API** — the page spells out every field sent off-machine, which conflicts with the local-gateway premise of the other candidates.

Not enough to decide: Nothing shows it functioning as a client-facing gateway for Claude Code/Codex traffic; and for a "controller" role, the page's own admission that "routing happens before it acts" and that the agent "has no say" in sending the redacted turn is a risk it does not quantify. Its measured numbers are per-skill and uneven (e.g., web screening 70/79 caught with "not portable recall"; handoffs by Jev proactively *worse* than plain transcript at 58.7% vs. a baseline it improved on).

---

## 8. opencodex — **keep** (strongest page for the stated client set)
Source: https://github.com/lidge-jun/opencodex

Reason: It accepts the Responses, Chat Completions, **and** Anthropic Messages APIs and translates each request to the provider, with documented per-tool connection steps for Codex, Claude Code (`ocx claude`), Claude Desktop, Grok Build, Antigravity, agy, and a generic OpenAI-compatible base URL — the most complete client coverage shown.

Not enough to decide: Its own disclaimer warns that "Some providers — notably Anthropic (Claude) — may suspend or restrict accounts that route API traffic through third-party proxies," and it sends one anonymous daily usage summary to telemetry.opencodex.me by default-on installers (opt-out via `ocx telemetry disable`). No date, no independent performance data.

---

## 9. LiteLLM Agent Control Plane — **maybe**
Source: https://github.com/LiteLLM-Labs/litellm-agent-control-plane

Reason: It is a *layer above* runtimes — "one API to create and run agents, regardless of the runtime underneath" — with Docker Compose profiles registering OpenCode, DeepAgents, Hermes, and OpenClaw, plus session management, CRON schedules, and cross-session memory.

Not enough to decide: The page never shows it acting as a model-traffic gateway (no protocol translation, no provider endpoint claims), and defaults are development-grade: `docker compose --profile opencode up`, master key `sk-local by default`, web UI at `localhost:4000`. Whether it composes with or replaces a gateway is not shown.

---

## 10. otari — **maybe**
Source: https://github.com/mozilla-ai/otari

Reason: It is a self-hosted gateway with one endpoint for 40+ providers, virtual keys with user/workspace/model scope, **budgets enforced before dispatch** and usage recorded after settlement, plus failover/conditional/splitting/spill-over routing — and it connects "Claude Code, Codex, OpenCode and pi" with `otari setup`.

Not enough to decide: The page shows three core completion routes (`/api/v1/chat/completions`, `/api/v1/messages`, `/api/v1/responses`) — note **no Gemini-native route is listed**, unlike copilot-api/Plano/opencodex pages — and budget enforcement mechanics ("before dispatch") are asserted without showing overrun behavior under concurrency or streaming.

---

## Where the pages simply didn't show enough

- **No dates anywhere.** Nine pages, zero visible publication or commit dates in the supplied text. Any date I gave would be invented.
- **No independent benchmarks.** copilot-api has none; elsium-ai and Vibe-Skills publish only self-run harnesses; OmniRoute's claim is truncated before the footnote.
- **No page defines "controller."** The pages variously mean: local protocol gateway (copilot-api, opencodex, otari), Envoy data plane (Plano), observability panel over someone else's proxy (cpamp), agent-runtime aggregator (LiteLLM ACP), framework (elsium-ai), skill router (Vibe-Skills, hermes-jev-skills), free-tier pooler (OmniRoute). Mapping those onto your one word is a judgment the sources don't support.
- **Star counts are shown but mean nothing for your decision** (93.7k for OmniRoute vs 15 for elsium-ai); I'm reporting them only as page content, not as evidence.

If you tell me the controller's actual constraints — which clients must work, whether traffic must stay local, whether the upstream must be Copilot/Anthropic/Gemini, and whether cost enforcement is required — I can map the *shown* facts to each and separate real "drops" from "not enough to decide."

