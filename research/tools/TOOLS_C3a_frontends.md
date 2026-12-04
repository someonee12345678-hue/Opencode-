# TOOLS C3a — open-source chat frontends and app builders

FOR: Micah · FROM: OpenCode · ABOUT: LibreChat, Open WebUI memory, Adorable, Open-Laudable, Libra and Lovable Labs.
Date checked: **2026-12-04**. Rulebook followed: this is a report, not code. Every claim below comes from the project's own README, docs page, pricing page or commit/release feed opened on 2026-12-04. **Nothing was run.** No Termux test, no GitHub Actions test, no model call, no self-host.

**How to read this file.** Each of the six listed links has one section with the bullets the issue asked for. "Not found" means I looked at the README/docs and could not find a statement either way; it does not mean "impossible". Price and ToS are flagged, never used as a reason to reject. The GitHub REST API was rate-limited from this runner, so repository dates come from each repo's own `commits.atom` / `releases.atom` feed and from the page opened at check time, not from guessed metadata.

**The short version for the objective:** only **LibreChat** and **Open WebUI** are actual chat frontends. The other four are Lovable-style app builders or the company behind them. The app builders cannot supply UCLRCDE's accounts, forced memory, global-rule injection or per-user keys; their value is a deployment or local-first pattern to copy, not a base.

---

## 1. LibreChat — https://github.com/LibreChat-AI/LibreChat

- **What it is, in 1–2 lines.** A self-hosted, multi-user AI chat platform: one interface over OpenAI, Anthropic, Google, AWS Bedrock, local models and any OpenAI-compatible endpoint, with Agents, Subagents, MCP, Skills, Projects, RAG/files, web search, code interpreter, memory and an admin panel. License: **MIT**. Alive: release **v0.8.9 on 2026-11-17**; commits on **2026-12-03**; about **47.8k stars** and **9.9k forks**. The README's own "What's New in v0.8.9" lists Chat Projects, account protection, Agent Channels (beta), background responses and BYOM (highly experimental).
- **Where it runs.** **Self-host on a server or free-tier host.** The README shows **Railway** and **Sealos** deploy buttons, and the docs support Docker, npm and a Helm chart. It is a server web app, so the phone is a **browser client**; I found **no native Android app** and **no Termux claim**. Free tier: LibreChat itself is free under MIT; the model provider's free tier is a separate thing. I found **no hosted LibreChat free tier** on its pages. A free Railway/Sealos allowance is not stated in the README, so do not assume one.
- **How it would help UCLRCDE.** This is the closest match to the frontend objective:
  - **Accounts:** every user signs in; the docs say email + password works out of the box, with optional Google/GitHub/Discord/Apple/OIDC/SAML/LDAP, 2FA and passkeys.
  - **Per-user keys:** a custom endpoint can set `apiKey: 'user_provided'`, which asks each person for their own key and stores it **encrypted**; `baseURL: 'user_provided'` lets each user point at their own gateway. It also supports **NVIDIA NIM, Groq, Gemini and OpenCode Zen** as OpenAI-compatible custom endpoints, which matches the existing free lane.
  - **Forced automatic memory:** the memory config has exactly the two switches UCLRCDE needs. `personalize: false` means **users cannot opt out**, and `agent.enabled: true` runs a separate memory agent that reviews the last `messageWindowSize` messages and saves facts automatically. This is the only tool in this batch that documents both.
  - **Main-brain RAG:** the RAG API and file library can sit in front of the database, though UCLRCDE would still need its own retrieval/proof layer.
  - **Global rules:** the closest native path is a **shared Agent or preset with instructions**, which can be made the default; I found **no single instance-wide "prefix every prompt" setting**. A small fork or a thin custom endpoint/proxy is the honest route to a truly forced global prompt.
  - **Offline backup:** the README lists **Import & Export Conversations**, including JSON and Markdown export, which gives a backup route without inventing one.
