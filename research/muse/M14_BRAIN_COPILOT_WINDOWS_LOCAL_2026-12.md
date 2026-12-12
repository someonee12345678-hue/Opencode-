# M14 — Brain lane: GitHub Copilot tiers today, and a free Windows local Qwen4 backup

Research date for every source below: **2026-12-12**. Copilot numbers come only from official GitHub Docs pages opened firsthand on that date. Anything not opened, or not stated on an opened page, is marked **NOT CHECKED** with the reason. Search-result snippets were used only as leads and are not cited as proof.

## Main choice first, in plain words

**Use Copilot Pro+ ($39/month) as the main cloud brain if the bot works every day, with a hard $0 additional-usage budget so it can never quietly bill past its allowance, and run Qwen4 locally on Windows through Ollama — or llama.cpp directly if you want the fewest moving parts — as the automatic takeover lane. Route at the job level with your own small router (n8n or Hermes calling a wrapper), not by hoping Copilot itself falls back.**

That is the short version. The reasons, and the two big surprises that change the question, are:

1. **“Premium requests” are no longer how Copilot is sold.** GitHub moved Copilot to usage-based **AI credits on 2026-06-01**. One AI credit is $0.01. Chat, the CLI, the cloud agent, and code review now burn credits according to the model used and the input, output, and cached tokens. Premium-request multipliers survive only for people who stayed on old annual Pro/Pro+ request-based billing, and those people do not get new models or features. Any plan built around “how many premium requests a month” is planning around a unit that, for a new buyer today, does not exist.
2. **Qwen4 is real, but the verified open model is big.** The official Qwen model card opened for this research is **Qwen/Qwen4-35B-A3B** (FP8 variant `Qwen/Qwen4-35B-A3B-FP8`), Apache-2.0, a 35-billion-parameter mixture-of-experts model with about 3–3.8 billion active parameters, plus a roughly 20-billion-parameter n-gram embedding table and about 2 billion MTP parameters, and a native context window of 1,048,576 tokens. LM Studio’s Qwen4 page says the smallest Qwen4 download is 21.50 GB and needs **at least 22 GB of RAM**. So the local backup is not a small model that fits any laptop. It fits a machine with roughly 32 GB of RAM comfortably, or a strong GPU, and it will be tight or impossible on a 16 GB machine. No smaller official Qwen4 size was verified in the opened sources; that gap is listed under NOT CHECKED rather than papered over by silently substituting Qwen3, Qwen2.5, Phi, or anything else.

Copilot explicitly supports unattended work: the CLI has a documented non-interactive mode for scripts and CI, the cloud agent can run automations on schedules and repository events, and there is a billing API to watch usage. The local side also has a clean bridge: Copilot CLI itself can discover Ollama models on your machine and can be pointed at any OpenAI-compatible provider, including Foundry Local, through a provider configuration file. GitHub even documents that running a model locally through the CLI avoids consuming AI credits. It needs a router and a hard spending stop.

The tier choice follows from arithmetic shown later. Pro at $10/month with 1,500 included credits fits light daily automation — a few medium jobs a day on a mid-priced model. Pro+ at $39 with 7,000 credits fits a serious one-person bot doing roughly ten medium jobs a day. Max at $100 with 20,000 credits is the only individual tier that plausibly covers an hourly medium job around the clock, and even then only on a mid-priced model with good cache use, not on a frontier model. Business and Enterprise are organisation products: pooled credits, admin policy, central billing. Free is a trial lane, not a main lane: its credit allowance amount was not stated on the opened pages, its models are chosen automatically for you, and it does not include Copilot code review.

## 1. Copilot tiers today

### 1.1 The billing change that matters most

The opened GitHub Docs pages describe the current system like this. Since 2026-06-01, Copilot plans include a monthly allowance of AI credits. One credit equals $0.01 USD. Features that call a model — chat, CLI sessions, the cloud agent, Spaces, Spark, third-party agents, code review — consume credits based on the model and on input, output, and cached tokens. Code completions and next-edit suggestions do **not** consume credits; on paid plans they are unlimited, and on Free they are capped at 2,000 completions a month. Included credits reset at 00:00 UTC on the first of each calendar month, do not carry over, and the reset date is independent of your subscription billing date.

Part of each individual plan’s allowance is a “flex” allotment. Pro’s 1,500 credits are 1,000 base plus 500 flex; Pro+’s 7,000 are 3,900 base plus 3,100 flex; Max’s 20,000 are 10,000 base plus 10,000 flex. GitHub says the flex part is variable by design and may adapt as model economics change, while the base part is stable. Treat the flex part as a planning risk, especially on Max.

