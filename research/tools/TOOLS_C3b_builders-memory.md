# TOOLS C3b — hosted app builders and memory services

FOR: Micah · FROM: OpenCode (DeepSeek) · ABOUT: bolt.new, v0, Replit, a MemoryPlugin-alternatives article, a Supermemory article, and ContextFlow.
Date checked: **2026-12-04**. Rulebook followed: this is a report, not code. Every claim below comes from a page opened on 2026-12-04 (pricing, docs, README or GitHub REST API). **Nothing was run.** No Termux test, no GitHub Actions test, no builder project, no memory API call.

**How to read this file.** Each of the six links has one section with the bullets the issue asked for. "Not found" means I looked at the page and could not find a statement either way; it does not mean "impossible". Price is flagged, never used as a reason to reject by itself. Quoted wording is the vendor's own. The two blog links are vendor content, not neutral reviews; I say so where it matters.

## At a glance

| Link | Type | Free account can produce + export frontend code? | Who holds the data | Verdict |
|---|---|---|---|---|
| [bolt.new](https://bolt.new/) | Hosted AI app builder (StackBlitz) | Yes, via GitHub, but GitHub sync **pauses on mobile** | StackBlitz/Bolt + your GitHub | **IDEA** |
| [v0.app](https://v0.app/) | Hosted AI app builder (Vercel) | Yes: free includes "Sync with GitHub" | Vercel + your GitHub | **WINNER** (UI only) |
| [replit.com](https://replit.com/) | Hosted AI platform | No clear $0 plan for a new account; Free Mode is on Core/Pro | Replit | **IDEA** |
| [Unabyss article](https://unabyss.com/blog/memoryplugin-alternatives) | Vendor blog / comparison | Not a builder; it compares memory tools | Depends on the tool; several are hosted | **IDEA** |
| [Supermemory article](https://supermemory.ai/blog/grok-bot-memory/) | Vendor blog on memory design | Not a builder; it describes a memory policy | Grok Bot's side; Supermemory cloud | **IDEA** |
| [ContextFlow](https://github.com/jeshiomurmu/ContextFlow) | MIT Chrome extension | N/A; local context capsules, no cloud | Your browser only | **IDEA** |

---

## 1. bolt.new — https://bolt.new/

- **What it is, in 1–2 lines.** A hosted AI builder that turns a prompt into a website or app, with its own agent, database, auth, hosting and domains. It is a **proprietary hosted product** from StackBlitz; I found no open-source license for the platform. Alive: no public release stream (it is SaaS); the pricing and security pages are current as of 2026-12-04.
- **Where it runs.** **Hosted web only.** The security page says: "Bolt executes your project client-side, inside your browser, in an isolated WebContainer environment." Self-host: only a paid Enterprise "BYOK deployment ... inside your own AWS or Azure tenant". GitHub Actions: not found. Termux: not found. Phone browser: yes, but the GitHub sync doc says "Sync paused on mobile: Bolt can't sync this project from a mobile device. Open the project on a desktop computer, and the sync will continue automatically."
  - **Free tier, quoted today:** "Free — $0/month — Free forever, no card required"; "300K tokens daily limit"; "1M tokens per month"; "Public and private projects"; "Up to 3 collaborators"; "10MB file upload limit"; "Website hosting"; "Up to 333k web requests"; "Unlimited databases". Paid Pro is "$25/month".
- **How it would help UCLRCDE / APCCS / the research library.** As a **UI generator only**: describe a compact, phone-first screen and let Bolt produce the frontend, then push the code to GitHub and pull it into our own repo. The GitHub doc does not state a plan requirement, so I treat GitHub backup as available on Free; confirm it on the account before relying on it. Concretely, use it for the UCLRCDE research screens or an APCCS dashboard shell, not for the RAG, rule-checking or memory layers. The idea to copy is the **isolated browser-side preview plus one-click GitHub backup**: "Connecting GitHub to Bolt lets you automatically back up your Bolt project with a full history of changes that lives outside Bolt."
- **Overlap.** Competes with v0 and Replit as a hosted builder, and competes with our OpenCode build lane for frontend scaffolding. Complements the repo only when its output lands in GitHub and we own the code. It does not touch the main brain, the free-key pipeline or the research library data.
- **Privacy.** Code and prompts go to StackBlitz/Bolt. The security page says data at rest is "encrypted with AES-256 or better" and in transit "TLS 1.2 or higher", and that "Enterprise and Team customers under an MSA or DPA are excluded from model training and data sharing"; for Free/Pro it points to the StackBlitz Privacy Policy. GitHub export creates a **private** repo by default. **Flag:** do not put real case files, client names or privileged facts into a Bolt project; use public or made-up data.
- **Blockers, each with a solution to try.**
  - **Blocker:** hosted only, and free has no self-host path. **Solution:** use it as a disposable UI generator; export to GitHub and rebuild the logic in our repo; do not make it a runtime dependency.
  - **Blocker:** GitHub sync is explicitly paused on mobile, which is Micah's only device. **Solution:** if a bolt prototype is worth keeping, do the final GitHub connect/sync from a desktop browser (or a free cloud browser), or prefer v0, whose free tier lists GitHub sync; otherwise copy the screen by hand into our repo.
  - **Blocker:** free token caps (300k/day, 1M/month) and Bolt branding on free sites. **Solution:** use small, single-screen prompts; one screen per session; do not expect a whole app on free.
  - **Blocker:** training/data terms differ by plan. **Solution:** no case files on Free/Pro; if sensitive UI is ever needed, do not use this path.
- **Verdict:** **IDEA** — keep the browser-isolated preview + GitHub-backup concept; do not make a phone-only free pipeline depend on a builder whose sync pauses on mobile.

---

## 2. v0.app — https://v0.app/

- **What it is, in 1–2 lines.** Vercel's hosted AI agent that generates real frontend and full-stack code (Next.js, Tailwind, shadcn/ui), previews it, deploys to Vercel and can sync the code to GitHub. It is a **proprietary hosted product**; no open-source license for the service. Alive: the docs page I opened carries `lastUpdated: 2026-12-03`.
- **Where it runs.** **Hosted web only**, using a Vercel Sandbox; phone browser: yes; self-host on a free server: not found; GitHub Actions: not found; Termux: not found.
  - **Free tier, quoted today (pricing page):** "Free — $0/month"; "Free access to v0"; "Deploy apps to Vercel"; "Edit visually with Design Mode"; "Sync with GitHub"; "7 message/day limit". Paid Plus is "$30 ... /user/month" after a "$90" strikethrough, and Business is "$100/user/month".
- **How it would help UCLRCDE / APCCS / the research library.** The clearest free path in this batch: a free account can generate a **phone-first frontend** and export it. The GitHub doc says "Connect a v0 project to GitHub to keep its code in a repository" and "v0 creates a private repository and pushes the project's current code to it." Use it to scaffold the UCLRCDE research screens, APCCS panels or a paper-card UI, then pull the private repo into our own codebase and add our logic. Do not use v0 for the main brain, rule checks or user keys.
- **Overlap.** Competes with bolt.new and Replit as a hosted builder; complements our OpenCode lane as a **frontend-only generator**. It overlaps the "UI in a hurry" need; nothing else.
- **Privacy.** Code and prompts go to Vercel/v0. The pricing page says Business has "Training opt-out by default" and Enterprise has "Your data is never used for training"; it does **not** say that for Free or Plus, so treat Free as training-on unless the current Privacy Policy says otherwise. **Flag:** no real case files or client data; generated code is fine, case content is not.
- **Blockers, each with a solution to try.**
  - **Blocker:** 7 messages/day on Free; a real app needs many iterations. **Solution:** write one strong prompt per screen, export, then iterate locally in OpenCode; do not use v0 as the daily builder.
  - **Blocker:** Free may not include all models (the pricing page lists "Access to all models" only from Plus). **Solution:** accept the default model; do not design around a specific model name.
  - **Blocker:** hosted only; no self-host or Actions path. **Solution:** use it to produce code, then own the code in GitHub; never put it in the runtime path.
  - **Blocker:** training defaults and Vercel data handling. **Solution:** public/synthetic screens only; if a screen shows real matter data, mock it before generating.
- **Verdict:** **WINNER (frontend scaffold only)** — free tier explicitly includes GitHub export, so a free account can produce and keep the frontend code; use it for UI, never for case data.

---

## 3. replit.com — https://replit.com/

- **What it is, in 1–2 lines.** A hosted AI platform that builds and hosts apps, sites, databases and designs, with an Agent, checkpoints, Memories, auth and hosting. It is a **proprietary hosted product**; no open-source license for the platform. Alive: docs and pricing current; site copyright 2026.
- **Where it runs.** **Hosted web**, plus desktop and mobile apps ("Web", "Desktop macOS and Windows", "Mobile iOS and Android"). Self-host: not found for the normal product; Enterprise has "Bring Your Own Cloud" and image exports. GitHub Actions: not found. Termux: not found.
  - **Free tier, quoted today:** the public pricing page lists **Core** at "$20 $18 / month, billed annually", **Pro** at "$100 $90 / month, billed annually", and Enterprise. It does **not** list a $0 plan. The Free Mode doc says: "Free Mode is available on the Core and Pro plans, and existing Starter plans keep a limited allowance." Core includes "Up to 30 hours of chat on Free Mode" and "Up to 60 projects on Free Mode". So a brand-new free account cannot use Free Mode according to these pages.
- **How it would help UCLRCDE / APCCS / the research library.** Not as a free builder. The useful ideas are **automatic checkpoints** and **Memories**:
  - Version control doc: "Agent Checkpoints create commits automatically at important milestones when building with Replit Agent" — a model for a system-made audit trail in UCLRCDE.
  - Memories doc: "Replit can write Memories while you work"; the user can "opt in to Memory, turn it off later"; and "Memories do not retain personal or sensitive information." That is the opposite of what UCLRCDE needs (forced, complete, case-safe memory), but the **memory-file-as-editable-record** is a good pattern to copy.
- **Overlap.** Competes with bolt.new and v0 as a hosted builder; its checkpoints/Memories overlap with our planned automatic memory and audit trail. It does not replace the main brain.
- **Privacy.** Projects and prompts live on Replit. The model-improvement page says "Pro users can opt out from their content being used to develop and improve our models" and "For Enterprise users, Replit does not use customer content to train its models"; that implies non-Pro content can be used for model improvement. **Flag:** no case files on Replit.
- **Blockers, each with a solution to try.**
  - **Blocker:** no $0 plan for a new account; Free Mode needs Core/Pro. **Solution:** do not budget on Replit for free; copy the checkpoint/Memories design instead.
  - **Blocker:** training is on by default outside Pro/Enterprise. **Solution:** no case data; if ever used, only Pro with the opt-out, or Enterprise.
  - **Blocker:** Memories are opt-in and explicitly exclude sensitive/personal facts, so they cannot hold legal matter facts. **Solution:** build our own forced memory in the main brain; use Replit's "editable memory file" only as a UI pattern.
  - **Blocker:** hosted/BYOC is paid. **Solution:** keep the idea, not the platform.
- **Verdict:** **IDEA** — copy automatic checkpoints and the editable memory file; the builder is not a free path for Micah's phone-only, no-paid-keys setup.

---

## 4. "7 MemoryPlugin Alternatives for Cross-Platform AI Memory" — https://unabyss.com/blog/memoryplugin-alternatives

- **What it is, in 1–2 lines.** A **vendor blog post** (Unabyss, a MemoryPlugin competitor) dated **9 October 2026** that explains MemoryPlugin and compares seven alternatives: AI Context Flow, Unabyss, Basic Memory, the official MCP memory server, Supermemory, and built-in ChatGPT/Claude memory. Not software; the article is copyright Unabyss. Alive: the post is current, and the site footer shows Unabyss **v1.16.0**.
- **Where it runs.** The article is a web page, readable anywhere. The tools it compares split into **hosted** (MemoryPlugin, AI Context Flow, Unabyss, Supermemory) and **local** (Basic Memory, the official MCP memory server). Free-tier/pricing lines it quotes, "checked October 2026":
  - MemoryPlugin: "Core $89 a year ... Pro is $180 a year"; "7-day free trial that needs a card".
  - AI Context Flow: "Free; Plus $99/yr; Pro $199/yr".
  - Basic Memory: "Free locally; cloud from $15/seat/mo".
  - Official MCP memory server: "Free, open source".
  - Supermemory: "Free; Pro $19/mo; Max $100/mo".
  - Built-in ChatGPT/Claude memory: "Included, from the free plans".
- **How it would help UCLRCDE / APCCS / the research library.** It is a **map of memory designs**, not a tool to install. The directly useful ideas:
  - **Buckets/spaces per client or project** (MemoryPlugin buckets, AI Context Flow spaces) → UCLRCDE should scope memory per user and per matter from day one, not one global soup.
  - **Auto-inject at the first message** (MemoryPlugin: "With auto-inject on, your memories go into a new chat when you send the first message, after a five-second countdown you can cancel") → the closest consumer pattern to our "global rules injected into every prompt".
  - **Local Markdown/JSONL stores** (Basic Memory keeps "plain Markdown files in a local knowledge graph"; the official MCP memory server keeps "entities and facts ... in one JSONL file on your disk") → the self-hostable/offline route.
  - **The failure it names:** extension injection "can break when a platform changes its page structure", and MCP memory is used "only when the model decides to call it". Both are **not forced**. UCLRCDE must inject rules in its own pipeline, not rely on a browser extension or a model's choice.
- **Overlap.** It overlaps the Supermemory article and ContextFlow (context capture/injection), and it competes with our main brain + global-rules design. It is a catalog of concepts, not a runtime.
- **Privacy.** The article itself holds no user data. The tools it recommends do: MemoryPlugin, AI Context Flow, Unabyss and Supermemory are hosted; Basic Memory and the official MCP server are local. **Flag:** a hosted memory tool would put case facts on a third party. The article is also **biased** — Unabyss is selling its own product and ends with its trial link; verify any price/feature on the vendor's own page before adopting.
- **Blockers, each with a solution to try.**
  - **Blocker:** vendor bias and prices "checked October 2026" may drift. **Solution:** treat this as a shortlist; re-open each vendor's own pricing/README before a decision.
  - **Blocker:** most of the listed tools are hosted and some are paid. **Solution:** use the **local** designs (Markdown/JSONL) as the model; copy the schema rather than the service.
  - **Blocker:** browser-extension and MCP memory are not forced. **Solution:** put memory writes and rule injection in UCLRCDE's server/agent loop; use the article's buckets and auto-inject timing as UX ideas only.
  - **Blocker:** MemoryPlugin's own pricing was not opened here; the figures are the article's. **Solution:** if MemoryPlugin is ever a candidate, check memoryplugin.com/pricing first.
- **Verdict:** **IDEA** — save the bucket/space pattern, the first-message auto-inject pattern, and the local Markdown/JSONL store pattern; do not adopt a hosted memory service for legal data.

---

## 5. "How we built insanely good memory for grok bot" — https://supermemory.ai/blog/grok-bot-memory/

- **What it is, in 1–2 lines.** A **Supermemory vendor article** dated **3 November 2026** that describes how Grok Bot's own memory works and how Supermemory added itself as a memory "Bot". Not software; the article is marketing. Alive: current; Supermemory's pricing page says "Last updated: September 30, 2026".
- **Where it runs.** The article is a web page. The product it describes is a **hosted memory API/cloud** with MCP and coding-agent plugins. Supermemory's pricing page: "Free — $0 ... $5 of credits included every month"; "supermemory local is a free self-hosted binary for up to 10,000 stored documents; it runs on your machine and is not open source"; self-host in your own cloud is "available on Scale and Enterprise", and "Enterprise also supports fully air-gapped deployments". GitHub Actions: not stated; Termux: not stated; phone browser: the console is web, but the local binary is a desktop machine.
- **How it would help UCLRCDE / APCCS / the research library.** This is the most concrete **forced-memory policy** in the batch, and it maps almost one-to-one to UCLRCDE:
  - **"The Bot decides on its own when something is worth keeping. It doesn't ask first."** → UCLRCDE should write memory automatically, not wait for the user.
  - **Every turn gets "only the newest profile entries and recent journal entries" plus a small slice of shared facts; older entries come back only through search.** → inject the global rules and newest matter facts into every prompt, and retrieve older facts from the main brain only when needed.
  - **Memory is typed:** "Every memory is a decision, a preference, a person, a project, a finding or a correction." → a good schema for UCLRCDE memory.
  - **"Saves only the preferences you state. It never saves one it only inferred."** → prevents the system from inventing legal preferences.
  - **"Keeps secrets out"** and **"Takes forget requests only from you."** → essential for a legal tool: no keys/passwords in memory; only the account owner can delete.
  - **The size limit:** "only the newest few thousand characters of it, so a long, growing rule list pushes the oldest rules out of view." → keep global rules in a **separate always-injected block**, never in a rolling memory log; merge/summarize the log periodically.
- **Overlap.** Overlaps the Unabyss article (memory across tools), ContextFlow (context reuse) and our main brain/global-rules design. It is the strongest **design** source of the batch; the hosted product competes with our own RAG.
- **Privacy.** The article says Grok Bot memory is "stored on Grok Bot's side, not as files on the Bot's computer"; Supermemory's free API stores memory in its cloud. **Flag:** sending case facts to either Grok Bot or Supermemory's cloud is a third-party disclosure. Use the free API only for public/synthetic text; for real matters, self-host or copy the policy into our own database.
- **Blockers, each with a solution to try.**
  - **Blocker:** the article's claims about Grok Bot come from docs, a design essay and support-forum answers, not code ("We haven't seen Grok Bot's code"). **Solution:** use it as a design description, not a guarantee; write tests for our own memory behavior.
  - **Blocker:** hosted memory puts case data on a vendor. **Solution:** implement the policy in the main brain; if Supermemory is used, only with non-private data or a paid self-host/air-gapped plan.
  - **Blocker:** the free local binary is **not open source** and caps at 10,000 documents. **Solution:** do not depend on it for the legal corpus; copy the extraction/profile/search ideas and keep our own store.
  - **Blocker:** rolling "newest few thousand characters" drops old rules. **Solution:** pin global rules separately and inject them first; summarize/merge memory on a schedule.
  - **Blocker:** no one-click export from Grok Bot memory. **Solution:** keep our memory in a format we can export (JSON/SQLite) and back up offline; do not make a vendor the only copy.
- **Verdict:** **IDEA** — copy the automatic write/type/inject/search/forget policy; it is the best fit for UCLRCDE, but the hosted service is a privacy blocker for real case files.

---

## 6. jeshiomurmu/ContextFlow — https://github.com/jeshiomurmu/ContextFlow

- **What it is, in 1–2 lines.** A free, open-source **Chrome extension** that captures an AI conversation into a "capsule" and injects it into another AI chat, with tags, search, version history and JSON export/import. License: **MIT**. Alive: **only 2 commits**, last commit **2026-07-03T11:47Z**; no releases; about **11 stars, 2 forks**. The README says the Chrome Web Store listing is "Coming soon — currently submit under review".
- **Where it runs.** **Desktop Chromium only:** the README says "Works on Chrome, Edge, Brave, Arc (any Chromium browser)". Phone: not found, and Android Chrome does not run extensions. GitHub Actions: not applicable (browser extension). Termux: not applicable. Hosted web: no server.
- **How it would help UCLRCDE / APCCS / the research library.** Two copyable ideas, not the extension itself:
  - **Local-only capsules with full JSON export/import** — "All data stored in `chrome.storage.local` — never leaves your browser"; "Export all capsules as JSON for backup"; "Import JSON (merge or replace mode)". That is exactly the **offline backup route** UCLRCDE needs; adopt the JSON shape (`id`, `title`, `content`, `summary`, `tags`, `platform`, timestamps, `version`, `versions`) for an export file.
  - **"Capture once, reuse everywhere"** — a clean UX for moving a context block between tools. For UCLRCDE, the forced version is: the system captures the matter context automatically and injects it; the user never has to press save.
- **Overlap.** Competes with the hosted memory tools and overlaps our offline-backup requirement. It complements the local-first part of UCLRCDE, but it is **manual** (click ⚡ Save, click ⚡ Inject), so it does not satisfy "automatic, forced memory".
- **Privacy.** The best privacy story in the batch: "No data collection"; "No external network calls"; "No accounts or login"; all data in `chrome.storage.local`. **Flag:** the export is **plain JSON**, and it can hold full conversations; if it ever contains case facts, encrypt it before export, and follow the no-real-case-files rule until encryption is decided.
- **Blockers, each with a solution to try.**
  - **Blocker:** desktop Chromium only; it cannot run on Micah's Android phone. **Solution:** copy the JSON schema/export-import design into a PWA or our app; do not plan on the extension on the phone.
  - **Blocker:** manual save/inject, not forced. **Solution:** make UCLRCDE write and inject automatically in its own loop; treat ContextFlow as a UX reference only.
  - **Blocker:** the repo is dormant (2 commits, July 2026) and the store listing is not live. **Solution:** fork/vendor it only if the code is needed; otherwise copy the data format.
  - **Blocker:** the README links to `github.com/contextflow/extension`, which is not the repo being reviewed here. **Solution:** verify the code and license from the exact repo before installing; do not trust the README's external links.
  - **Blocker:** plaintext local storage. **Solution:** encrypt capsules before they hold anything sensitive; keep keys on the device, per UCLRCDE's rule.
- **Verdict:** **IDEA** — copy the local JSON capsule + export/import and "reuse the context" UX; the extension is manual and desktop-only, so it cannot be the memory layer itself.

---

## Which forced-memory designs fit UCLRCDE

The batch points to one design, not one product:

1. **Write automatically, decide by type.** Save decisions, preferences, people, projects, findings and corrections without asking (Supermemory/Grok Bot); never infer a legal preference the user did not state.
2. **Inject on every turn.** Keep the **global rules** in a small, always-first block — do not let them age out of a rolling log. Add the newest matter facts each turn.
3. **Retrieve older facts by search** from the main brain, not by replaying the whole history.
4. **Scope per user and per matter** (MemoryPlugin buckets, AI Context Flow spaces), with forget only by the account owner.
5. **Keep it local/exportable.** Basic Memory's Markdown and the official MCP server's JSONL, plus ContextFlow's JSON export, are the self-hostable models. Hosted memory (MemoryPlugin, AI Context Flow, Unabyss, Supermemory cloud) is a privacy blocker for case files.
6. **Do not build it as a browser extension or rely on the model choosing an MCP tool.** Both are fragile/optional; inject server-side in UCLRCDE.

---

## Best of this batch

- **Best free frontend path:** **v0** — the only link whose free tier explicitly includes GitHub export ("Sync with GitHub"), so a free account can produce and keep the UI code.
- **Best runner-up:** **bolt.new** — good free token allowance and GitHub backup, but GitHub sync pauses on mobile, which is Micah's only device.
- **Best forced-memory design:** **Supermemory's Grok Bot article** — auto-save by type, newest facts every turn, older facts by search, secrets excluded, owner-only forget.
- **Best local/offline pattern:** **ContextFlow's JSON capsule export/import** and the local Markdown/JSONL stores named in the Unabyss article.
- **Skip as a platform:** **Replit** for a free pipeline (no $0 plan for a new account; Free Mode is on Core/Pro) — copy its automatic checkpoints and editable memory file instead.