- **Overlap.** Competes directly with **Open WebUI** as the frontend. Complements OpenCode/the phone runner (it is a UI, not a builder) and complements the UCLRCDE main brain. It does not replace APCCS's builder-bot control panel.
- **Privacy.** Self-hosted data lives in your own database (MongoDB) and file store, so case files stay on infrastructure Micah controls **if he hosts it**. Prompts still leave for whichever model provider is selected, and free provider tiers may train on content. Per-user keys are encrypted **on the server**, not kept on the user's device — that is different from "keys stay on their device". Any hosted LibreChat deploy moves everything to that host.
- **Blockers, each with a solution to try.**
  - **Blocker:** no single global prompt prefix, only per-agent/preset instructions. **Solution:** put the UCLRCDE rules in one shared default Agent and a custom endpoint proxy; fork only the injection point if the proxy is not enough.
  - **Blocker:** `user_provided` keys are stored encrypted server-side, not device-only. **Solution:** run one LibreChat instance per user on their own device/lane, or accept server-encrypted keys after an explicit trust decision; do not claim "keys never leave the device".
  - **Blocker:** memory auto-extraction needs a second model call on every request. **Solution:** point the memory agent at the cheapest free lane (Gemini Flash-Lite, Groq or NVIDIA NIM) and lower `messageWindowSize`/`maxInputTokens`.
  - **Blocker:** full stack needs Docker + MongoDB and is not a phone install. **Solution:** run the server on a small host or the README's Railway/Sealos path; use the phone browser as the client.
  - **Blocker:** the UI is responsive web, not a native phone design. **Solution:** test at phone width first; if it is too dense, wrap the same instance as a PWA or build a thin phone shell over its API rather than forking the whole UI.
  - **Blocker:** real case files are not allowed until encryption is decided. **Solution:** keep UCLRCDE on public/synthetic data; add per-user encryption before any file upload.
- **Verdict:** **WINNER (base)** — the only option here that already has email accounts, encrypted per-user provider keys and a documented way to force automatic memory.

---

## 2. Open WebUI — memory docs — https://docs.openwebui.com/features/chat-conversations/memory/

- **What it is, in 1–2 lines.** Open WebUI is a self-hosted chat frontend for local and hosted models; the linked page is its **Memory & Personalization** system. Each memory is a short note split into **User** facts (always injected, up to a budget) and **Context** facts (retrieved by meaning from the last seven messages and by path), with optional `add_memory`, `update_memory`, `replace_memory_content`, `delete_memory`, `search_memories`, `list_memories`, `list_memory_paths` and `read_memory_path` tools. License: **Open WebUI License** — BSD-3-Clause through **v0.6.5**, and from **v0.6.6** a branding-protection clause: you may not remove the branding unless you have **50 or fewer users in any 30-day period**, are a substantive contributor with written permission, or hold an enterprise licence. The docs state plainly that v0.6.6+ is **not an OSI-approved open-source licence**. Alive: release **v0.13.5 on 2026-11-25**; commits on **2026-11-25**.
- **Where it runs.** **Self-host**: Docker is "officially supported and recommended"; Python 3.11/3.12 and Kubernetes are also supported. The quick-start lists **macOS, Linux (x86_64 and ARM64, including Raspberry Pi and DGX Spark) and Windows**; production is Linux. The phone is a **browser client**; I found **no Android/Termux claim**. Free tier: the quick-start shows a **self-hosted** install only, and I found **no hosted free tier** on that page. The software itself is free to self-host; model calls are separate.
- **How it would help UCLRCDE.** The memory design is the thing to copy even if LibreChat is the base:
  - **User vs Context** is a clean split for "always-on rules/preferences" versus "case/project facts", and it maps to UCLRCDE's global rules plus main-brain retrieval.
  - **Character budgets** (`MEMORIES_USER_CHAR_LIMIT`, `MEMORIES_CONTEXT_CHAR_LIMIT`, both default 2000) stop memory from silently eating the context window.
  - **Admin controls:** `ENABLE_MEMORIES` is on by default, and per-role/per-group `USER_PERMISSIONS_FEATURES_MEMORIES` can close every memory route; the server checks permission on each request, so a client cannot opt itself back in.
  - **Background review** (`ENABLE_MEMORY_BACKGROUND_REVIEW`, default off) is an opt-in automatic reviewer every `MEMORIES_REVIEW_INTERVAL_TURNS` turns (default 10).
  - **Path grouping** (e.g. `work/website`) is a useful index for UCLRCDE's topic areas.
  - **Multi-user:** the quick-start's `WEBUI_AUTH=False` is explicitly **single-user mode**, so multi-account mode is the default when auth is on. I did not verify the email-login flow on this page, so do not quote it as email-specific.