There is no current “X chats per month” number, because a chat’s cost depends on the model and the token count. Section 2 converts credits into sessions under stated assumptions, labelled as estimates.

### 1.2 Tier table

| Plan | Price (USD) | Included AI credits / month | Completions | Models | CLI | Cloud agent / Copilot in cloud | Code review |
|---|---:|---:|---|---|---|---|---|
| Copilot Free | $0 | Amount **NOT CHECKED** — opened pages say an allowance exists but do not state the amount | 2,000/month | Auto selection only | Included (all plans) | “Copilot in the cloud” stated available on all plans incl. Free; exact Free eligibility for the coding agent **NOT CHECKED** | **Not included** |
| Copilot Student | $0 for verified students | Amount **NOT CHECKED** | Unlimited | Auto selection only | Included | As Free; exact agent eligibility **NOT CHECKED** | **NOT CHECKED** |
| Copilot Pro | $10/month | 1,500 (1,000 base + 500 flex) | Unlimited, no credit cost | Plan-dependent; exact list per tier **NOT CHECKED** | Included | Included, subject to policy | Included |
| Copilot Pro+ | $39/month | 7,000 (3,900 base + 3,100 flex) | Unlimited, no credit cost | Plan-dependent; exact list **NOT CHECKED** | Included | Included, subject to policy | Included |
| Copilot Max | $100/month | 20,000 (10,000 base + 10,000 flex) | Unlimited, no credit cost | Plan-dependent; exact list **NOT CHECKED** | Included | Included, subject to policy | Included |
| Copilot Business | $19/user/month | 1,900/user/month, pooled across the organisation | Unlimited, no credit cost | Org policy controls | Included | Included, subject to org policy | Included; orgs can also enable review for members without a licence, billed as extra usage |
| Copilot Enterprise | $39/user/month | 3,900/user/month, pooled | Unlimited, no credit cost | Org/enterprise policy controls | Included | Included, subject to policy | Included, as Business |
| Copilot access | $0 seat with GitHub Enterprise Cloud licence, or $10/user/month standalone | 0 included — metered from first use | Unlimited on paid terms; verify per contract | Same feature/model eligibility as Enterprise | Included | Included, subject to policy | Included, billed as usage |

Notes on the table. The plans page states that all plans include Copilot CLI and the Copilot app, and that Copilot in the cloud is available on all plans including Free, subject to organisation and enterprise policies. The code-review page states automatic review configuration is available on Pro, Pro+, Max, Business, and Enterprise, and that Free does not include Copilot code review. The supported-models page was opened, but its plan-by-model tables did not render in the fetched text, so the exact model list for each tier is honestly **NOT CHECKED**; what is verified is that Free and Student use auto model selection only, that model availability depends on plan, client, and policy, and that paid auto selection in chat or the cloud agent carries a 10% model-cost discount.

### 1.3 Models and what they cost now

Current pricing is per million tokens, converted into credits at $0.01 per credit. Examples verified on the opened models-and-pricing page (input / cached input / output, per 1M tokens):

| Model | Input | Cached input | Output | Plain reading |
|---|---:|---:|---:|---|
| MAI Code 2 Flash | $0.05 | $0.005 | $0.25 | Cheapest lane; bulk/simple jobs |
| GPT-6 Luna | $0.10 | $0.01 | $0.50 | Very cheap general model |
| MAI Code 2 | $0.50 | $0.025 | $2.50 | Cheap coding model |
| Gemini 3.8 Flash | $0.75 | $0.075 | $3.75 | Low-mid |
| Claude Haiku 4.5 | $1.00 | $0.10 | $5.00 | Low-mid |
| GPT-6.1 Terra | $1.00 | $0.05 | $5.00 | Mid workhorse |
| Claude Sonnet 5.5 | $2.00 | $0.10 | $10.00 | Strong mid |
| GPT-6 / 6.1 / 6.2 Sol | about $2.00 | varies | $10.00 | Strong mid |
| Claude Sonnet 4.6 | $3.00 | $0.30 | $15.00 | Upper-mid |
| Kimi K3 | $3.00 | $0.30 | $15.00 | Upper-mid |
| Claude Opus 4.8 | $5.00 | $0.50 | $25.00 | Frontier |
| GPT-6 Astra | $10.00 | varies | $50.00 | Frontier; long context doubles |

