# DeepSeek research for #501: DeepSeek check D2: T1 interface and model routing, strong-fit tools part 2 of 2

Third backup lane (Muse -> ChatGPT -> DeepSeek via Kado), sources-given mode. Answers come only from the pages listed below.

- Model: kado
- Questions answered: 5 of 5
- Tokens used: 201,515

## Source pages

- https://github.com/musistudio/claude-code-router
- https://github.com/Paritok-official/paritok-4b-v1
- https://github.com/Portkey-AI/gateway
- https://github.com/QuantumNous/new-api
- https://github.com/stardog-union/portkey-ai-gateway
- https://github.com/stardog-union/portkey-gateway
- https://github.com/theopenco/llmgateway
- https://github.com/ThinkWatchProject/ThinkWatch-Lite
- https://github.com/vllm-project/semantic-router
- https://github.com/vrraj/axiolex
- https://claude.ai/code

Fetch notes:
- https://claude.ai/code: could not be read (HTTPError)

## 1. Is each tool still maintained: the date of the last commit or release the page shows, and is it archived?

## Maintenance status by repo (as shown on the source pages)

**Important caveat up front:** None of the provided pages display an actual "last commit" date (the commit history rows show no dates in the captured text), and none show an "Archived" banner. So the *specific* last-commit/last-release date cannot be verified from these pages for most repos — but I can report commit counts, release/news dates where the README states them, and whether an archive notice appears.

---

**1. musistudio/claude-code-router** — https://github.com/musistudio/claude-code-router
- Commits: 1,046. Latest commit: no date shown on page.
- Release/tag date: page states "In v3.1.6" but gives no date for it. No dated release shown.
- Archived: No archive banner shown.
- **NOT CHECKED** for exact last-commit/last-release date — page shows commit count but no dates.

**2. Paritok-official/paritok-4b-v1** — https://github.com/Paritok-official/paritok-4b-v1
- Commits: 163. Latest commit: no date shown.
- Release dates (from README "News"): **2026-08-17** v1.3.8 (latest entry); earlier: 2026-07-31 v1.3.0; 2026-07-19 v1.2.0; 2026-07-15 v1.0.0; 2026-07-14 model release; 2026-06-25 training finished.
- Archived: No archive banner shown.

**3. Portkey-AI/gateway** — https://github.com/Portkey-AI/gateway
- Commits: 3,457. Latest commit: no date shown.
- Release date: none dated in provided text (mentions "Gateway 2.0 (Pre-Release)" and a pre-release branch, undated).
- Archived: No archive banner shown.
- **NOT CHECKED** for exact dates.

**4. QuantumNous/new-api** — https://github.com/QuantumNous/new-api
- Commits: 6,759. Latest commit: no date shown.
- Release date: none dated in provided text ("Check the release notes for the version you deploy," undated).
- Archived: No archive banner shown.
- **NOT CHECKED** for exact dates.

**5. stardog-union/portkey-ai-gateway** — https://github.com/stardog-union/portkey-ai-gateway
- Commits: 1,180. Marked "forked from Portkey-AI / gateway". 2 stars.
- Latest commit/release date: none shown.
- Archived: No archive banner shown.
- **NOT CHECKED** for exact dates; note it is a fork.

**6. stardog-union/portkey-gateway** — https://github.com/stardog-union/portkey-gateway
- Commits: 845. Marked "forked from Portkey-AI / gateway". 0 stars.
- Latest commit/release date: none shown.
- Archived: No archive banner shown.
- **NOT CHECKED** for exact dates; note it is a fork.

**7. theopenco/llmgateway** — https://github.com/theopenco/llmgateway
- Commits: 5,584. Latest commit: no date shown.
- Release date: none shown.
- Archived: No archive banner shown.
- **NOT CHECKED** for exact dates.

**8. ThinkWatchProject/ThinkWatch-Lite** — https://github.com/ThinkWatchProject/ThinkWatch-Lite
- Commits: 548. Latest commit: no date shown.
- Release date: none shown (references "releases/latest/download/install.sh" and release-notes folder, but no date).
- Archived: No archive banner shown.
- **NOT CHECKED** for exact dates.