- **Overlap.** Competes directly with **LibreChat**. Complements the UCLRCDE memory design and the main-brain index. It is not an app builder and does not touch APCCS.
- **Privacy.** Memories are stored **locally in the Open WebUI database** and scoped to the account; the docs say they are not shared with other users by default and can be cleared at any time. Model calls still send the selected memories to the provider, and the docs warn that Context memories are injected on every turn unless `ENABLE_MEMORY_SYSTEM_CONTEXT` is off. A local database full of personal facts needs its own encryption and backup.
- **Blockers, each with a solution to try.**
  - **Blocker:** memory is **not forced** — users can turn the Memory switch off, and the design deliberately gives them control. **Solution:** if forced memory is a hard requirement, use LibreChat's `personalize: false`, or patch Open WebUI; do not pretend the default is forced.
  - **Blocker:** autonomous memory quality depends on the model, and the docs say very small models struggle. **Solution:** use a free model with solid tool calling (Gemini 3.5 Flash-Lite, Groq or a mid-size local model) and keep the memory prompts small.
  - **Blocker:** memory needs a working embedding model and vector store; the slim image needs an external embedding engine and PostgreSQL/pgvector. **Solution:** use the standard image for a first test, or configure pgvector before promising memory.
  - **Blocker:** branding licence above 50 users. **Solution:** keep the branding (free at any internal scale), or fork **v0.6.5**, which is pure BSD-3.
  - **Blocker:** no Termux/Android install. **Solution:** host on a Linux box and use the phone browser; do not plan a phone-native server.
- **Verdict:** **WINNER (alternative base and memory reference)** — the best documented memory model in the batch, but it leaves opt-out in the user's hands, so LibreChat wins on "forced".

---

## 3. freestyle-sh/Adorable — https://github.com/freestyle-sh/adorable

