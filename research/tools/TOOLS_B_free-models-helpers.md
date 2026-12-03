# TOOLS B — Free models and usage-saving helpers (first 5 links)

FOR: Micah's APCCS and UCLRCDE pipeline
DATE READ: 2026-12-03
SCOPE: only the first five links from the batch B issue: free-ai-tools, freecode.sh, DeepAI Code, Google AI Studio, JDoodle. The other five links are in a separate issue.

**How to read this.** Every section is based on the project's own README, docs page or product page read on 2026-12-03. Nothing here was run on the phone, in Termux or in GitHub Actions. Metadata for `free-ai-tools` comes from the GitHub REST API; metadata for `freecode` comes from the npm registry; the rest is from the pages named in each section. A missing number is written as "not found" rather than guessed. Prices and limits change; re-check before depending on them.

**One page that did not open as expected.** `https://www.jdoodle.com/subscribe-api` redirected to the JDoodle home page, so the exact free API credit count is still not known. That is stated again in the JDoodle section.

---

## 1. ShaikhWarsi/free-ai-tools

**What it is.** A curated list of free and low-cost AI tools, LLM APIs, IDEs, CLI coding tools and infrastructure, aimed at developers building real AI apps. **License:** MIT (GitHub API license field and the repo LICENSE). **Alive:** 1,126 stars when read; `pushed_at` 2026-10-11; repo `updated_at` 2026-12-01; the README badge says "updated October 5, 2026".

**Where it can run.** It is a document plus a website, not a runtime. It can be read on an Android browser, in Termux, or in GitHub Actions. I know this because the repo's product is the README/website, and the GitHub API lists the homepage as `FreeAiToolsList.vercel.app`.

**Free models it can use.** It catalogs free access to OpenCode Zen (MiniMax M2.5 Free, MiMo V2, Nemotron 3 Super Free, DeepSeek V4 Free, Trinity Large Preview Free), NVIDIA NIM, Groq, Google AI Studio/Gemini free tier, Cloudflare Workers AI, Cerebras and Mistral. It lists SambaNova under "Providers with Trial Credits" ($5, 3 months), not under "Fully Free Providers", and its update notes say SambaNova/Hyperbolic were removed from the free-provider list as trial-only. It also documents a `free-coding-models` CLI that pings 271 models across 25 providers and can auto-configure OpenCode, Goose, Aider and others.

**How it would help our pipeline.** Use it as a shortlist and a cross-check for free fallback providers, not as the source of truth. Concretely: pin the providers Micah already has (NVIDIA NIM, Groq, Gemini free) plus OpenCode Zen free, then try the documented `free-coding-models --opencode --tier S` helper on a phone or helper lane to find a live free model and write the OpenCode config. It does not write or check code itself.

**Overlap.** Complements OpenCode at the provider-selection layer and complements the phone runner by suggesting fallbacks when a free model is down. It does not overlap the research library.

**Blockers and solutions.**
- The list is a snapshot and has already removed wrong or dead entries. Solution: verify each shortlisted provider in its own console and record the check date in the repo.
- "Free" and "trial credit" are mixed in the same page. Solution: copy only the "Fully Free Providers" rows into our config; treat trial rows as one-off capacity.
- Some providers require phone verification or a card. Solution: start with the accounts Micah already has; add nothing that needs a new card.
- It is a list, not an integration. Solution: turn the chosen rows into a small provider table in the repo with model, free limit, auth method and data policy.

**Verdict: WINNER.** Use it as a maintained reference and shortlist for free model/fallback choices, with every quota re-verified at the provider.

---

## 2. freecode.sh

**What it is.** A free AI coding agent that runs in the browser, as a desktop app and in a terminal, with no API key, subscription or credit card; inference is sponsor-funded. **License:** proprietary service; the npm package `freecode-sh` is marked `UNLICENSED` and npm metadata shows no repository. **Alive:** npm latest `0.1.0-rc.1944`, published 2026-11-21; npm package created 2026-08-06.