Two practical lessons fall out of this table. First, **model choice matters more than tier choice**: the gap between Luna and Astra is a factor of one hundred on input price, while the gap between Pro and Max allowances is a factor of about thirteen. Second, **cached input is roughly ten times cheaper than fresh input**, so a bot that reuses a stable system prompt, stable tool definitions, and a stable repository context pack pays far less than a bot that stuffs fresh, ever-changing context into every call. Context discipline is a budget feature.

Code review has its own published averages, useful as a concrete anchor: Lite averages about $0.25 per review (typical range $0.05–$1), Balanced about $1.50 (typical $0.25–$5), and Max about $10 (typical $1.50–$25), plus GitHub Actions minutes for the agentic parts. In credits, one average Balanced review is about 150 credits. If a tier did nothing but average Balanced reviews, Pro’s 1,500 credits would cover about 10, Pro+’s 7,000 about 46, Max’s 20,000 about 133, Business’s 1,900 per user about 12 pooled, and Enterprise’s 3,900 about 26 pooled.

### 1.4 The old multipliers, for completeness

Because the question asked about multipliers: they still exist, but only on legacy request-based billing for annual Pro/Pro+ subscribers who stayed on it after 2026-06-01. Verified examples from the opened legacy page: Claude Haiku 4.5 at 0.33, MAI-Code-1.1-Flash at 0.25, MAI Code 2 at 1, MAI Code 2 Flash at 0.33, GPT-5.3-Codex at 6, Claude Sonnet 4.6 at 9, Copilot code review at 13 premium requests, and Claude Opus 4.8 at 27. Legacy counters also reset on the first at 00:00 UTC, and legacy users who ran out could keep using included models subject to rate limits. **Do not build on that fallback**: it is legacy behaviour, and legacy users do not receive new models or features. On current plans, when credits run out, the documented options are upgrade, pay for additional usage, or wait for the reset — completions keep working, but there is no documented unlimited included chat model waiting underneath.

### 1.5 Overage: what happens when the allowance runs out

For individual plans, when included credits are exhausted you can upgrade, set an additional-usage budget in US dollars and pay per credit beyond the allowance, or wait for the monthly reset. A $10 additional-usage budget buys 1,000 credits. Additional usage can itself be capped, and you may have to pay off already-consumed additional usage before continuing. Crucially for automation design, GitHub documents how to prevent overage entirely: set the bundled-credits budget to $0 and enable “Stop usage when budget limit is reached.” That setting is the difference between “Copilot ran out and the local lane took over” and “Copilot never ran out, it just kept billing.”

For Business and Enterprise, credits are pooled at the billing-entity level — GitHub’s example is 100 Business users making a 190,000-credit shared pool. Usage beyond the pool is billed at $0.01 per credit, and additional usage is **enabled by default**; an admin must explicitly disable the paid-usage policy to stop spending beyond the pool. Copilot access seats have no included allowance at all, so with paid usage disabled their credit-consuming features are simply blocked. User-level budgets always hard-stop, and a $0 user-level budget blocks credit-consuming features immediately. Cost-center, organisation, and enterprise spending limits also exist and can block before a user budget does. One more automation-relevant fact: a GitHub App installation token can make Copilot requests without a user signing in, billed to the owning organisation and subject to its model policies and spending controls, with no per-app budget.

## 2. Automated background use: how far does each tier go?

### 2.1 Turning credits into sessions (estimates, stated assumptions)

GitHub does not publish “sessions per tier,” so here is transparent arithmetic using the verified prices above. Three job shapes:

- **Light job:** 50k input tokens (40k cached, 10k fresh), 5k output. Think: a small fix, a triage pass, a short review comment.
- **Medium session:** 300k input (240k cached, 60k fresh), 30k output. Think: a real coding-agent session exploring a repo and editing a few files.
- **Heavy session:** 1M input (half cached), 100k output. Think: a long frontier-model investigation.

Cost per job, in credits (dollars × 100):

| Job | GPT-6 Luna | GPT-6.1 Terra | Claude Sonnet 5.5 | GPT-6 Astra |
|---|---:|---:|---:|---:|
| Light | about 0.4 | about 4 | about 8 | about 75 |
| Medium | about 2 | about 22 | about 44 | about 450 |
| Heavy | about 13 | about 103 | about 205 | about 1,500 |

**One heavy frontier session can consume the entire monthly Pro allowance.** This is why the router, not the tier, is the real budget control: cheap models for routine work, mid models for real coding, frontier models only when a job proves it needs one, and the local Qwen4 lane for everything that can wait or that arrives after the cloud allowance is spent.