- **What it is, in 1–2 lines.** "Open Source Lovable": a conversational AI app builder that writes, edits and runs a Next.js app inside a real Linux VM, with live preview, terminal, one-click publishing and rollback. Every project is a **dev VM** (agent edits, hot-reload preview) plus a **production VM** (serves the built app), both on **Freestyle** VMs; project metadata and conversations are JSON under `/adorable` on the dev VM, with no database. License: **MIT**. Alive: last commit **2026-08-25** (about three months before this check); **841 stars**, **321 forks**; no releases in the feed.
- **Where it runs.** The Adorable **server** is Node/Next.js and can be self-hosted, but the actual app work runs on **Freestyle VMs**, so a `FREESTYLE_API_KEY` is required, plus an `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` (or a key entered in the UI). The UI is a web app, so the phone can use it in a browser; I found **no Android/Termux claim**. Free tier, from Freestyle's pricing page today: **Free $0 forever**, up to **10 concurrent VMs**, **10 saved VMs**, **200 vCPU-hours/month**, **400 GiB-memory-hours/month**, **60,000 GiB-storage-hours/month**, **50 GB/mo data transfer**, with **persistent VMs ✗** and **persistent snapshots ✗**. Hosting of Adorable itself is not a Free-tier item; the free limits are Freestyle compute.
- **How it would help UCLRCDE, APCCS or the research library.** Not as a chat frontend: it has no accounts model, no forced memory and no global prompt service. The idea worth copying is the **dev/prod VM pair with snapshots**: every publish keeps a snapshot, and a rollback boots a throwaway VM from it. That is a clean model for previewing a UCLRCDE change, publishing it, and rolling back a bad rules or card update. The **base snapshot** trick (pre-compiled dev server restored from a memory snapshot) is also a useful pattern for a fast phone-sized preview.
- **Overlap.** Competes with **Open-Laudable, Libra and Lovable** as an app builder. It does not compete with LibreChat/Open WebUI, and it does not feed the research library. It could complement the phone runner only as a publishing target.
- **Privacy.** Code, project conversations and metadata live on the **dev VM at Freestyle**, and the published app lives on a **production VM at Freestyle**. LLM prompts go to **OpenAI or Anthropic** (or whatever key is entered). That puts source and prompts on a third party's servers; real case files must not go near it until encryption and a data-processing decision exist.
- **Blockers, each with a solution to try.**
  - **Blocker:** the Free plan has **no persistent VMs or snapshots**, which is exactly what Adorable's permanent-project design relies on. **Solution:** pay for Hobby ($50/month + usage) only if this becomes the chosen builder; otherwise run the idea locally and do not depend on Free persistence.
  - **Blocker:** only OpenAI and Anthropic are listed, not the free NVIDIA/Groq/Gemini lanes. **Solution:** put a local OpenAI-compatible gateway (or a small proxy) in front of the free lane, or fork the provider list.
  - **Blocker:** Freestyle is a third party for code and prompts. **Solution:** use only public/synthetic data; no case files.
  - **Blocker:** last commit is 2026-08-25. **Solution:** pin a commit, read the diff, and expect to maintain it yourself.
  - **Blocker:** the phone is a browser client, not a native app. **Solution:** use the responsive web UI, or copy the preview/publish API into a phone shell later.
- **Verdict:** **IDEA** — copy the **dev/prod snapshot-rollback** pattern; it is not the UCLRCDE frontend and its Free tier does not cover persistent projects.

---

## 4. ishandutta2007/Open-Laudable — https://github.com/ishandutta2007/Open-Laudable

- **What it is, in 1–2 lines.** A **local-first Electron desktop AI app builder** positioned as an alternative to Lovable, v0 and Bolt: natural-language prompt to a React/TypeScript app, hot reload, Supabase or SQLite, and bring-your-own keys for OpenAI, Anthropic, Gemini and Ollama. License: **Apache-2.0**. Alive: last commit **2026-09-08**; **57 stars**, **20 forks**; no releases. The source tree carries `packages/@dyad-sh` and `DYAD_ENGINE_URL`/`DYAD_GATEWAY_URL`, so it appears to be a **rebrand or fork of Dyad**; treat it as a fork to audit, not a from-scratch project.
- **Where it runs.** **Desktop only**: Electron with **Node.js v20+** and **npm v11+**; install with `npm install` and `npm start`. It is local, so the machine is the host. I found **no Android/Termux path** and **no headless GitHub Actions mode**. Free tier: the README's comparison table says **"100% Free"** and **"Unlimited (Local execution, no credit caps)"**; the cost is your own model usage. There is no hosted plan to quote.
- **How it would help UCLRCDE, APCCS or the research library.** It cannot serve UCLRCDE's frontend: no accounts, no forced memory, no server-side multi-user, no global rules. The idea to copy is the **local-first, no-credit, BYO-key** model: everything stays on the machine, keys are supplied by the user, and the app talks to SQLite/Supabase only when asked. That is a useful shape for an **APCCS offline builder** and for the "offline backup route" objective.
- **Overlap.** Competes with **Adorable, Libra and Lovable** as a builder. It does not compete with LibreChat/Open WebUI and does not feed the research library. It somewhat overlaps the phone runner's local-authoring role.
- **Privacy.** By design everything runs locally; prompts only leave for the model provider the user chooses. The `.env.example` puts keys in a plaintext `.env` (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `GITHUB_TOKEN`), which is **not** device-keychain storage. Local project files can include sensitive material, so disk encryption and backups still matter.
- **Blockers, each with a solution to try.**
  - **Blocker:** Electron does not run natively on Android. **Solution:** do not install it on the phone; run it on a helper machine, or copy the local-first/SQLite pattern into a phone-capable tool.
  - **Blocker:** plaintext `.env` keys. **Solution:** never commit `.env`; use the OS keychain or an environment-injected secret if it is ever used beyond a scratch project.
  - **Blocker:** it looks like a Dyad rebrand and the last commit is 2026-09-08. **Solution:** diff against upstream Dyad, pin a commit, and prefer the upstream if it is healthier.
  - **Blocker:** generated apps are opinionated React/Vite; not a drop-in for UCLRCDE. **Solution:** use it for a public prototype only, not the production frontend.