**Where it can run.** The web app works in an Android browser. The terminal CLI is documented only for Apple silicon Macs and Windows x64, with Node.js 22.18+, and requires `freecode login`. The desktop app is documented for macOS Apple silicon, Windows x64, Ubuntu/Debian x64, Arch x64 and portable Linux x64. No Linux arm64, Termux or Android build was found, and no headless/CI mode was found. I know this from the `/download`, `/docs/desktop` and `/docs/terminal-install` pages.

**Free models it can use.** The home page shows DeepSeek 4.1 10-17 as the default model and Gemini 3.8 Flash as the second model, both at `$0.00` to the user. No user API key is needed. Limits: a guest gets one browser trial project with up to three prompts; a signed-in user gets a personal daily allowance that resets at midnight UTC, and the number of prompts varies with task size.

**How it would help our pipeline.** It is a usable free second coding agent on the phone when Micah wants a quick explain/fix/build without spending a paid ChatGPT/Codex turn. The idea worth copying is the sponsor-funded free inference pool with a daily reset: a free lane for small, non-urgent work, separate from the paid lane. It cannot be wired into `/oc` or the Termux runner because there is no API or headless mode.

**Overlap.** Competes with OpenCode as an interactive coding agent, but does not replace it as a headless provider. Complements the pipeline only as a manual phone fallback. No overlap with the research library.

**Blockers and solutions.**
- Documented CLI/desktop platforms are macOS and Windows, plus Linux x64; no Linux arm64/Termux. Solution: use the web app on Android for manual work and watch for a Linux arm64 build; do not put it in Actions.
- No API or headless mode. Solution: use it as a manual fallback, not a pipeline dependency; copy the sponsor-funded daily-allowance idea.
- Proprietary service and data processing. Solution: keep secrets, client material and privileged legal text out; use public or sample code.
- Daily allowance can run out. Solution: reserve it for small tasks and use the documented reset only when it matters.

**Verdict: IDEA.** Save the sponsor-funded daily-limit model and use the web app as a manual phone fallback; there is no headless path to adopt.

---

## 3. DeepAI Code (deepai.org/chat/ai-code)

**What it is.** DeepAI Code is a free, ad-funded AI coding agent that works in a local project: it reads files, edits them and runs commands for review. **License:** proprietary app and service; no open-source license is offered on the page. **Alive:** the page's settings panel shows app version `v1.3.0`; no release date or public repository/commit date is shown on the page.

**Where it can run.** It is a desktop GUI app. Downloads are listed for macOS (Apple silicon and Intel), Windows x64/arm64, and Linux x64/arm64 as AppImage and `.deb`. The Linux arm64 builds target Linux, not Android/Termux; no Android build was found. No headless, CLI or CI mode was found, and the FAQ says DeepAI Pro includes API access for DeepAI products "except DeepAI Code". I know this from the download list and the FAQ on the page.

**Free models it can use.** The page says 28 models from 13 labs, of which 11 are unmetered and 17 use "Theos". Free account: up to 250 Theos/day; Pro adds 200 Theos/day, and unused Theos do not carry over. Example costs shown: Claude Fable 5.2 ~20 Theos, Claude Opus 5.5 ~15, GPT-6.2 Astra ~40, DeepSeek V4.1 Flash 1017 ~2. The unmetered list includes Claude Haiku 5.5, GPT-6 Luna, GLM 5.3 Flash, DeepSeek V4.1 Flash 1017, MiMo 2.6 Flash, Qwen 3.8 Flash, MiniMax M3.1 Flash, Muse Ember, MiMo 2.6 Pro, Glyph Cluster and DeepAI Cyber. It can also connect ChatGPT, Claude, Cursor, Grok, OpenCode and Antigravity accounts, with usage counted against those plans.

**How it would help our pipeline.** If Micah had a Linux ARM desktop or VPS, the unmetered DeepSeek/Qwen/MiMo models could do free coding work without touching the paid ChatGPT/Codex limit. On the phone-only setup, it cannot run in Termux or Actions. The idea to copy is the "unmetered model pool": classify easy tasks so they always go to a model that never spends quota, and reserve metered frontier models for hard work. A second idea is connecting existing plans, but that would spend the already-tight ChatGPT/Claude quota, so it is not a saving for us.