Medium Terra sessions per month, if the tier did nothing else: Pro about 68 (roughly 2 a day), Pro+ about 318 (roughly 10 a day), Max about 909 (roughly 30 a day), Business about 86 per user pooled, Enterprise about 177 per user pooled. Medium Sonnet 5.5 sessions: Pro about 34, Pro+ about 159, Max about 454. Now the all-day bot test. One medium Terra job every hour is 720 jobs a month, about 15,800 credits: beyond Pro+, inside Max with room to spare only if little else runs. One medium Sonnet job hourly is about 31,700 credits: beyond Max. One light Terra job hourly is about 2,700 credits: beyond Pro, comfortably inside Pro+. So the honest answer to “which tier fits an all-day bot” is: **Max fits an hourly medium-job bot on a mid model; Pro+ fits a busy daily bot with a local backup absorbing overflow; no individual tier fits an hourly frontier-model bot, and none should be asked to.** The local lane is not a nice-to-have in that maths. It is what makes Pro+ viable.

### 2.2 Starting jobs unattended: CLI, Actions, issues, automations

This part is officially supported, not a loophole. The CLI documentation describes running Copilot CLI non-interactively with a prompt flag, piped input, scripts, CI/CD, and GitHub Actions. For unattended runs GitHub recommends minimal tool and URL allowances rather than allow-all, silent output, no-ask-user mode, and an explicit model choice; an assisted-approval mode exists, but requests that still need approval are denied in unattended runs. The cloud-agent documentation describes Copilot researching, planning, editing files, and running tests and linters in a cloud environment, reviewing pull requests, and running automations on a schedule or on repository events, managed from the Agents tab in eligible private or internal repositories. GitHub Agentic Workflows run as Actions workflows and can use Copilot or another supported coding agent. Limits to design around: an Actions-based Copilot session runs at most **59 minutes** and that cannot be extended; an Actions session covers one repository, one branch, and one pull request per task, while the cloud sandbox can span repositories in one organisation; cloud and Actions compute draw on a separate monthly GitHub account allowance on top of AI credits; without write access a session is read-only; and repository owners, admins, and org policies can disable Copilot entirely.

### 2.3 Rules against unattended or bulk use

No opened official page says unattended or bulk use is banned. The accurate statement is narrower: automation is explicitly supported through the CLI, Actions, and automations, but **rate limits exist** for capacity, high usage, fairness, and abuse mitigation, and the documented response to a limit error is to wait and retry, check usage, adjust frequent, automated, rapid-fire, or large-scale patterns, or upgrade. Budgets, spending limits, permissions, and org policies can also stop work. A full acceptable-use and terms review beyond the rate-limit page is **NOT CHECKED**, so do not treat “no ban found on the opened pages” as “every imaginable bulk pattern is permitted.” Design like a good citizen anyway: queue jobs, space them out, cache context, cap concurrency, and back off on limit errors.

## 3. Free Windows local Qwen4: the runner options

### 3.1 Qwen4 itself, verified

From the official Qwen Hugging Face model card opened 2026-12-12 (page crawl dated 2026-12-05): Qwen4-35B-A3B exists, is Apache-2.0, is a causal language model with a vision encoder, has 35B parameters with about 3B activated (LM Studio’s page says 3.8B active per token), plus about 20B n-gram embedding and 2B MTP parameters, and a native 1,048,576-token context. Qwen states the architecture is supported by llama.cpp, Ollama, Unsloth, mlx-vlm, and LiteRT-LM, with SGLang, vLLM, and TokenSpeed for production serving. Reasoning effort can be xhigh, high (default), low, or off. LM Studio’s Qwen4 page, also opened, adds the hardware floor: smallest download 21.50 GB, **at least 22 GB of RAM**, tool use, vision, and reasoning supported, GGUF and MLX builds, and a warning that the 22 GB minimum does not imply room for a full 1M-token context. The n-gram table can be offloaded in supporting runtimes, which helps, but the active-parameter count is not the memory requirement — the stored weights are. Plan on 32 GB of system RAM as the comfortable floor for a CPU or partial-GPU setup, a GPU with as much VRAM as you can give it for speed, and 25–40 GB of free disk depending on quantization. Exact GGUF file sizes per quantization and measured Windows RAM/VRAM per runner are **NOT CHECKED** beyond the LM Studio figures above.

### 3.2 Windows options table

