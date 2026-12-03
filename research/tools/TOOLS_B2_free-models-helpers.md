# TOOLS B2 — free models and usage savers (second half)

FOR: Micah · FROM: OpenCode (DeepSeek) · ABOUT: free-LLM-API tools, Zed, OpenResearch, Superpowers and ECC.
Date checked: **2026-12-03**. Rulebook followed: this is a report, not code. Every claim below comes from a repository README, a docs page or the GitHub REST API opened on 2026-12-03. **Nothing was run.** No Termux test, no GitHub Actions test, no model call.

**How to read this file.** Each of the nine links has one section with the same bullets the issue asked for. "Not found" means I looked at the README/docs and could not find a statement either way; it does not mean "impossible". Price is flagged, never used as a reason to reject. The GitHub topic `free-llm-api` had **85 repositories** when I opened it; the five below are the ones that best match a headless, free-model, low-turn pipeline.

---

## A. The five `free-llm-api` picks

| Repository | Why it made the five | Runtime? |
|---|---|---|
| [open-free-llm-api/awesome-freellm-apis](https://github.com/open-free-llm-api/awesome-freellm-apis) | Current directory with OpenCode configs and base URLs | No, a catalog |
| [nejib1/Free-LLM](https://github.com/nejib1/Free-LLM) | Directory plus a real failover router with an OpenCode setup | Yes, Node 18+ |
| [mvalentsev/awesome-free-ai-coding](https://github.com/mvalentsev/awesome-free-ai-coding) | Probe-verified free *coding* agents and models, with dates | No, a catalog |
| [shihabshahrier/freelm](https://github.com/shihabshahrier/freelm) | Free-only library/CLI/proxy with env keys and failover | Yes, Python or Node |
| [0xzr/freellmpool](https://github.com/0xzr/freellmpool) | Provider pool with health, capacity and per-day usage | Yes, Python proxy |

Not selected, for transparency: [amardeeplakshkar/awesome-free-llm-apis](https://github.com/amardeeplakshkar/awesome-free-llm-apis) is CC0 and clear, but its README says **last verified March 2026** and it has no runtime; it lost to the five above on freshness and usefulness. The topic also has several large directories; I picked ones that were either current or had an actual runner.

---

## 1. open-free-llm-api/awesome-freellm-apis

- **What it is, in 1–2 lines.** A structured, machine-readable directory of free LLM APIs: rate limits, context windows, OpenAI-compatible base URLs and one-click configs for Claude Code, Codex, Cursor, Aider and OpenCode. The README says **293+ free LLM APIs from 23 providers**. License: **MIT**. Alive: no GitHub release; last commit **2026-12-03T02:55Z**, a daily sync from freellm.net. The GitHub description still says "134+ ... from 40+ providers", so the README and the repo description disagree; the README is the newer, synced page.
- **Where it can run.** It is a directory plus a website (freellm.net), not a runtime. GitHub Actions headless: not applicable. Termux on Android: not applicable. It is read on any device. How I know: the README is generated from catalog data and shows config snippets; I found no CLI or server.
- **Free models it can use.** It lists free access to OpenCode Zen (`https://opencode.ai/zen/v1`), Google Gemini, Groq, NVIDIA NIM, OpenRouter, Cloudflare Workers AI, Z.ai, Cohere and others. SambaNova is not a claim I found in the five entries I read here, so do not assume it.
- **How it would help our pipeline.** Use it as the catalog when adding a provider to OpenCode or to the runner: it gives the base URL, model ID, context size, card/phone/registration requirement and an OpenCode config path. Copy the idea of a dated, machine-readable provider catalog with a "card required" column, so the runner can pick a free model without Micah researching each sign-up.
- **Overlap.** Complements OpenCode, the phone runner and the research library. It competes only with the other free-API directories; it is not a runner and does not replace OpenCode.
- **Blockers, each with a solution to try.**
  - **Blocker:** catalog data can lag a provider change, and the README and repo description already disagree. **Solution:** treat every entry as a candidate, test it with the real key, and record the date checked in the runner's provider notes.
  - **Blocker:** it is a website/README, not an API the runner can call offline. **Solution:** copy the fields we need into a small local `providers.csv`; do not add a network dependency.
- **Verdict:** **WINNER (reference, not runtime)** — use it to wire the free base URLs and OpenCode configs; it saves lookup time and needs no install.

---

## 2. nejib1/Free-LLM

- **What it is, in 1–2 lines.** A nightly-updated directory of free LLM APIs (**450+ free models from 75 providers** in the README) plus the **Free-LLM Router**, which puts many free keys behind one local OpenAI/Anthropic/Codex/Ollama/MCP-compatible address with automatic failover. License: **MIT**. Alive: router release **v1.4.0 on 2026-11-29**; last commit **2026-12-03T03:00Z**.
- **Where it can run.** The router is **Node.js 18+**, zero dependencies, runs locally and listens on localhost; it can be started with `npx github:nejib1/Free-LLM`. GitHub Actions headless: **likely yes**, because it is a Node CLI with no browser need, but I found no Actions example. Termux on Android: **not found** (the README does not claim Android/Termux). It also has a localhost dashboard, which is web UI for a local process, not a hosted service.
- **Free models it can use.** It stacks Google AI Studio/Gemini, Groq, OpenRouter, NVIDIA NIM, Cloudflare Workers AI, Cohere, Z.AI/GLM, Kilo AI Gateway and Ollama, and says 60+ providers. It has an `opencode` setup command. SambaNova is not in the short list I opened; verify separately.
- **How it would help our pipeline.** This is the closest drop-in to what the runner's manual provider ladder already does: Micah's Gemini/Groq/NVIDIA keys go into one localhost endpoint, and a **429, quota error or outage** switches to the next provider without the agent seeing the failure. It also has a one-command OpenCode setup. Copy the "learn from every answer (speed, failures, rate limits)" idea even if we do not install the router.
- **Overlap.** Complements OpenCode; competes directly with the runner's hand-written provider fallback, and with `freelm`/`freellmpool`. It does not touch the research library.
- **Blockers, each with a solution to try.**
  - **Blocker:** the router stores keys in `~/.free-llm/config.json`; the runner's rule is to read keys only from environment variables. **Solution:** use it on the phone/local lane, or seed the config from secrets in a throwaway home directory and delete it after the run; never commit it.
  - **Blocker:** no Android/Termux statement. **Solution:** test `node`/`npx` in Termux on one issue; if it fails, keep the router in GitHub Actions and use `freelm` on the phone.
  - **Blocker:** third-party routing means prompts pass through the selected provider, not a Free-LLM server; the README says keys and prompts are local. **Solution:** still do not send legal-client data through free providers; keep UCLRCDE to public/made-up data.
- **Verdict:** **WINNER** — the closest ready-made failover over the keys Micah already has, with an OpenCode recipe.

---

## 3. mvalentsev/awesome-free-ai-coding

- **What it is, in 1–2 lines.** A list of legal free LLM APIs and **coding agents**, with free models, free-tier conditions and cards/no-card labels. The README at check time says **123 live offers, 118 need no card, 150 free models, 84 OpenAI-compatible**, with every row probed twice a week. License: **MIT**. Alive: no release; last commit **2026-12-02T20:30Z**; rows are marked verified **2026-11-16 or later**.
- **Where it can run.** It is a static README plus a website; not a runtime. GitHub Actions headless: not applicable. Termux: not applicable. Any browser can read it. How I know: the page is a catalog and its CI badge runs an `update.yml` probe, not a coding agent.
- **Free models it can use.** It lists free coding offers including OpenCode with `mimo-v2.6-flash`, `nemotron-3.5-super-vl-120b-a12b`, `nemotron-3.5-lightning`, `beam-1.0`, `big-pickle` and `deepseek-v4.1-flash`; plus Gemini, Groq and NVIDIA NIM offers. It records SambaNova Cloud as **delisted on 2026-09-23** because the console requires a payment method and purchased credits for first requests, while older docs still describe a no-card free tier; it says new-account free activation is unconfirmed. Micah has a SambaNova key, so test it rather than trusting either page.
- **How it would help our pipeline.** Use it to pick a **current free coding model** for OpenCode and to see which offers need a card. Copy the **probe twice a week and date every row** method into the runner's provider-health step: a free model is not free just because a list says so.
- **Overlap.** Complements OpenCode and the runner; overlaps the other free-API directories. It does not replace the runner or the research library.
- **Blockers, each with a solution to try.**
  - **Blocker:** "free" offers change or require a card; SambaNova is an example. **Solution:** probe with the key the runner will actually use and keep the previous working model as the fallback.
  - **Blocker:** probe results are not a guarantee for our GitHub Actions IP or our phone. **Solution:** use the catalog to shortlist, then test one request per provider from the real runner.
- **Verdict:** **IDEA** — the **dated, probe-verified free-coding catalog** is the thing to copy; there is no code to run.

---

## 4. shihabshahrier/freelm

- **What it is, in 1–2 lines.** A free-only, lightweight **library/CLI/router** for Python and Node that turns free tiers into one OpenAI-compatible client or local `/v1` endpoint, rotates keys, falls back on rate limits/outages/retired models and races a slow provider against the next one. License: **MIT**. Alive: release **v0.5.2 on 2026-10-10**; last commit **2026-10-10**.
- **Where it can run.** Python **>= 3.9** or Node **>= 20**. GitHub Actions headless: **yes in principle** — it is a pip/npm package with `freelm serve` and no server to babysit; the README shows CI and a Docker path. Termux on Android: **not found** (no Android/Termux claim), though the Python requirement is phone-sized. It can also run as a local endpoint for OpenCode.
- **Free models it can use.** Google AI Studio/Gemini, Groq, OpenRouter, Cloudflare Workers AI, Z.AI/GLM, Cohere, Mistral, NVIDIA NIM and Kilo; it also has keyless Kilo/OVHcloud routes, with the warning that keyless routes may log prompts. SambaNova is not in the provider list I opened.
- **How it would help our pipeline.** Best fit for the **headless** side: keys come from environment variables (`FreeLLM.from_env()`), so it matches the runner's "never write keys to a file" rule; `freelm serve` gives OpenCode an OpenAI-compatible endpoint with failover; the README's OpenCode config is concrete. The "race the next provider after ~6 s" and "bench a retired model for an hour" ideas are directly copyable into our runner.
- **Overlap.** Complements OpenCode; competes with Free-LLM Router and freellmpool. It does not touch the research library.
- **Blockers, each with a solution to try.**
  - **Blocker:** it uses one Python runtime dependency and Node >= 20; Actions/phone versions differ. **Solution:** pin the version and test Python 3.12 in Actions first, then Termux.
  - **Blocker:** no SambaNova route in the list, and Micah has a SambaNova key. **Solution:** keep SambaNova in the runner's own OpenAI-compatible ladder, or add it only after checking its `/v1` base URL and model.
  - **Blocker:** keyless routes may log prompts. **Solution:** use them only for non-sensitive tests; for code/legal work use Micah's free keys.
- **Verdict:** **WINNER** — the best headless fit of the five: env-only keys, a library plus a local endpoint, and failover logic worth copying.

---

## 5. 0xzr/freellmpool

- **What it is, in 1–2 lines.** A Python CLI/library/proxy that catalogs **23 LLM providers, 178 enabled chat routes and 443 chat models**, pools the enabled routes behind one OpenAI-compatible endpoint, fails over, tracks local per-day usage and can start keyless when a keyless route is up. License: **MIT**. Alive: release **v0.13.0 on 2026-08-30**; last commit **2026-10-08**. That is the oldest runtime in this batch.
- **Where it can run.** Python; the quickstart was measured on **Linux/Python 3.12**, and it is installable with `pip` or `uvx`. GitHub Actions headless: **likely yes** (CLI/proxy), but no Actions example found. Termux on Android: **not found**. It also has an experimental Anthropic-compatible path and a Tailnet serve mode.
- **Free models it can use.** It catalogs 23 providers including keyless Pollinations, OVHcloud and Kilo Gateway, plus Mistral, Cohere, SambaNova, Z.ai and Ollama Cloud via `.env.example`; OpenCode Zen is cataloged but disabled by default pending opt-in. It lists 178 enabled routes, so the exact free subset must be checked at run time.
- **How it would help our pipeline.** The useful parts are not the 443 models; they are **`freellmpool capacity status`** (which free tiers are usable now) and **`freellmpool providers health`** (live probe), plus local per-day usage. Copy those two ideas into the runner's provider ledger. Its OpenCode plugin (`opencode-freellmpool`, dashboard and routing aliases) is tested but **not published on npm as of 2026-08-29**, so it is a local-file install for now.
- **Overlap.** Complements OpenCode; competes with Free-LLM Router and freelm. It is the only one of the three that explicitly lists SambaNova in its `.env.example`.
- **Blockers, each with a solution to try.**
  - **Blocker:** OpenCode npm packages are unpublished; the README says use repository-local instructions. **Solution:** do not depend on it in the runner yet; wait for the npm release, or copy only the health/capacity CLI ideas.
  - **Blocker:** the newest release is 2026-08-30 and the last commit 2026-10-08, so provider data may be stale. **Solution:** run `providers health` before trusting it; keep a pinned fallback list.
  - **Blocker:** keyless routes may be logged and are low-limit. **Solution:** use them only for non-sensitive smoke tests; use Micah's keys for real work.
- **Verdict:** **IDEA** — keep the capacity/health and per-day-usage concepts; do not adopt the older proxy while its OpenCode plugin is unpublished.

---

## 6. Zed — https://zed.dev/

- **What it is, in 1–2 lines.** A high-performance **desktop code editor** with three agent paths: its native Zed Agent, External Agents over the Agent Client Protocol (ACP, including OpenCode), and Terminal Threads. Source is primarily **GPL-3.0-or-later**, with Apache-2.0 components where marked; the GitHub API reports `NOASSERTION` because the repo has both `LICENSE-GPL` and `LICENSE-APACHE`. Alive: release **v1.31.0 on 2026-12-02**; last commit **2026-12-03**; about 96k stars.
- **Where it can run.** **Desktop/IDE only:** docs list macOS, Windows and Linux. The Linux page requires a Vulkan-capable GPU and glibc **>= 2.31 on x86_64** or **>= 2.35 on aarch64**. GitHub Actions headless: **not found** — I found no headless agent mode. Termux on Android: **not found**, and the glibc/Vulkan requirements point away from Android's bionic/Termux. How I know: the Linux install docs and the Agents docs describe GUI panels and threads, not a command-line agent runner.
- **Free models it can use.** The **Personal plan is $0 forever** and works **with your own API keys or external agents** such as OpenCode; Zed-hosted models are the paid Pro path (Pro is $10/month after a 14-day trial, and the trial uses GPT-6 Luna). So free models are available only through OpenCode as an External Agent, a local model, or a gateway — not as a built-in free model. Price is flagged, not a rejection.
- **How it would help our pipeline.** Directly: very little, because Micah works from Android and this needs a desktop GUI. The idea to copy is the **ACP boundary**: the editor is a thin host, while the external agent (OpenCode) owns auth, model choice and tools. A future phone front-end could use the same split so it can attach to the headless OpenCode agent without copying its provider logic.
- **Overlap.** Competes with any editor/phone UI; complements OpenCode only as a desktop host. It does not replace the runner, and it does not feed the research library.
- **Blockers, each with a solution to try.**
  - **Blocker:** desktop GUI with Vulkan/glibc; Micah is phone-only. **Solution:** do not install; copy the ACP host/agent split if a phone UI is ever built.
  - **Blocker:** Zed-hosted AI is paid; free use means bring-your-own-key or external agents. **Solution:** if a desktop is ever available, run OpenCode as the ACP External Agent and keep the free model config in OpenCode.
- **Verdict:** **LOSER (for this pipeline)** — no headless or Termux path, and its ACP/skills ideas are already what OpenCode provides; nothing to add now.

---

## 7. alphaXiv/OpenResearch — https://github.com/alphaXiv/OpenResearch

- **What it is, in 1–2 lines.** A **local-first research agent harness and workspace**: it runs an existing coding agent (Claude Code, Codex, **OpenCode**, Cursor, Antigravity), lets it search **alphaXiv, OpenAlex, bioRxiv and PubMed**, runs experiments in a git tree, and records runs/logs/metrics/artifacts in a **local SQL database**. License: **MIT**. Alive: release **v0.2.31 on 2026-12-02**; last commit **2026-12-03**; about 8.6k stars.
- **Where it can run.** **Desktop app** for macOS, Windows and Linux, plus a standalone `orx` CLI on macOS/Linux. The Linux app needs **glibc 2.35+**; it offers x86_64 and ARM64 downloads. `orx up` opens a **local dashboard** at `127.0.0.1:4791`. GitHub Actions headless: **not found** — I found no CI/headless job example. Termux on Android: **not found**, and the glibc requirement does not match Termux's bionic libc. How I know: the README and the Install/Agents docs.
- **Free models it can use.** It does not ship a model. It uses **OpenCode's free models** (the docs say OpenCode can "use its free models") or a **local model** through LM Studio, oMLX, Rapid-MLX, Ollama or a custom loopback OpenAI-compatible endpoint. Managed OpenResearch compute is billed from a prepaid balance; flag that, do not reject it.
- **How it would help our arXiv research project and research library.** Two concrete ideas. First, the **literature skill**: `orx install-skills --agent opencode` installs an OpenResearch skill into OpenCode, and the docs say an agent outside the app can drive OpenResearch with it. That could draft paper cards by searching alphaXiv/OpenAlex, then leave the card in our existing `research/library/cards/` format. Second, the **local SQL memory of every paper/experiment** is the same idea as our card index but with hypotheses and run evidence attached; copy the field set, not the whole app.
- **Overlap.** Complements the research library (literature search and paper-to-experiment memory) and complements OpenCode (it hosts OpenCode). It would compete with the library if adopted as the only memory store; it does not compete with the phone runner, and it cannot run on the phone as shipped.
- **Blockers, each with a solution to try.**
  - **Blocker:** desktop/glibc requirement, and Micah is phone-only. **Solution:** try only `orx install-skills --agent opencode` on a Linux helper or inside Actions, or copy the literature prompt into an OpenCode skill; do not install the desktop app on the phone.
  - **Blocker:** it needs an account for managed compute, and analytics are on by default in official builds. **Solution:** work locally with no account; run `orx telemetry off`; never use managed compute for private code.
  - **Blocker:** its memory store is separate from our `cards/` + `status.csv`. **Solution:** make it write cards in `CARD_TEMPLATE.md` format and commit them through a normal PR, so the library stays the source of truth.
- **Verdict:** **IDEA** — copy the **literature skill** and the **paper-to-experiment memory fields**; do not adopt the desktop harness on a phone.

---

## 8. obra/superpowers — https://github.com/obra/superpowers

- **What it is, in 1–2 lines.** A **software-development methodology for coding agents**, shipped as composable skills plus a bootstrap: brainstorming, writing plans, executing plans, TDD, code review, verification and branch finishing. License: **MIT**. Alive: release **v7.0.2 on 2026-11-03**; last commit **2026-11-03**; about 331k stars.
- **Where it can run.** It is a **plugin/skills package**, not a model. The README gives an **OpenCode** install: add `superpowers@git+https://github.com/obra/superpowers.git` to `opencode.json` (V1) or `plugins` (V2, OpenCode **2.0.4+**), restart, then use the native `skill` tool. GitHub Actions headless: **yes in principle**, because it runs inside an OpenCode session that can run headless; the README even shows `opencode run --print-logs` checks. Termux on Android: **not found** (no Android/Termux claim). No desktop or IDE is required. How I know: `.opencode/INSTALL.md` and `docs/README.opencode.md`.
- **Free models it can use.** None of its own. It uses whatever model OpenCode is configured with, including **OpenCode Zen free, NVIDIA NIM, Groq, SambaNova, Gemini free tier or local**.
- **How it would help our pipeline.** It directly targets **fewer paid turns and less rework**: one good `writing-plans` output, then the cheapest `executing-plans` path (inline work, one final review) instead of a long back-and-forth; TDD and `verification-before-completion` catch bad patches before they cost another paid turn. Copy the "small task, inline execution; risky task, subagents" rule. Do **not** turn on the whole methodology for every tiny job: `brainstorming` and subagent-per-task can add turns.
- **Overlap.** Complements OpenCode; competes with ECC's skill catalogue. It does not touch the research library.
- **Blockers, each with a solution to try.**
  - **Blocker:** the plugin needs OpenCode 2.0.4+ and may be pinned in a lockfile/cache. **Solution:** pin `#v7.0.2`, clear the OpenCode package cache if an update is missed, and verify the plugin loads with `opencode run --print-logs`.
  - **Blocker:** mandatory workflows can fire on small tasks and add context/turns. **Solution:** start with only `writing-plans`, `executing-plans`, `test-driven-development` and `verification-before-completion`; skip `brainstorming` for issues that already have a spec.
  - **Blocker:** no Termux claim. **Solution:** trial in GitHub Actions first; only then test the same plugin on the phone runner.
- **Verdict:** **WINNER (trial)** — it is built for OpenCode and its cheapest execution path is exactly the "fewer paid turns" objective.

---

## 9. affaan-m/ECC — https://github.com/affaan-m/ECC

- **What it is, in 1–2 lines.** An **agent-harness performance system**: 72 agents, 328 skills, 99 command shims, hooks, rules, memory, continuous learning ("instincts") and **AgentShield** security scanning for prompts, hooks, MCP config, permissions, secrets and agent files. License: **MIT**. Alive: release **v2.2.3 on 2026-10-01**; last commit **2026-11-20**; about 315k stars.
- **Where it can run.** Core Node.js CLI/installers run on **Linux, macOS and Windows**; optional continuous-learning and orchestration paths may need Bash or Python. The OpenCode target is a **beta built plugin**: `npm install && npm run build:opencode && ./install.sh --profile full --target opencode --enable-hooks`; the README says ECC ships a **subset** of the catalogue for OpenCode. GitHub Actions headless: **yes in principle** (Node 18+ and a checkout), but the OpenCode build plus hooks are extra steps. Termux on Android: **not found**. How I know: the Platform Support table and the "Other agents and editors" install table.
- **Free models it can use.** None of its own; it uses the provider configured in OpenCode, so the same free set as above. No built-in model, no API key.
- **How it would help our pipeline.** The useful, non-redundant pieces are **memory/instincts** (store what worked so the next run needs fewer rediscoveries), **context controls** (session summaries, compaction) and **AgentShield** (scan the runner's prompts, hooks and config for secrets/permissions mistakes). The 328-skill catalogue is not a win by itself: loading it can grow context and cost more free/paid turns.
- **Overlap.** Heavily overlaps Superpowers (planning/TDD/review skills) and OpenCode's own skills. Its distinctive additions are memory/instincts and AgentShield. It is not relevant to the research library.
- **Blockers, each with a solution to try.**
  - **Blocker:** full install is heavy and the OpenCode adapter is beta. **Solution:** use `--profile minimal --target opencode` first; measure context size and turn count before adding hooks.
  - **Blocker:** 328 skills can bloat the prompt and defeat the "fewer turns" goal. **Solution:** copy only `memory-persistence`, `continuous-learning-v2`/instinct and `security-scan` concepts into our own small skills; do not import the whole catalogue.
  - **Blocker:** hooks may need Bash/Python; Termux not claimed. **Solution:** run the trial in GitHub Actions; keep the phone runner on plain OpenCode + a few local skills.
- **Verdict:** **IDEA** — copy **AgentShield, memory and instinct** ideas; do not install the full catalogue while Superpowers already covers planning/TDD.

---

## C. Bottom line for this batch

1. **For the headless runner:** trial **freelm** first (env keys, local `/v1`, failover), then **Free-LLM Router** if we want a dashboard/local phone endpoint. Keep the existing provider ladder until one of them passes a 429/500/timeout test.
2. **For picking free models:** use the **open-free-llm-apis** catalog and **mvalentsev** probe dates. Do not trust a free tier without testing the key we will actually use; SambaNova is the clearest example of a changed status.
3. **For fewer paid turns:** **Superpowers** is the best fit because it is an OpenCode plugin. Use the cheapest `executing-plans` path, not the most thorough one, for routine issues.
4. **For research:** **OpenResearch** is an idea source, not a phone tool. Copy the literature skill and the paper-to-experiment memory fields; keep our card library as the source of truth.
5. **Skip for now:** **Zed** (desktop-only) and the full **ECC** catalogue (heavy, beta OpenCode adapter, overlaps Superpowers). Their useful concepts are ACP, AgentShield, memory and instincts, not the install.
6. **Do not install three routers.** `freelm`, Free-LLM Router and freellmpool solve the same problem; pick one, and only after a fault-injection test.
7. **Everything here is UNTESTED.** The next step is a small, reversible trial with a pass line, not a wholesale migration.

---

## D. Sources — pages and APIs opened

**Metadata (GitHub REST API, 2026-12-03):** `/repos`, `/releases/latest`, `/commits?per_page=1`, `/contents`, `/license` for `open-free-llm-api/awesome-freellm-apis`, `nejib1/Free-LLM`, `mvalentsev/awesome-free-ai-coding`, `amardeeplakshkar/awesome-free-llm-apis`, `0xzr/freellmpool`, `shihabshahrier/freelm`, `alphaXiv/OpenResearch`, `obra/superpowers`, `affaan-m/ECC` and `zed-industries/zed`.

**README/docs opened**
- [free-llm-api topic search](https://github.com/topics/free-llm-api) (85 repositories at check time)
- [open-free-llm-api README](https://github.com/open-free-llm-api/awesome-freellm-apis)
- [nejib1/Free-LLM README](https://github.com/nejib1/Free-LLM) and [router README](https://github.com/nejib1/Free-LLM/blob/main/router/README.md)
- [mvalentsev/awesome-free-ai-coding README](https://github.com/mvalentsev/awesome-free-ai-coding)
- [shihabshahrier/freelm README](https://github.com/shihabshahrier/freelm)
- [0xzr/freellmpool README](https://github.com/0xzr/freellmpool)
- [Zed home](https://zed.dev/), [pricing](https://zed.dev/pricing), [Agents docs](https://zed.dev/docs/ai/agents), [External Agents docs](https://zed.dev/docs/ai/external-agents), [Linux docs](https://zed.dev/docs/linux), [LLM Providers docs](https://zed.dev/docs/ai/llm-providers)
- [OpenResearch README](https://github.com/alphaXiv/OpenResearch), [docs overview](https://openresearch.sh/docs), [Agents & Models docs](https://openresearch.sh/docs/agents)
- [Superpowers README](https://github.com/obra/superpowers), [OpenCode install](https://github.com/obra/superpowers/blob/main/.opencode/INSTALL.md), [OpenCode guide](https://github.com/obra/superpowers/blob/main/docs/README.opencode.md), [LICENSE](https://github.com/obra/superpowers/blob/main/LICENSE)
- [ECC README](https://github.com/affaan-m/ECC), Platform Support and OpenCode install sections in that README

**Pages tried but could not open**
- `https://raw.githubusercontent.com/zed-industries/zed/HEAD/LICENSE` returned **404**. I used the repo's licensing section plus `LICENSE-GPL` and `LICENSE-APACHE` instead; I did not guess a single SPDX value.

**Not verified / left as NOT CHECKED**
- Any Termux behavior for freelm, freellmpool, Free-LLM Router, Superpowers or ECC.
- Any GitHub Actions run of these tools.
- The current free-tier limits of each provider, beyond what each catalog said on 2026-12-03.
- Whether SambaNova still works with Micah's key, given the mvalentsev delisting note.
- Any quality or turn-count gain. All gains are hypotheses until measured.

---

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. If you want one trial, say so and the next step is a single reversible test: install `freelm` or the Superpowers OpenCode plugin in one branch, run one small issue with a free model, and record the number of paid turns and the provider failures. Do not merge the trial until that receipt exists.