**9. vllm-project/semantic-router** — https://github.com/vllm-project/semantic-router
- Commits: 4,100. Latest commit: no date shown.
- Release date: README News shows **[2026/12/02] vLLM Semantic Router v0.5 Ariadne (GitHub Release)** as the latest entry; prior: [2026/11/26], [2026/11/10], [2026/10/26], [2026/09/24] v0.4 Hermes.
- Archived: No archive banner shown.

**10. vrraj/axiolex** — https://github.com/vrraj/axiolex
- Commits: 253. Latest commit: no date shown.
- Release date: page mentions ReleaseNotes.md but shows no dated release in the captured text.
- Archived: No archive banner shown.
- **NOT CHECKED** for exact dates.

---

### Summary
- **No repo among these pages shows an "Archived" banner** — none are indicated as archived on the pages provided.
- **Dated activity appears only in two READMEs:** Paritok (latest entry 2026-08-17, v1.3.8) and vLLM semantic-router (latest entry 2026/12/02, v0.5 Ariadne).
- **For all others, the last commit/release date is NOT CHECKED** because the captured pages show commit counts and folder listings but no commit dates and no dated release entries. I won't guess these.


## 2. What licence does each tool's page show: permissive (MIT, Apache, BSD), copyleft (GPL, AGPL), something else, or none?

## Licences shown on each tool's page

All licences below come from the GitHub repository sidebar ("About"/"Resources" area) and/or the licence section of the README on each source page you provided.

| Tool (source) | Licence shown | Classification |
|---|---|---|
| **claude-code-router** — https://github.com/musistudio/claude-code-router | "MIT license" (sidebar: "Readme MIT license"; also listed next to README in the files table). Readme section: "License — This project is licensed under the MIT License." | **Permissive (MIT)** |
| **paritok-4b-v1** — https://github.com/Paritok-official/paritok-4b-v1 | "Apache-2.0 license" (sidebar: "Readme Apache-2.0 license Cite this repository"; next to README in files table). Pricing section: "Self-host (Apache 2.0): Free forever…"; License section: "Apache 2.0 — see LICENSE." | **Permissive (Apache 2.0)** |
| **Portkey-AI/gateway** — https://github.com/Portkey-AI/gateway | "MIT license" (sidebar: "Readme MIT license Code of conduct Contributing MIT license Security"; next to README in files table). | **Permissive (MIT)** |
| **new-api** — https://github.com/QuantumNous/new-api | "AGPL-3.0 license" (sidebar: "Readme AGPL-3.0 license Code of conduct Security policy"; next to README in files table). Readme section: "This project is licensed under the GNU Affero General Public License v3.0 (AGPLv3). Additional terms under AGPLv3 Section 7 apply." (Also notes it is based on One API, MIT License.) | **Copyleft (AGPL-3.0)** |
| **stardog-union/portkey-ai-gateway** — https://github.com/stardog-union/portkey-ai-gateway (fork of Portkey-AI/gateway) | **No licence named.** The sidebar shows no licence label — it lists only "Readme License Code of conduct Contributing Security policy" (i.e. a "License" link to a LICENSE file, with no licence type stated). The README states only: "Self-hosting the OSS version ( MIT License )" in the setup text, but the page does not label the repo with a confirmed licence in its metadata. | **Not stated in metadata / only an MIT mention in README prose** |
| **stardog-union/portkey-gateway** — https://github.com/stardog-union/portkey-gateway (fork) | **No licence named at all.** Sidebar lists only "Readme Code of conduct Contributing Security policy" — no licence entry, no "License" link in the files listing either. README contains no licence statement. | **None shown** |
| **theopenco/llmgateway** — https://github.com/theopenco/llmgateway | **No licence label in the sidebar** (sidebar lists only "Readme License Security policy"). README "License" section: "LLMGateway is available under a dual license: Open Source: Core functionality is licensed under AGPLv3 — see the LICENSE file… Enterprise: Commercial features in the ee/ directory require an Enterprise license… See ee/LICENSE." | **Copyleft + commercial dual licence (AGPLv3 + Enterprise)** — from README, not the sidebar metadata |
| **ThinkWatch-Lite** — https://github.com/ThinkWatchProject/ThinkWatch-Lite | "MIT license" (sidebar: "Readme MIT license Contributing Security policy"; next to README in files table). Privacy section: "The app and its bundled gateway are fully open source under MIT." Licence line: "MIT. See LICENSE." | **Permissive (MIT)** |
| **vllm-project/semantic-router** — https://github.com/vllm-project/semantic-router | "Apache-2.0 license" (sidebar: "Readme Apache-2.0 license Code of conduct Contributing Security policy"; next to README in files table). | **Permissive (Apache 2.0)** |
| **vrraj/axiolex** — https://github.com/vrraj/axiolex | "GPL-3.0 license" (sidebar: "Readme GPL-3.0 license Security policy"; next to README in files table). The README's "License" section is truncated in the supplied page text ("Axiolex is avai…"), so the licence type comes from the sidebar. | **Copyleft (GPL-3.0)** |