**Overlap.** Competes with OpenCode as an interactive agent. Complements the pipeline only if a Linux ARM desktop exists; no overlap with the phone runner or research library.

**Blockers and solutions.**
- No Android/Termux or headless mode. Solution: use it only on a desktop if one appears; otherwise copy the unmetered-pool routing idea.
- The free 250 Theos/day is quickly spent by frontier models. Solution: stay on the 11 unmetered models for routine work.
- Connecting ChatGPT/Claude would consume those plans. Solution: do not connect the 91%-used ChatGPT/Codex account; treat it as a separate free lane.
- Ads and code are sent to models. Solution: no secrets or privileged legal text; use sample or public code.

**Verdict: IDEA.** Copy the unmetered-model routing concept; the app itself cannot run on the phone or in Actions.

---

## 4. Google AI Studio / Gemini API

**What it is.** Google AI Studio is the web console for the Gemini API; the Gemini Developer API is the headless HTTP/SDK path. **License:** proprietary Google service, not open source; use is governed by Google's terms and the Gemini API additional terms. **Alive:** living documentation; no release date or commit date is shown on the pages read.

**Where it can run.** The API can run headless from GitHub Actions and from Termux on Android, because it is reached over HTTP with an API key. AI Studio itself is web-only. I know this from the Gemini API rate-limit and pricing docs, which describe project-scoped API keys and quotas. Sign-in age: AI Studio requires the Google Account user to be 18 or older. If the account is under 18 or unverified, AI Studio redirects to the age-requirements section; the fix is to correct the birthday, complete Google age verification, and make the ID date of birth match. Workspace for Education accounts need an administrator to mark the account as 18+. Some free-tier projects and accounts with unusual activity must also complete QR-code mobile verification with an Android phone or iPhone, or set up billing to use the paid tier without that verification.

**Free models it can use.** The pricing page says the Free tier gives limited access to certain models, free input and output tokens, AI Studio access, and content used to improve Google's products. On the pages read, Gemini 3.8 Flash, Gemini 3.6 Flash, Gemini 3.5 Flash-Lite and Gemini 4 Hydrogen are listed as "Free of charge" on the Free tier. Gemini 4 Carbon, Gemini 4 Neon and Gemini 4 Argon are listed as not available on the Free tier; Gemini 4 Live and Gemini 4 Live Translate show free-of-charge input/output. Rate limits are applied per project, not per API key; RPD quotas reset at midnight Pacific; the Free tier has no spend-based rate limit; per-model limits vary and can be viewed in AI Studio.

**How it would help our pipeline.** It adds a genuinely free, headless provider that can be called from Actions or Termux without a desktop. Use Gemini 3.8 Flash or 3.5 Flash-Lite for cheap high-volume work: commit-message drafting, issue classification, summarizing public paper abstracts for the research library, and short planning/checking passes before a paid turn. Keep the hard build and any privileged legal text on OpenCode or a paid model. The Free tier's data-use rule is the reason to separate projects and data classes.

**Overlap.** Complements OpenCode as another provider, complements the phone runner as a helper lane, and could help the research library with public-data summaries. It does not replace the repo's tests or the phone runner.

**Blockers and solutions.**
- Age requirement: 18+, with possible ID/age verification. Solution: verify the birthday and age on the Google Account; use the Android phone for QR verification if asked; a Workspace admin must mark the account 18+ if that applies.
- Free-tier content is used to improve Google's products. Solution: use a separate Google Cloud project and API key for public/synthetic text only; never send client or privileged legal material on the Free tier; use the Paid tier for sensitive data.
- Frontier Gemini 4 models are not on the Free tier. Solution: use the free Flash/Flash-Lite/Hydrogen models for low-risk work and fall back to OpenCode or paid models for hard tasks.
- Per-project quotas and 429s. Solution: one project per pipeline, exponential backoff, and a fallback chain to Groq, NVIDIA NIM or OpenCode Zen.
- API-key handling. Solution: store the key in GitHub Actions secrets or Termux environment variables, never in the repo or logs.