- **Verdict:** **IDEA** — keep the **local-first, no-credit, BYO-key** pattern for APCCS/offline work; it is not a phone frontend and not a UCLRCDE base.

---

## 5. nextify-limited/libra — https://github.com/nextify-limited/libra

- **What it is, in 1–2 lines.** "The open-source V0/Lovable alternative": a Cloudflare-native full-stack app builder that turns natural-language prompts into React/Next apps, with a cloud IDE, hot-module preview, GitHub sync, OAuth accounts, Stripe subscriptions and one-click deployment to Cloudflare Workers. License: **AGPL-3.0**. Alive: last commit **2025-09-24** (about 14 months before this check); **1.7k stars**, **281 forks**, 28 commits; no releases. The README says "production-ready", but the commit history says it has been dormant since September 2025.
- **Where it runs.** **Self-host, but on Cloudflare.** The README says "Libra is built entirely on Cloudflare": Workers, Durable Objects, Browser Rendering, Workers for Platforms, KV, D1, Hyperdrive, R2, Queues, Workflows, AI Gateway, Images and Turnstile, plus **Neon PostgreSQL**, **E2B or Daytona** sandboxes and **Stripe (required)**. Local development needs **Node 20+/Bun 1+**, but the deploy target is Cloudflare. The hosted **libra.dev** offers Free, Professional, MAX and Enterprise plans, but the docs page gives **no numeric free limits**, so I will not invent one. Phone: browser only; I found no Android/Termux path.
- **How it would help UCLRCDE, APCCS or the research library.** Not as the chat frontend: no forced memory, no global-rule service, no per-user key model. The idea worth copying is **Workers for Platforms + a dispatcher**: each user's app is an isolated Worker behind one routing layer. That is a plausible way to give every UCLRCDE user an isolated deployment without a separate server, and it is a genuinely different pattern from the other builders.
- **Overlap.** Competes with **Adorable, Open-Laudable and Lovable** as a builder. It does not compete with LibreChat/Open WebUI. The Cloudflare isolation idea could complement a future UCLRCDE deployment.
- **Privacy.** The hosted service keeps data on Libra's infrastructure; self-hosting puts code and builds on **Cloudflare, Neon, and E2B/Daytona**, with **Stripe** handling billing. Prompts go to the configured AI provider (Claude, OpenAI, Gemini, DeepSeek). Real case files would cross several third parties.
- **Blockers, each with a solution to try.**
  - **Blocker:** dormant since 2025-09-24. **Solution:** fork and pin, or treat it as a reference only; do not build on it expecting upstream fixes.
  - **Blocker:** AGPL-3.0 with a network-service clause. **Solution:** if forked for a hosted service, publish the modified source; if that is not acceptable, copy only the architecture idea.
  - **Blocker:** many Cloudflare/Neon/E2B pieces, some paid, and Stripe is required. **Solution:** a first test would have to replace or stub Stripe and verify which Cloudflare products have usable free allowances; the docs do not state them.
  - **Blocker:** not a phone-runnable app. **Solution:** deploy from a browser, use the phone only as a client.
  - **Blocker:** AI keys and prompts leave the device. **Solution:** keep to public/synthetic data; no case files.