“Boot without sign-in” is graded strictly: a login autostart or tray app is not the same as a true Windows service that starts before anyone signs in. Where the opened page does not prove pre-sign-in service behaviour, the table says so.

| Option | Free? | Runs Qwen4 today? | Boot / no sign-in | OpenAI-compatible endpoint | Hardware notes |
|---|---|---|---|---|---|
| **Ollama** | Free local use; licence **NOT CHECKED** from opened page | Yes per Qwen card (architecture supported); exact library tag/size **NOT CHECKED** | Background app after install/login per leads; true pre-sign-in service **NOT CHECKED** | Yes — verified: subset of OpenAI API, local server, `/v1/chat/completions`, tools, streaming, embeddings | Needs the Qwen4 floor: 22 GB+ RAM class machine |
| **llama.cpp** (`llama-server`) | Free, open source; licence **NOT CHECKED** from opened page | Yes per Qwen card; server details **NOT CHECKED** (official server README not opened) | No service of its own verified; wrap with Task Scheduler at startup or a service wrapper — design proposal, not product claim | Yes in principle via its server; exact routes **NOT CHECKED** firsthand | Same Qwen4 floor; finest control over GPU layers, context, quantization |
| **LM Studio / llmster** | Model page price 0 USD; app licence/terms **NOT CHECKED** | Yes — verified Qwen4 page, 21.50 GB smallest, 22 GB RAM minimum | Headless daemon verified (`llmster`, `lms daemon up`, `lms server start`); desktop option runs server on machine **login**; pre-sign-in Windows service **NOT CHECKED** | Yes — verified `/v1/models` and inference endpoints, just-in-time model loading, auto-unload | 22 GB RAM minimum for smallest Qwen4; more for long context |
| **Foundry Local** | **NOT CHECKED** (preview/terms not verified) | **No evidence** in opened Microsoft page — its catalog example was qwen2.5-0.5b, not Qwen4; catalog **NOT CHECKED** | **NOT CHECKED** | Yes — verified OpenAI-compatible local REST via SDK, base URL ending `/v1` | Requirements **NOT CHECKED**; built around catalog/ONNX-style local apps |
| **Windows AI / Windows ML** | **NOT CHECKED** | **NOT CHECKED**; no opened evidence of Qwen4-35B support | **NOT CHECKED** | **NOT CHECKED** | Aimed at in-app Windows AI features and NPUs, not a 35B background brain; treat as unproven for this job |
| **AI Toolkit for VS Code** | **NOT CHECKED** | **NOT CHECKED** | Editor tool, not a boot service; specifics **NOT CHECKED** | **NOT CHECKED** | Development-time tooling; not an unattended brain |
| **WSL2** | Free with Windows; specifics **NOT CHECKED** | Indirectly, by running Ollama/llama.cpp inside Linux; GPU/systemd/networking details **NOT CHECKED** | Distro start-at-boot and staying alive without a session **NOT CHECKED** | Whatever the inner server exposes; localhost forwarding **NOT CHECKED** | Same Qwen4 floor plus virtualisation overhead |
| **LocalAI** | Yes — MIT verified on repo | Plausible via GGUF/llama.cpp backend; Qwen4 specifically **NOT CHECKED** | **NOT CHECKED**; likely needs wrapper/Docker restart policy | Yes — verified OpenAI and Anthropic formats, localhost:8080 quick start | CPU or NVIDIA/AMD/Intel/Apple/Vulkan; Windows desktop app marked experimental in README |
| **Jan** | **NOT CHECKED** from opened docs page | Via bundled llama.cpp and imported GGUF in principle; Qwen4 specifically **NOT CHECKED** | Desktop-first; server started from Settings in opened docs; boot service **NOT CHECKED** | Yes — verified built-in OpenAI-compatible server, default `http://127.0.0.1:1337/v1`, optional API key | Same Qwen4 floor; needs a loadable local model before server starts |

### 3.3 Reading the table like an engineer

Ollama and llama.cpp are the two serious candidates, for opposite reasons. Ollama is the easiest install and model manager, its OpenAI-compatible endpoint is verified, Qwen names it as a supported runtime, and — the decisive detail — **Copilot CLI automatically discovers Ollama models running on your machine** at the default local address and lets you add them from the model picker. That makes the same CLI harness usable on both lanes. llama.cpp is the minimal, controllable engine underneath much of this ecosystem: one server binary, explicit control of quantization, GPU offload, and context size, and the easiest thing to wrap in a scheduled task or service wrapper so it truly starts at boot.