**Verdict: WINNER.** Add the free Gemini API as a headless helper lane for public/synthetic work, with the data-training and age checks treated as hard rules.

---

## 5. JDoodle

**What it is.** JDoodle is an online IDE and compiler platform with 114 languages, frameworks and databases, plus a Compiler API that runs one program in a fresh sandbox and returns stdout, stderr, CPU time, memory and exit status. **License:** proprietary service; no open-source license or public repository is offered on the pages read. **Alive:** the home page carries a 2026 copyright; no release or commit date is shown; the mobile app is described as 4.8/5 with 50,000+ downloads. No public repo/commit date was found.

**Where it can run.** The IDE runs in an Android browser; native mobile apps exist for Android and iOS; the Compiler API is REST/WebSocket and can be called from GitHub Actions or Termux. The AI helper is a web/app feature; no headless AI endpoint was found. The API is an execution service, not a model host. The exact free API credit count is not shown on the pages I could open: `/subscribe-api` redirected to the home page, so I am not guessing it.

**Free models it can use.** None published: JDoodle is not a model provider and the pages read do not name the model behind JDoodle AI. Free IDE limits: 1,000 code executions per day, 114 languages, 100 saved projects, no card. AI allowance: the pricing page says students keep the Free AI allowance of 15 a day; paid plans list 50 AI credits/month (Student, $5/mo) and 150 AI credits/month (Pro, $15/mo). The Compiler API page says one run costs one credit and there is a free tier to build against, but the free API credit number is not on the pages read.

**How it would help our pipeline.** The useful idea is the disposable remote sandbox: post one program, get stdout/stderr/CPU/memory/exit status, no host to maintain. That could let the phone runner verify a single-file snippet in a language the phone does not have installed. It is not a way to run the repo's test suite, because the API runs one script rather than a checkout. For code checking, JDoodle AI is a manual web/app tool, not a headless agent.

**Overlap.** Overlaps the phone runner's test job; complements it only for one-off language checks the phone cannot run. No overlap with the research library.

**Blockers and solutions.**
- Free API credit count is unpublished on the pages read. Solution: check the API docs/console or contact support before designing around it; keep it out of the critical path until known.
- Single script per run, no repo checkout. Solution: use it only for snippet smoke tests; keep repo tests on the phone runner.
- JDoodle AI is not headless. Solution: treat it as a manual phone tool, not a pipeline dependency.
- API key and client secret must be stored. Solution: use Actions secrets or Termux environment variables; never commit them.
- It can duplicate what the phone already does. Solution: only adopt it for a language/toolchain the phone genuinely lacks; otherwise skip.

**Verdict: IDEA.** Save the disposable-sandbox-per-run pattern for one-off checks, but do not adopt it now because the phone runner already covers our repo tests.

---

## Summary

| # | Link | Headless in Actions/Termux? | Verdict |
|---|------|-----------------------------|---------|
| 1 | free-ai-tools | Not a runtime (docs) | WINNER — reference/shortlist |
| 2 | freecode.sh | No (web/manual; mac/win CLI) | IDEA — sponsor-funded daily lane |
| 3 | DeepAI Code | No (desktop GUI) | IDEA — unmetered-model routing |
| 4 | Google AI Studio / Gemini API | Yes (HTTP API) | WINNER — free helper lane |
| 5 | JDoodle | API yes, AI no | IDEA — disposable sandbox pattern |

**Smallest next moves.**
1. Add a provider table to the repo with free limits and data rules for GPU/Gemini/OpenCode Zen; verify each in its console.
2. Add Gemini 3.8 Flash or 3.5 Flash-Lite as a fallback provider for public/synthetic helper work, with a separate key and no privileged legal text.
3. Copy the "unmetered model first" rule into task routing when a free provider table is added; it needs no new account.