- **Verdict:** **IDEA** — save the **per-tenant Cloudflare Workers isolation** pattern; the project is dormant and AGPL, so it is not a base to fork lightly.

---

## 6. lovablelabs — https://github.com/lovablelabs

- **What it is, in 1–2 lines.** This is the GitHub **organisation** of **Lovable** (lovable.dev), a **closed-source, hosted** AI app builder. The org publishes supporting open-source tools, **not the Lovable product**: `oj` (experimental next-generation frontend tooling, Rust, MIT), `mcp` (Python, Apache-2.0), `neon-operator` (Kubernetes operator for self-hosted Neon, Apache-2.0), `wide-event`, `maglev-hash`, and forks of `vllm`/`sglang`. Licences therefore vary per repo; the org itself is not a single licensed product. Alive: `oj` release **v0.5.3 on 2026-12-01**, last commit **2026-12-02**; `mcp` last updated **2026-11-16**.
- **Where it runs.** The **Lovable product is hosted web only**; there is no self-host or source download for the app builder in this org. Phone browsers can use it; I found no Android/Termux server path. Free tier from lovable.dev/pricing today: **Free $0**, no credit card, **5 build credits/day up to 30/month**, **20 Cloud credits/month**, **5 lovable.app domains**, **invite-only publishing** up to **10 people per project**, community support. **Pro $25/month** with **100 monthly credits**, custom domains, roles and credit rollovers; **Business $50/month** adds SSO and workspace controls. The org's own tools run as developer tooling, not as a frontend.
- **How it would help UCLRCDE, APCCS or the research library.** As a base: **no** — the product cannot be self-hosted or forked, and the org repos do not implement accounts, memory, per-account rules or a chat UI. Two thin ideas: the **invite-only publishing** gate is a model for "no case files until encryption is decided" (show nothing until an explicit invite/consent step), and the **credit-metered** model is a model for capping expensive calls per user. Neither is worth adopting as software.
- **Overlap.** Lovable is the product the other three builders imitate (Adorable, Open-Laudable, Libra). It competes with them; it does not compete with LibreChat/Open WebUI and does not feed the research library.
- **Privacy.** Prompts, code and project data live on **Lovable's cloud**; the free and Pro plans are hosted, not local. This is a hard no for real case files. The org's tools mostly run on your own machine or cluster, but they are unrelated to the frontend.
- **Blockers, each with a solution to try.**
  - **Blocker:** closed source, hosted only. **Solution:** cannot be fixed; use it only as a UX reference or not at all.
  - **Blocker:** the org repos are infrastructure/tooling, not the app builder. **Solution:** do not wire `oj`/`mcp`/`neon-operator` into UCLRCDE just because they are near Lovable.
  - **Blocker:** credits and invite limits are tied to the paid hosted plan. **Solution:** if a gate is wanted, copy the **invite-only** concept into UCLRCDE's own consent screen; do not depend on Lovable credits.
  - **Blocker:** phone-only builder. **Solution:** browser only; no install.
- **Verdict:** **LOSER** — it cannot be self-hosted or forked and adds nothing to the frontend/memory goal; copy only the invite-only gate idea.

---

## Best of this batch

1. For the UCLRCDE frontend, **LibreChat** is the pick: MIT, active, email accounts, encrypted per-user provider keys, and a documented path to force automatic memory (`personalize: false` + `agent.enabled: true`).
2. **Open WebUI** is the second base and the best memory model to copy: **User vs Context** memories, paths, budgets and admin/role controls; keep its branding to stay inside the free licence at any internal scale.
3. None of the four app builders — **Adorable, Open-Laudable, Libra, Lovable Labs** — is a chat frontend; keep all four out of the critical path.
4. Save three builder ideas: Adorable's **dev/prod snapshot-rollback**, Open-Laudable's **local-first BYO-key/SQLite**, and Libra's **per-tenant Cloudflare isolation**.
5. The same two gaps remain in every option: **no one forces global rules into every prompt**, and **no one keeps each user's model key on their own device**; both need a small proxy or fork before real case files.