LM Studio’s headless `llmster` daemon is a credible third: verified headless operation, verified Qwen4 listing with honest memory requirements, OpenAI-compatible endpoints, and just-in-time loading so the model need not sit in RAM when idle. Its unknowns are licensing terms and true pre-sign-in service behaviour. LocalAI is powerful and MIT-licensed with both OpenAI and Anthropic formats, but it is a heavier platform with an experimental Windows desktop app; for one laptop brain it is more machinery than the job needs. Jan is a pleasant desktop chat app with a verified local API server, but the opened docs show a settings-driven, desktop-first flow, which is the wrong shape for an unattended boot-time brain. The Microsoft stack — Foundry Local, Windows AI/ML, AI Toolkit — is real and interesting for building Windows apps with local models, and Foundry Local’s OpenAI-compatible endpoint is verified, but nothing opened proves it can run Qwen4-35B-A3B today, and its catalog example was a 0.5B model. For this specific job that is a toolbox for later, not the brain. WSL2 adds a Linux layer between you and the GPU, the filesystem, and boot behaviour; use it if you need Linux tooling, not as the first choice for serving one model on Windows.

Also verified: Copilot CLI’s provider configuration accepts OpenAI-compatible providers “such as Ollama, vLLM, and Foundry Local,” requires tool calling and streaming support, lets you set token limits per model, and can run fully offline with the right environment setting. GitHub states that using a locally running model through the CLI avoids consuming AI credits. Whether every BYOK path is credit-free in every plan, and whether any automatic fallback exists inside the CLI, is **NOT CHECKED** — the safe design assumes your router relaunches the CLI with the local model selected rather than expecting mid-session failover.

## 4. Fitting it together: main lane, takeover, hand-back

### 4.1 The router is the product

Neither Copilot nor Qwen4 decides anything by itself. The piece you build is a small router that owns a job queue and, for each job, chooses a lane: Copilot cloud (CLI non-interactive, or cloud agent/automation for repo work), or local Qwen4 (through Ollama or llama.cpp, called directly over its OpenAI-compatible endpoint, or through Copilot CLI with the local model selected, or through Hermes with a custom provider). Job state lives outside the model — task text, repo, branch, files touched, test results, retry count — so a takeover resumes the job, not just the conversation. Prompts, tool definitions, and output formats should be identical across lanes wherever possible, so a job does not care which brain ran it.

### 4.2 Detecting “Copilot is out” before it costs money

Use four signals together; no single one is enough.

1. **Hard stop first.** Set the additional-usage budget to $0 with “stop usage when budget limit is reached” on individual plans, or disable paid usage / set a $0 user-level budget in an organisation. Without this, Copilot will happily bill overage and the local lane may never trigger. This single setting is the foundation of the whole design.
2. **Preflight budget check.** Poll the billing usage API on a schedule and keep a local ledger of estimated credits per job. The opened API page verifies organisation and enterprise AI-credit usage endpoints (for example `GET /organizations/{org}/settings/billing/ai_credit/usage`), user endpoints for personally billed usage, and responses carrying product, SKU, model, unit type, price per unit ($0.01 per AI credit in the example), quantities, amounts, and token fields. It is a reporting API, so treat it as a fuel gauge checked before departure, not as real-time admission control. If estimated remaining credits are below the job’s expected cost plus a safety margin, route local immediately.
3. **Failure classification.** Capture CLI and agent exit status and error output, and classify quota/budget exhaustion, rate limiting, and auth failure separately. Quota or budget failure opens the circuit breaker until reset; rate limiting means back off and retry later, possibly on the local lane; auth failure means stop and surface it, because silently falling back forever would hide a broken login. Exact Copilot quota error codes and messages are **NOT CHECKED**, so build the classifier from real failures you observe in testing, and log the raw error every time.
4. **Circuit breaker with a calendar.** Once tripped for quota, stay local until after 00:00 UTC on the first of the next month, then run one small probe job on Copilot before reopening the gate. That prevents a thundering herd of queued jobs burning the fresh allowance in the first hour, and it verifies the reset actually happened.