### Summary by category
- **Permissive:** claude-code-router (MIT), paritok-4b-v1 (Apache-2.0), Portkey-AI/gateway (MIT), ThinkWatch-Lite (MIT), semantic-router (Apache-2.0)
- **Copyleft:** new-api (AGPL-3.0), axiolex (GPL-3.0); llmgateway (AGPLv3 core + commercial Enterprise licence, per README)
- **Something else / ambiguous:** stardog-union/portkey-ai-gateway (no licence in metadata; README merely says "OSS version (MIT License)")
- **None:** stardog-union/portkey-gateway (no licence anywhere on the page)

### Not checked
- **Dates:** No publication or last-updated dates are shown for individual claims on these pages (only "© 2026 GitHub, Inc." footer and commit histories, which are not claim dates), so no per-claim dates can be given.
- **axiolex full licence text:** The README "License" section is cut off in the supplied text; the GPL-3.0 label is taken only from the sidebar.
- I did not verify any LICENSE file contents, since only the rendered repository pages were provided.


## 3. Does each tool run on Windows, and can it talk to an OpenAI-compatible endpoint so a local Ollama model or GitHub Copilot can drive it?

## Answer: NOT CHECKED (insufficient information on the source pages)

The pages do **not** answer the question as posed for the tools in aggregate. Here is what each source page actually shows — and what it does not:

**1. musistudio/claude-code-router** (https://github.com/musistudio/claude-code-router)
- **Windows:** Yes. "Download Claude Code Router for macOS, Windows, or Linux, then launch the app." It also documents a Windows NSIS installer build (`npm run build:app:win`) and notes Windows packaging must run on Windows x64. (No date shown on the page.)
- **OpenAI-compatible endpoint / Ollama / Copilot driving it:** Partially. The page lists support for "OpenAI Chat / Responses" protocols and "custom compatible providers," and says Providers → Add Provider lets you "choose a built-in preset or a custom endpoint." But **Ollama is not named anywhere on the page**, and **GitHub Copilot is not named as a driving client** — the supported agents listed are Claude Code, Codex, Grok CLI, Kimi CLI, Kilo Code, OpenCode, Pi, ZCode, Claude Design, WorkBuddy. So "Ollama locally" and "Copilot drives it" are **not verified** by this page.

**2. Paritok-official/paritok-4b-v1** (https://github.com/Paritok-official/paritok-4b-v1)
- **Windows:** Partially — only PowerShell client-config examples are shown (`$env:ANTHROPIC_BASE_URL`). No statement that the gateway itself is Windows-supported; it installs via `pip install "paritok[proxy]"` and runs Ollama, but **no explicit Windows platform support claim appears**.
- **OpenAI-compatible endpoint:** Yes, strongly documented: "point the OpenAI path at any OpenAI-Chat-Completions-compatible endpoint with `--openai-url`", plus an Ollama local model (`ollama pull paritok/paritok-4b-v1`) and vLLM serving an "OpenAI-compatible endpoint." News items carry dates (e.g., 2026-08-17 v1.3.8; 2026-07-15 gateway v1.0.0 open-sourced).
- **GitHub Copilot:** **Not mentioned** as a driver.

**3. Portkey-AI/gateway** (https://github.com/Portkey-AI/gateway)
- **Windows:** NOT CHECKED — no Windows-specific platform statement on the page; deployment is `npx @portkey-ai/gateway`, Docker, Node.js, Cloudflare, Replit. (Node.js may run on Windows, but the page does not say so.)
- **OpenAI-compatible + Ollama:** Yes — OpenAI-compatible API/SDKs, and the provider table lists **Ollama ✅ ✅** (no date shown on the page).
- **GitHub Copilot:** **Not mentioned.**

**4. QuantumNous/new-api** (https://github.com/QuantumNous/new-api)
- **Windows:** Partially — there is an `electron/` "Desktop wrapper and packaging" folder, but no explicit statement of supported desktop OSes. Docker run example uses Linux `amd64 / arm64`.
- **OpenAI-compatible endpoint:** Yes — OpenAI Chat/Responses endpoints (`POST /v1/chat/completions`, `POST /v1/responses`). **Ollama is not named** on the page (it lists OpenAI, Anthropic, Gemini, Azure, Bedrock, Vertex, DeepSeek, Qwen "and other compatible services").
- **GitHub Copilot:** **Not mentioned.**

**5. stardog-union/portkey-ai-gateway** and **6. stardog-union/portkey-gateway** (forks of Portkey)
- **Windows:** NOT CHECKED.
- **Ollama:** Yes — provider table shows **Ollama ✅ ✅** on both forks. OpenAI-compatible API & SDKs explicitly stated.
- **GitHub Copilot:** **Not mentioned** on either page.

**7. theopenco/llmgateway** (https://github.com/theopenco/llmgateway)
- **Windows:** NOT CHECKED — Docker/Linux instructions and a WSL2 note only; no native Windows support claim.
- **OpenAI-compatible:** Yes — "Compatible with the OpenAI API format." **Ollama:** **not named**. **Copilot:** not mentioned as a driver.

**8. ThinkWatchProject/ThinkWatch-Lite** (https://github.com/ThinkWatchProject/ThinkWatch-Lite)
- **Windows:** Yes — explicit install table: "Windows 10 21H2 or later, x64, Installer … or portable," plus ARM64 builds and `winget install thinkwatch-lite`.
- **OpenAI-compatible:** Yes — "conversion between the Anthropic, OpenAI and Gemini APIs," and "local models" among upstreams; **Ollama is not named by name**.
- **GitHub Copilot:** **Not mentioned.**

**9. vllm-project/semantic-router** (https://github.com/vllm-project/semantic-router)
- **Windows:** NOT CHECKED — install is `curl -fsSL https://vllm-sr.ai/install.sh | bash`; no Windows statement.
- **OpenAI-compatible / Ollama / Copilot:** The page mentions `vllm-sr connect` to "point coding agents at the same gateway" and dates (e.g., [2026/11/10] "vSR: vLLM Semantic Router Inside Claude Code"), but **does not explicitly state OpenAI-compatible endpoint support, Ollama, or GitHub Copilot** as a driver on this page.

**10. vrraj/axiolex** (https://github.com/vrraj/axiolex)
- **Windows:** NOT CHECKED — `make install`/Docker/Redis instructions; no Windows statement.
- **OpenAI-compatible endpoint / Ollama:** **Not applicable / not shown** — Axiolex is a tool-discovery and execution layer over MCP/A2A/REST, not a model gateway. No OpenAI-compatible model endpoint or Ollama mentioned.
- **GitHub Copilot:** Not named as a driving client; it lists Claude Desktop, Cursor, Codex, "Microsoft Copilot," and custom agents as clients — that is "Copilot" (Microsoft Copilot), which is **not** the same as GitHub Copilot and is not shown to be an OpenAI-compatible-endpoint driver.

### Bottom line
- **Windows:** Only **claude-code-router** and **ThinkWatch-Lite** clearly state Windows support. For the others it is **NOT CHECKED** — the pages do not state Windows support.
- **OpenAI-compatible endpoint:** Documented for **Portkey gateway**, both **Portkey forks**, **new-api**, **llmgateway**, **Paritok**, and **claude-code-router** ("OpenAI Chat / Responses"). **Ollama** is explicitly listed only on the **Portkey gateway and its two forks** (and Paritok, as a local model backend).
- **GitHub Copilot driving any of them:** **NOT CHECKED — no page names GitHub Copilot as a client** (Axiolex mentions "Microsoft Copilot," which is a different product).

So the pages **do not** support a blanket "yes" for every tool on either half of the question.


## 4. What does each tool claim to do, and does the page show real evidence (benchmarks, tests, measured numbers) or only claims?

# Tool-by-tool: what each claims, and whether the page shows real evidence

## 1. claude-code-router (musistudio) — https://github.com/musistudio/claude-code-router
**Claim:** A local model gateway/control plane that puts Claude Code, Codex, Grok CLI, Kimi CLI, Kilo Code, OpenCode, Pi, ZCode, WorkBuddy and compatible API clients behind one endpoint (`:3456`), with provider presets, routing rules, retries, credential pools, "Fusion" models, ToolHub, browser automation, and observability (logs with latency, tokens, cost estimates).

**Evidence:** **Claims only.** The page shows no benchmarks, test results, or measured numbers. The closest things are unverified descriptive figures — "38.6k stars," "3.3k forks," "1,046 Commits" (repo metadata, not a performance claim) and "Star 38.6k" in the About box. There are *tests* and `playwright.config.ts` folders in the file tree, but the page reports no test results or numbers from them. No latency, token, or cost measurements are presented.

---

## 2. Paritok-4B-v1 (Paritok-official) — https://github.com/Paritok-official/paritok-4b-v1
**Claim:** A "non-destructive compression gateway" proxy between agent and LLM that strips tool-schema bloat, compresses tool results/file reads, and summarizes stale history; "cuts token bills 25% on turn 1 to past 85% in long or saturated sessions, and fits ~3× more turns in the same context window." Powered by an open-source 4B model trained on 45K coding-agent trajectories.

**Evidence:** **The most evidence-heavy page of the set — it reports measured numbers, benchmark tables, and "honest" caveats:**
- **SWE-bench Lite end-to-end eval table:** uncompressed baseline 100.0% quality / 100.0% compression; gpt-4.1-mini 85.6% / 50.2%; gpt-5 93.6% / 61.9%; Paritok-4B-v1 raw 86.5% / 25.7%; line-numbered 89.3% / 27.8%. Resolves "122/300 uncompressed and 109/300 compressed," McNemar p = 0.079.
- **A/B session table** ("same read-only 'find the bug' task… Sonnet"): Turn 1 72,041 vs 75,507 (4.6%); Turn 5 293,389 vs 377,099 (22.2%).
- **Full-stack table:** turn 1 ~25%, turn 5 ~39%, projecting 54%/57%/60%/63% at turns 10/12/15/20 — the page explicitly labels rows past turn 5 as "in-window **projections**."
- **Extractiveness audit:** 92.2% of lines byte-identical, 96.2% identifier/path/number copy on held-out SWE-bench Lite; corpus row 82.3%.
- **Caveats it states itself:** unseen-*instance* not unseen-*repository*; compression "lossy on the wire"; a ~200K context budget caps the quadratic; per-segment measurement excludes gateway skip logic.
- It also cites papers (arXiv 2608.24188; Zenodo DOI 10.5281/zenodo.22043550) and an `eval_model/` folder to reproduce.

Note: several metrics are self-reported and some rows are explicitly projections, but measured tables and statistical tests are shown.

---

## 3. Portkey-AI/gateway — https://github.com/Portkey-AI/gateway
**Claim:** "Blazing fast AI Gateway with integrated guardrails. Route to 1,600+ LLMs, 50+ AI Guardrails with 1 fast & friendly API"; fallbacks, retries, load balancing, timeouts, multi-modal, guardrails, MCP Gateway.

**Evidence:** **Mostly claims.** It states "Blazing fast (<1ms latency) with a tiny footprint (122kb)" and "Battle tested, with over 10B tokens processed everyday" — but no benchmark tables, test results, or measurement methodology are shown on the page. Those are asserted figures, not demonstrated evidence.

---

## 4. QuantumNous/new-api — https://github.com/QuantumNous/new-api
**Claim:** Self-hosted LLM gateway with OpenAI-, Claude-, Gemini-compatible APIs, model routing, access control, usage tracking and cost accounting; protocols table for `/v1/chat/completions`, `/v1/responses`, `/v1/messages`, `/v1beta/models/...`, WebSocket realtime, images/audio, embeddings/rerank.

**Evidence:** **No benchmarks or measured numbers.** It shows feature descriptions, screenshots (explicitly "simulated data"), and repo metadata ("53.4k stars," "6,759 Commits"). No performance, latency, or cost measurements are presented as evidence.

---

## 5. stardog-union/portkey-ai-gateway — https://github.com/stardog-union/portkey-ai-gateway
**Claim:** Fork of Portkey gateway: "Route to 200+ LLMs with 1 fast & friendly API"; caching, fallbacks, retries, timeouts, load balancing, multimodal, plug-in middleware.

**Evidence:** **Claims only, and they differ from the upstream.** It asserts "Blazing fast (9.9x faster) with a tiny footprint (~100kb build)" and "Battle tested over 480B tokens" — with no benchmark, test, or methodology shown. The "9.9x" and "480B" figures are asserted, and they do **not** match the upstream page's "<1ms / 122kb / 10B tokens," which suggests unverifiable/outdated copy.

---

## 6. stardog-union/portkey-gateway — https://github.com/stardog-union/portkey-gateway
**Claim:** Another fork of the Portkey gateway: "Reliably route to 200+ LLMs with 1 fast & friendly API"; caching, fallbacks, retries, timeouts, load balancing, edge-deployment, multimodal.

**Evidence:** **Claims only.** Asserts "Blazing fast (9.9x faster) with a tiny footprint (~45kb installed)" and "Battle tested over 300B tokens." Footprint (45kb) and token count (300B) differ from both the upstream (122kb / 10B) and the other fork (100kb / 480B). No benchmarks, tests, or measured numbers are shown.

---

## 7. theopenco/llmgateway — https://github.com/theopenco/llmgateway
**Claim:** Open-source LLM API gateway: unified OpenAI-compatible API; route to multiple providers (OpenAI, Anthropic, Google Vertex AI, others); API key management; token usage/cost tracking; performance analytics.

**Evidence:** **No benchmarks or measured numbers.** Only feature descriptions, Docker setup, folder structure, and repo metadata ("1.8k stars," "5,584 Commits"). The "Performance Monitoring: Compare different models' performance and cost-effectiveness" is a feature claim, not a shown result.

---

## 8. ThinkWatchProject/ThinkWatch-Lite — https://github.com/ThinkWatchProject/ThinkWatch-Lite
**Claim:** Local gateway for Claude Code, Codex and other AI clients on macOS/Windows/Linux: switch upstreams without editing client config; redact API keys/secrets before they leave; block dangerous tool calls; trace every request with cost/route; route/failover rules; scan MCP servers/skills/hooks.

**Evidence:** **Claims only.** Rich feature description but no benchmarks, test results, or measured numbers. Notably its own disclosure: "The app is not signed by Apple or Microsoft" and "sends no telemetry." Repo metadata ("1.0k stars," "548 Commits") is not performance evidence.

---

## 9. vllm-project/semantic-router — https://github.com/vllm-project/semantic-router
**Claim:** "An open, programmable decision layer for models and compute" — a gateway that selects or combines models per call (mixture-of-models), guided by policy, across local/private/cloud backends; ships decision models (Decision 1.0/2.0/3.0, Vela 1.0/2.0/3.0).

**Evidence:** **Claims plus third-party-index references, but no benchmark table on this page.** It cites "[2026/10/14] d3 ranks #1 on text and vision in the Jev Decision Index, with smaller sizes on the Pareto frontier" and Hugging Face trending placements — these are pointers to external results, not numbers shown here. There is a `paper/`, `bench/`, `perf/`, `e2e/` folder structure but no results displayed. So: **no measured numbers are presented on the page itself.**

---

## 10. vrraj/axiolex — https://github.com/vrraj/axiolex
**Claim:** Centralized, transport-agnostic tool registry — host/discover/execute MCP, A2A, REST and local tools; intent-ranked Top-K retrieval via BM25S + optional ColBERT; normalized single `execute(tool_id, arguments)` contract; namespaces; bearer-token access; management dashboard.

**Evidence:** **Claims plus one cited third-party figure; no benchmark of its own.** It quotes Anthropic (not its own measurement): "Anthropic documented a five-server setup with 58 tools consuming ~55K tokens before the conversation starts, with Jira alone accounting for ~17K tokens." It describes its discovery contract with example relevance scores (e.g., `relevance_score: 0.63`, `bm25_score: 1.46`, `colbert_score: 20.78`) but these are illustrative example payloads, not a published benchmark. There is a `tests/` folder and `make test`, but no test results or measured numbers are shown. Repo shows "0 stars" and "253 Commits."

---

## Summary table

| Tool | Claim | Real evidence on page? |
|---|---|---|
| claude-code-router | Local multi-agent model gateway/control plane | No — claims only |
| Paritok-4B-v1 | Non-destructive compression gateway, 25%→85%+ savings | **Yes** — SWE-bench tables, A/B tables, p-values, extractiveness audit, reproduce scripts; some rows labeled projections |
| Portkey-AI/gateway | Route to 1,600+ LLMs, <1ms, 122kb, 10B tokens/day | No — asserted figures only |
| QuantumNous/new-api | Self-hosted multi-protocol gateway | No — claims only |
| stardog portkey-ai-gateway (fork) | 9.9x faster, ~100kb, 480B tokens | No — asserted only; figures conflict with upstream |
| stardog portkey-gateway (fork) | 9.9x faster, ~45kb, 300B tokens | No — asserted only; figures conflict |
| theopenco/llmgateway | Multi-provider gateway + analytics | No — claims only |
| ThinkWatch-Lite | Local gateway w/ redaction, blocking, tracing | No — claims only |
| semantic-router | Policy-driven model selection layer | No numbers here; points to external "Jev Decision Index" |
| axiolex | Centralized MCP/A2A/REST tool registry | No own benchmarks; quotes Anthropic's 55K-token figure |

**Bottom line:** Only **Paritok-4B-v1** shows actual measured evidence (benchmarks, A/B numbers, tests/statistics). **Portkey and its two forks** assert dramatic "9.9x / <1ms" speed claims with no shown measurement — and the forks' figures conflict with each other and with upstream. All others are feature/marketing claims with no measured numbers on the page.


## 5. Verdict for each tool: keep, maybe or drop for this controller, with one sentence why, and say plainly where the page didn't show enough to decide.

# Verdicts

**Scope limitation up front:** the question says "for this controller," but no controller was specified in the prompt or in the source pages. So I'm evaluating each tool as an AI-gateway/routing layer for coding agents, based only on what each README claims. I have not verified any claims — these are vendor READMEs, not independent tests. Nothing below is a recommendation of fitness for an unnamed controller.

---

**1. Claude Code Router (musistudio/claude-code-router)** — **Keep (provisional)**
It's explicitly a local gateway for Claude Code and other CLI/app agents that adds routing, retries, fallback, and credential pools, which is the core thing a controller layer needs. Caveats the page does not show: no license-compatibility analysis beyond "MIT," no published independent benchmarks, and no evidence of latency or failure behavior under load. Page does not show a date for the README itself.

**2. Paritok-4B-v1** — **Maybe**
It claims 25%→85%+ input-token savings and ~3× more turns, with a drop-in `ANTHROPIC_BASE_URL`/`OPENAI_BASE_URL` swap, which is attractive if cost is the controller's concern. But every number is self-reported from the project's own eval, and the page itself admits its "quality retained" result (89.3%) has p = 0.079, i.e. not statistically significant at 300 instances. Page shows an engine benchmark and roadmap but no independent comparison; I did not check the cited arXiv paper (2608.24188) because it isn't in the source pages.

**3. Portkey-AI/gateway** — **Keep**
Largest feature surface of the set (fallbacks, retries, load balancing, timeouts, guardrails, MCP Gateway, caching) at claimed <1ms overhead, and it's the upstream of the two stardog forks, so it has the most downstream vetting. Page notes Gateway 2.0 is a pre-release and that several features (semantic caching, prompt management) are hosted/enterprise only — so OSS-only deployments get less than the headline list suggests.

**4. stardog-union/portkey-ai-gateway** — **Drop**
This is a fork of Portkey-AI/gateway with 2 stars and 0 forks, so it adds no capability over upstream while adding a trusted-vendor dependency. Page shows no reason to prefer it to upstream; it does not show whether the fork is maintained or diverges.

**5. stardog-union/portkey-gateway** — **Drop**
Same conclusion, weaker evidence: a second fork of Portkey-AI/gateway, 0 stars, and an older README (200+ models, 300B tokens vs upstream's 1,600+ and 10B/day). Page shows a `docker-compose-stardog.yaml`, suggesting a real customization, but does not document what that customization is — so I can't justify keeping it over upstream.

**6. QuantumNous/new-api** — **Maybe**
Strong on multi-protocol translation (OpenAI, Anthropic Messages, Gemini) plus quotas, cost accounting, and access control, which suits a shared/multi-tenant controller. Two things pull it to "maybe": it's **AGPL-3.0** with Section 7 additional terms requiring a preserved attribution notice and a visible link to the original project in modified UIs, and the page repeatedly warns that public/resale use requires filing and licensing obligations. Page does not show controller/agent-launch integration (no equivalent to CCR's agent profiles or Connect), so agent-side fit is unconfirmed.

**7. theopenco/llmgateway** — **Maybe**
Unified OpenAI-compatible API, key management, usage/cost analytics, and Docker self-host are all relevant. But it's AGPLv3 with commercial `ee/` features (full payload retention, custom key configs, shared sessions) behind a paid license, and it explicitly refuses PRs adding providers. Page does not show its reliability behaviors (retries/fallbacks) with the detail Portkey does, so the failover story is not checked.

**8. ThinkWatchProject/ThinkWatch-Lite** — **Keep**
Most directly aimed at this exact use case: connect Claude Code / Codex / opencode once, then switch upstreams without touching client config, with per-request cost and route tracing, secret redaction, and tool-call blocking — and it's MIT with no telemetry. The distinctive value for a controller is relay protection and traceability. Caveat: the page says the app is unsigned by Apple/Microsoft, and cross-upstream consistency checks are heuristics, not verification.

**9. vllm-project/semantic-router** — **Maybe**
It's the most credible project here on routing quality signals (signal-driven decision routing, published papers, Apache-2.0, vLLM backing), and it can serve a decision model on CPU. But it selects/combines *models* rather than being an agent-config control plane, and it's version-churning (v0.5 "Ariadne," migration guide required from v0.4). Page does not show per-client agent configuration management, which is what the controller presumably needs.

**10. vrraj/axiolex** — **Drop (for now)**
It solves a real, well-documented problem (Anthropic's cited ~55K tokens for 58 tools) with intent-ranked Top-K tool discovery across MCP/A2A/REST, which is genuinely complementary. But: 0 stars, 0 forks, 253 commits, a single shared [redacted] with no per-user identity (the page says so itself), and GPL-3.0. Page shows no independent adoption or third-party validation, so it's unproven.

---

## Where the pages did not show enough to decide

Stated plainly, these are gaps rather than findings:

- **"This controller" is undefined.** No page describes your controller's requirements, so every verdict above is inferred. **NOT CHECKED.**
- **Nobody tested these against each other.** No page contains a head-to-head comparison across these ten tools. The only cross-tool comparison anywhere in the sources is Paritok vs. gpt-4.1-mini vs. gpt-5 as compressors — not vs. any of the other gateways. **NOT CHECKED.**
- **Latency/throughput in a coding-agent session.** Portkey claims <1ms and 10B tokens/day; CCR shows no latency figures; Paritok shows only compression cost. None show p95 latency for an actual multi-turn agent workload. **NOT CHECKED.**
- **Which agents each tool actually binds to.** CCR lists Claude Code, Codex, Grok CLI, Kimi CLI, Kilo Code, OpenCode, Pi, ZCode, Claude Design, WorkBuddy. ThinkWatch lists a different, wider set. Paritok lists Claude Code, Cursor, Codex, OpenHands. Portkey/new-api/llmgateway are API-compatible but do not present agent-config management. Axiolex and semantic-router sit at the tool/model-selection layer. I can't map these onto your controller without knowing its target agents. **NOT CHECKED.**
- **License compatibility with your distribution model.** new-api (AGPL + §7 attribution), llmgateway (AGPL + paid `ee/`), axiolex (GPL-3.0) all impose obligations; CCR, Portkey, and ThinkWatch-Lite are MIT; Paritok is Apache-2.0; semantic-router is Apache-2.0. Which of these is acceptable depends on how you ship — not stated in the question. **NOT CHECKED.**
- **Maintenance signal.** Star/fork/commit counts are visible, but no page shows commit recency dates, release cadence, or open-issue triage rates. I won't infer health from star counts. **NOT CHECKED.**
- **Dates.** The source pages contain no publication or retrieval date for any README. The only dated item is Paritok's news log (most recent 2026-08-17, v1.3.8) and semantic-router's news (most recent 2026/12/02, v0.5). So I cannot give you a date per claim as requested — the pages don't show one. **NOT CHECKED.**