Hermes fits this design well on the local side: its opened documentation describes credential pools, primary-model fallback, and auxiliary-task fallback triggered by 429 after retries, 500/502/503 after retries, 401/403 and 404 immediately, and repeated malformed or empty responses, plus custom OpenAI-compatible providers with a base URL and optional key. But be clear-eyed: a Copilot subscription is not a generic OpenAI-compatible API, so Hermes cannot transparently fall back “from Copilot” mid-stream. The fallback decision happens at job dispatch, in your router. n8n can play the scheduler/queue/router role — calling a Copilot CLI wrapper, calling the local endpoint, branching on errors, holding the circuit-breaker state — but n8n’s official node, credential, and error-handling specifics are **NOT CHECKED** in this research, and nothing verified says n8n can call a Copilot subscription directly. Keep n8n, if used, as the traffic controller, not as a pretend Copilot client.

### 4.3 Hand-back, and keeping local knowledge current offline

Hand-back is the mirror of takeover: at the monthly reset, probe, then gradually shift the queue back to Copilot, starting with jobs that benefit most from cloud models and leaving bulk and routine work local if it is coping. Do not dump the entire backlog on the fresh allowance. For offline RAG, keep the index on the laptop, sync source snapshots while online, embed locally or precompute embeddings before going offline, queue index updates made while offline, and version the index with source timestamps and hashes so the local brain can say how stale its knowledge is. Enforce a single writer for the index: local and cloud processes must never write it at the same time. When connectivity returns, reconcile queued changes, re-embed only changed chunks, and record what changed. The local lane should always answer from the last synced index and label staleness plainly rather than pretending to be current.

### 4.4 Overlap, competition, and risks

Copilot and local Qwen4 overlap as coding/chat brains but compete on different axes: Copilot sells frontier models, repo-native agent tooling, code review, and zero local hardware burden, metered by the token; Qwen4 sells privacy, offline operation, and zero marginal cost per token, paid for in RAM, disk, electricity, and your maintenance time. Ollama, llama.cpp, LM Studio, LocalAI, and Jan all compete to serve the same local model; pick one primary and keep a second as a spare, because running two servers against 22+ GB of model weights is how a laptop runs out of memory. The main risks: flex credits shrinking; frontier-model jobs silently eating a month’s allowance; rate limits throttling a too-eager bot; the local machine lacking the RAM Qwen4 needs; boot behaviour that turns out to be login-only when you needed pre-sign-in; provider configuration files holding credentials in plain text (GitHub warns about exactly this — keep such files private and out of repositories); and an organisation paid-usage default billing past the pool because nobody turned it off. Every one of those has a mitigation above, but none of them mitigates itself.

## 5. Ratings against plain chatbots

Rated for this job — an unattended background brain with automatic backup — not as general products. “Win” means clearly better than a plain chatbot for this job, “toolbox” means useful in a supporting role, “loser” means the wrong tool for this job today.

| Pick | Rating | Confidence | Why |
|---|---|---|---|
| Copilot Pro+ as main lane | **Win** | High | Verified price/allowance, CLI + cloud agent + code review, documented unattended modes, hard budget stop |
| Copilot Pro as starter | **Win** (light use) | High | Cheapest paid test; too small for hourly medium jobs |
| Copilot Max | **Toolbox** | Medium | Only tier fitting hourly medium jobs; half its allowance is flex; buy only on measured need |
| Copilot Free / Student as main lane | **Loser** | Medium | Allowance amount unverified, auto models only, no code review on Free |
| Business / Enterprise for one laptop bot | **Loser** | High | Fewer included credits per dollar; value is org control, not capacity |
| Ollama serving Qwen4 | **Win** | Medium-high | Qwen-supported runtime, verified OpenAI endpoint, Copilot CLI auto-discovers it; boot-service behaviour unverified |
| llama.cpp server serving Qwen4 | **Win** | Medium | Qwen-supported, minimal and controllable; server/boot specifics not firsthand-verified here |
| LM Studio llmster | **Toolbox** | Medium | Verified headless + Qwen4 listing; licence and pre-sign-in service unverified |
| LocalAI | **Toolbox** | Medium | MIT, dual API formats; heavier platform, Windows app experimental, Qwen4 unverified |
| Jan | **Toolbox** for human chat, **loser** as boot brain | Medium | Verified local API, but desktop/settings-first flow |
| Foundry Local / Windows AI / AI Toolkit for Qwen4 brain | **Loser** today | Medium | No opened evidence of Qwen4-35B support; catalog example was 0.5B |
| WSL2 as serving layer | **Toolbox** | Low-medium | Works in principle via inner server; extra layer, details unverified |
| Hermes fallback + custom provider | **Win** | Medium-high | Documented fallback triggers and custom OpenAI-compatible providers |
| n8n as router | **Toolbox** | Low | Plausible traffic controller; official specifics NOT CHECKED |

## 6. NOT CHECKED list

- Exact Copilot Free and Student AI-credit allowance amounts — opened pages confirm an allowance exists but do not state the amount.
- Exact model availability by tier and client — the supported-models page opened but its plan-by-model tables did not render in fetched text.
- Exact Free eligibility for the Copilot cloud/coding agent, as distinct from “Copilot in the cloud” being available on all plans.
- Exact Copilot quota/budget error codes and messages — build the classifier from observed failures.
- Full acceptable-use/terms position on unattended/bulk automation beyond the opened rate-limit page.
- Whether every Copilot CLI BYOK/local-model path is credit-free on every plan, and whether any automatic in-CLI fallback exists — design assumes router relaunch.
- Smaller official Qwen4 sizes, if any; per-quantization GGUF sizes and measured Windows RAM/VRAM per runner beyond LM Studio’s 21.50 GB / 22 GB figures.
- Ollama exact Qwen4 library tag/size, licence, and true pre-sign-in Windows service behaviour.
- llama.cpp official server README details, licence, and Windows service behaviour — not opened firsthand in this pass.
- LM Studio app licence/terms and pre-sign-in service behaviour.
- Foundry Local catalog, requirements, preview/terms, and service behaviour; Windows AI/ML and AI Toolkit Qwen4 support, endpoints, and terms.
- WSL2 systemd, GPU passthrough, localhost forwarding, and stay-alive-without-session behaviour.
- LocalAI Qwen4 support and Windows boot behaviour; Jan licence, Qwen4 support, and boot behaviour.
- n8n official node/credential/error-handling specifics and any direct Copilot-subscription calling.

## 7. Sources opened firsthand, all read 2026-12-12

- Plans for GitHub Copilot — https://docs.github.com/copilot/get-started/plans — read 2026-12-12
- Requests in GitHub Copilot (legacy) — https://docs.github.com/en/copilot/concepts/billing/copilot-requests — read 2026-12-12
- Usage-based billing for individuals — https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing — read 2026-12-12
- Usage-based billing for organizations and enterprises — https://docs.github.com/en/copilot/concepts/billing-and-usage/organizations-and-enterprises/billing — read 2026-12-12
- Supported AI models in GitHub Copilot — https://docs.github.com/en/copilot/reference/ai-models/supported-models — read 2026-12-12
- GitHub Copilot cloud agent — https://docs.github.com/en/copilot/concepts/agents/cloud-agent/about-cloud-agent?cb2=20260723154059 — read 2026-12-12
- Models and pricing for GitHub Copilot — https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing — read 2026-12-12
- Running GitHub Copilot CLI programmatically — https://docs.github.com/en/copilot/how-tos/copilot-cli/automate-copilot-cli/run-cli-programmatically — read 2026-12-12
- Adding LLM models to GitHub Copilot CLI (BYOK / Ollama / local) — https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/use-byok-models — read 2026-12-12
- GitHub Copilot code review — https://docs.github.com/en/copilot/concepts/agents/code-review — read 2026-12-12
- Model multipliers for annual plans on request-based billing (legacy) — https://docs.github.com/en/copilot/reference/copilot-billing/request-based-billing-legacy/model-multipliers-for-annual-plans — read 2026-12-12
- Usage limits for GitHub Copilot — https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/usage-limits — read 2026-12-12
- Billing usage REST API — https://docs.github.com/en/rest/billing/usage — read 2026-12-12
- Qwen/Qwen4-35B-A3B-FP8 model card — https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8/blob/4d35041fcd017a5608bd83bb65388757919d029c/README.md — read 2026-12-12
- Qwen4 on LM Studio — https://lmstudio.ai/models/qwen4 — read 2026-12-12
- Run LM Studio as a service (headless) — https://lmstudio.ai/docs/developer/core/headless — read 2026-12-12
- Integrate with inference SDKs, Foundry Local — https://learn.microsoft.com/en-ie/azure/foundry-local/how-to/how-to-integrate-with-inference-sdks — read 2026-12-12
- Ollama OpenAI compatibility — https://docs.ollama.com/api/openai-compatibility — read 2026-12-12
- mudler/LocalAI repository — https://github.com/mudler/LocalAI — read 2026-12-12
- Jan Local API Server — https://docs.jan.ai/desktop/api-server — read 2026-12-12
- Hermes Agent Fallback Providers — https://hermesagent.com/docs/user-guide/features/fallback-providers — read 2026-12-12
