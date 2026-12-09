# QWEN + DEEPSEEK 2026-12 — Qwen as a third Folder Agent chat and as a free tier next to DeepSeek

FOR: Micah (APCCS builder bot control panel, Folder Agent chat #3) · FROM: OpenCode (research) · ABOUT: how Qwen (Alibaba) fits next to DeepSeek — as a third signed-in web chat the Folder Agent drives, and as part of the cheap-to-expensive switching.

Every figure is quoted from the page named beside it and **date-checked 2026-12-09**. `NOT FOUND` means the source was read and does not publish it; nothing here is guessed. A follow-up bot should re-open each link. All routes below are **free**: consumer chat, the 90-day API trial, open-weight local models, or existing free gateways. No paid key is needed to follow any recommendation. This is code/builder research only; see §7 for the family-law data rule.

**Two warnings up front.**
1. **Qwen's consumer terms explicitly ban bots and automated extraction** — stronger than DeepSeek's. Driving chat.qwen.ai with the Folder Agent is, on a plain reading, a terms breach. Treat Qwen chat as a manual fallback, not an automation lane.
2. **There is no free Qwen API route today.** OpenRouter lists zero free Qwen models, and OpenCode Zen's free roster contains no Qwen. The only official free API is a 90-day, 1M-token-per-model trial in Singapore.

---

## 0. Decision table

| # | Question | Decision | Free route that needs no paid key | Cost | Main risk |
|---|---|---|---|---|---|
| 1 | Qwen4 family | Two models usable today: **Qwen4-Max** (API-only) and **Qwen4-35B-A3B** (open weights, Apache 2.0). Flash/Plus/27B are announced, not shipped. **No Qwen4-Coder exists.** | Open weights + 90-day API trial | $0 | Open Qwen4 is only the 35B/3B tier; the strong one is API-only |
| 2 | Code vs DeepSeek | DeepSeek V4 Pro wins patch-fixing + LiveCodeBench; Qwen3.8 family wins SWE-bench **Pro** and multilingual breadth; the local Qwen4-35B-A3B is weak at long agent/terminal work | Both: DeepSeek V4.1 Flash Free (Zen) + Qwen local | $0 | Benchmarks use different harnesses; do not compare rows blindly |
| 3 | chat.qwen.ai | Free but **unpublished** daily/per-model caps; guest + account; paid tiers; **automation banned by terms** | Free web chat, manual use only | $0 | Terms ban bots; Google sign-in blocked in WebView |
| 4 | Qwen API | Paid; one-line prices below. New user: 1M tokens/model, 90 days, Singapore only. No training without consent; ≤30-day retention; ZDR enterprise-only | 90-day trial | $0 during trial | Trial expires and then bills; Canada not a region |
| 5 | Free routes | **No free Qwen API** on OpenRouter or OpenCode Zen. Free means: consumer chat, 90-day trial, or self-hosted Apache-2.0 weights | Local weights; trial | $0 + hardware | Free gateway roster rotates; no Qwen today |
| 6 | Pairing | Four patterns: Qwen-local writes / DeepSeek-free reviews; DeepSeek-free writes / Qwen-local reviews; Qwen-local cheap tier → DeepSeek-free mid → DeepSeek Pro top; **different-company second reviewer** | Yes, all $0 | $0 (local electricity only) | Local Qwen quality; chat automation banned |
| 7 | Data rule | "Builder code only, never family-law text" is **necessary but not sufficient** for the consumer chat; it is sufficient for local weights or a ZDR API workspace | Local weights; ZDR API | $0 / paid | Consumer chat trains by default unless opted out and bans bots anyway |
| 8 | Folder Agent chat #3 | Doable but **not** a copy-paste of DeepSeek: login, DOM and limit detection need an on-device test; ~2–4 days | — | $0 | Google OAuth in WebView; limit text is the only reliable signal |

**One-line recommendation.** Add Qwen as a **manual** third chat now; add **Qwen4-35B-A3B (Apache 2.0) or Qwen3.5-8B local** as the free reviewer/writer lane for code; do **not** build automated Qwen-chat scraping, and do **not** put real case text in any Qwen consumer chat.

---

## 1. Qwen4 family today (checked 2026-12-09)

| Model | Status | Size / active | Context | Licence | Notes |
|---|---|---|---|---|---|
| **Qwen4-Max** (`qwen4-max`) | Shipped 2026-11-16, **API-only** | 2.4T total / 71B active (+328B n-gram) | 1M | Proprietary (hosted) | Flagship; 262K shared thinking+answer output; tool calls, web search, vision |
| **Qwen4-35B-A3B** | Shipped 2026-12-04, **open weights** | 35B total / 3B active (+20B n-gram, +2B MTP) | 1,048,576 native | **Apache 2.0** | The first open Qwen4; vision; llama.cpp/Ollama/MLX supported |
| Qwen4-Flash / Plus / 27B | Announced at Apsara, **not shipped** | — | — | — | Names only; no IDs or weights found |
| Qwen4-Coder | **Does not exist** | — | — | — | A "32B-A3B / 82% SWE" spec was a database error; see §2 |

Sources:
- GitHub `QwenLM/Qwen4` — "enabling a native 1,000,000-token context window" — and news: "2026-12-04: Qwen4-35B-A3B is now available" ([github.com/QwenLM/qwen4](https://github.com/QwenLM/qwen4), checked 2026-12-09).
- Hugging Face card — "License: apache-2.0"; "Number of Parameters: 35B with 3B activated"; "Context Length: 1,048,576 natively" ([huggingface.co/Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B), checked 2026-12-09).
- Alibaba Model Studio — "35 billion total parameters, approximately 3 billion activated" ([qwen4-35b-a3b](https://www.alibabacloud.com/help/en/model-studio/qwen4-35b-a3b), last updated 2026-12-04).
- Alibaba blog — "2.4-trillion-parameter backbone and only 71B activated per token"; "No. Qwen4-Max is hosted only" ([Qwen4-Max blog](https://www.alibabacloud.com/blog/qwen4-max-one-flagship-for-complex-work-at-a-price-that-scales_603806), 2026-11-23).
- "No such model exists on any Qwen repository" for Qwen4-Coder ([CellCog](https://cellcog.ai/blog/qwen-4-release-date/), 2026-09-04); "there is no Qwen 4 Coder to download" ([LLMCheck](https://llmcheck.net/blog/qwen-4-coder-review), updated 2026-11-28).

**Older open tiers still worth using.** Qwen3.8-27B is dense, 27B, 256K native (up to 1M), **Apache 2.0**, ~18 GB at 4-bit. Qwen3.8-Flash-Next is 125B total / 6B active (+51B n-gram) under the **Qwen Community License 1.0**, not Apache 2.0. Qwen3.5-4B/8B are Apache 2.0 and small enough for a phone. Sources: [Qwen3.8-27B licence summary](https://sysart.consulting/insights/qwen-3-8-self-hosting/), 2026-11-17; [Qwen Community License 1.0 text](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/main/LICENSE), checked 2026-12-09.

**Coding-specialised line.** The dedicated line is **Qwen-Coder**, not Qwen4-Coder. Qwen3-Coder-Next (Feb 2026) is open-weight, 80B total / 3B active, and its card claims **70.6 on SWE-bench Verified**; Qwen3-Coder-480B is the older large one; `qwen3-coder-flash` is the API model but is **retired on 2027-03-01 and closes to new purchases 2026-12-30**. Alibaba's own page now says: "It is recommended to use the latest general-purpose model instead of the Qwen-Coder model" ([Qwen-Coder page](https://www.alibabacloud.com/help/en/model-studio/qwen-coder), 2026-11-24; retirement date [models.dev](https://github.com/anomalyco/models.dev/blob/dev/providers/alibaba/models/qwen3-coder-flash.toml), checked 2026-12-03). Treat Qwen3.8 general models as the current code models.

---

## 2. Where Qwen is strong or weak at code vs DeepSeek

**Read this with care:** the numbers come from different harnesses and scaffold versions. Compare within a benchmark, not across the table.

### Both sides, benchmark by benchmark

| Benchmark | DeepSeek | Qwen | Reading |
|---|---|---|---|
| **SWE-bench Verified** (Vals AI neutral harness) | DeepSeek V4 Pro 0813 **96.40%** | Qwen4 open has no Verified score; Qwen3-Coder-Next cards **70.6%** | DeepSeek is the patch-fixing leader; Qwen's open coder is far behind |
| **SWE-bench Pro (public)** | DeepSeek V4 Pro **55.40** | Qwen3.8-Flash-Next **62.50**; Qwen3.8-27B **61.70** | Qwen's general 3.8 family is stronger on the harder Pro set |
| **LiveCodeBench** | DeepSeek V4 Pro **87.53** (Vals) / **92.0–93.5** (vendor) | Qwen3.8-Flash-Next **91.90**; Qwen3.8-27B **90.30** | Near parity; DeepSeek edges the top row |
| **Aider Polyglot** | DeepSeek V4 Pro **73.8%**; V4.1 Flash 85.8% within two tries | Qwen3.5-397B-A17B **84.4%** within two tries; Qwen3.8-27B 69.3% | DeepSeek V4 Pro is weaker on multi-language edits; Qwen's big MoE is competitive |
| **Terminal / agentic** | V4 Pro Terminal-Bench 2.1 **87.9**; DeepSWE **62.7** | Qwen4-35B-A3B Terminal-Bench 4.1 **21.2**; DeepSWE **61.8**; FrontierCode-AA **16.1** | The **local** Qwen4 open model is weak at long agent work; DeepSeek is built for it |
| **HumanEval+** | NOT FOUND | NOT FOUND | Neither current card publishes it; SWE/LiveCodeBench cover the same ground better |

Sources: [Fireworks DeepSeek V4 Pro](https://fireworks.ai/blog/DeepSeekV4Pro-Fable5) — "SWE-Bench Verified (500) … 95.2%", "Aider Polyglot (225) … 73.8%", 2026-08-26. [Vals AI DeepSeek V4 Pro 0813](https://www.vals.ai/models/deepseek_deepseek-v4-pro-0813) — "SWE-bench … 96.40%", "LiveCodeBench … 87.53%", checked 2026-12-09. [DataLearner code board](https://www.datalearner.com/leaderboards/category/code) — Qwen3.8-Flash-Next "LiveCodeBench 91.90", "SWE-Bench Pro 62.50", "Multilingual 81.00"; DeepSeek V4 Pro "55.40" Pro, updated Dec 2026. [HF Qwen4-35B-A3B eval](https://huggingface.co/Qwen/Qwen4-35B-A3B) — "Deep Swe … 61.8", "Terminalbench 4 1 … 21.2"; and [AiMOS Aider runs](https://github.com/AI-Development-Work/aimos-benchmark-results) — "Qwen3.5-397B-A17B … 84.4%", "DeepSeek-V4.1-Flash-1017 … 85.8%", updated 2026-11-25.

### Where Qwen is strong
- **Hard repo patches on the Pro set:** Qwen3.8-Flash-Next and Qwen3.8-27B both beat DeepSeek V4 Pro on SWE-bench Pro public (62.5 / 61.7 vs 55.4).
- **Multilingual edits:** Qwen3.8-Flash-Next reports **81.0** on SWE-bench Multilingual vs 76.2 for DeepSeek V4 Pro.
- **LiveCodeBench:** within a point or two of DeepSeek.
- **Cheap open local option:** Qwen4-35B-A3B is Apache 2.0 and runs on consumer hardware.

### Where Qwen "can't do everything"
- **Long multi-file agent work:** the open Qwen4-35B-A3B scores **21.2** on Terminal-Bench 4.1 and **16.1** on FrontierCode-AA. DeepSeek V4 Pro is a terminal/agent specialist (Terminal-Bench 2.1 **87.9**, Toolathlon **74.1**). Different benchmark versions, but the direction is clear: the local Qwen is a helper, not an autonomous multi-file agent.
- **Completion, not just compile:** a private bug-fix test found "10 of its 27 attempts ended without a patch" even though all 17 submitted patches compiled ([omidsaffari](https://omidsaffari.com/blog/qwen-4-benchmarks), checked 2026-12-06). Good line-level coder, inconsistent finisher.
- **Tool use / instruction following:** Qwen4-35B-A3B advertises function calling, but its low Terminal/agent scores show tool loops are its weak spot. No published instruction-following score was found → `NOT FOUND`.
- **The strong Qwen is API-only:** Qwen4-Max (#6 CodeArena, 48.5 Terminal-Bench 4.0) has no weights, so the free/local route never gets the flagship.

---

## 3. The chat.qwen.ai web app (checked 2026-12-09)

**Free-tier limits — none published.** "Qwen doesn't publish a daily number for free chats" ([LaoZhang](https://blog.laozhang.ai/en/posts/qwen-usage-limits), 2026-11-02). The web build holds placeholders like `{{number}} chats remaining today` and `{{number}} credits/day limit`; the server fills the number. A signed-in user gets **40 video credits/day** (the only daily number Qwen states). Paid tiers: Go/Lite ~$4–5.99, Plus ~$19–29, Pro ~$99–137.98/month; they raise caps but still print no per-day chat count.

**Exact strings the Folder Agent can detect** (English build 0.3.28, read from public translation files, 2026-11-02):
- `"You've reached the guest chat limit. Log in to continue."`
- `"The free quota has been used up. Please log in to experience more features of Qwen."`
- `"Today's chat limit has been reached"` / `"You've reached today's usage limit. Subscribe to unlock additional quota…"`
- `"The usage limit for the current model has been reached. You can continue asking questions, and alternative models will be used…"`
- `"You have reached the daily usage limit. Please wait {{num}} hours before trying again."`
- `"Chat limited: too many requests per minute (60 per minute)."`
- `"File upload limited: too many files uploaded per minute (20 per minute)."`
- `"Limit exceeded. Max 6 files (Images: 20MB, Videos: 200MB)."`
- `"Insufficient credits. Please upgrade your subscription to unlock more credits."`
- Counter labels: `"{{number}} chats remaining today"`, `"{{number}} credits/day limit"`, page labels **My quota**, **Reset time**, **Week usage**.
Source: [LaoZhang limit-message table](https://blog.laozhang.ai/en/posts/qwen-usage-limits), 2026-11-02.

**Because no number is published, measure the real limit on the phone.** Proposed loop for the Folder Agent: pick one model, send identical one-word prompts until the first limit string appears, log `(timestamp, model, count, exact string)`, stop immediately, and never retry past the message. This is measurement, not evasion — but see the terms below before automating it at all.

**Sign-in options.** Email, Google, Apple, GitHub ([Launchpad](https://www.launchpadhq.io/platform/qwen/guide), checked 2026-12-09). Guest mode exists but Qwen's Usage Policy says "You must log in using a secure and active Qwen account" ([qwen.ai/usagepolicy](https://qwen.ai/usagepolicy), effective 2026-09-08).

**Android WebView.** `NOT DOCUMENTED` for Qwen specifically. But Google's policy blocks its OAuth inside embedded WebViews: "Google does not support the use of embedded webviews for sign-in" ([Google Identity](https://developers.google.com/identity/siwg/best-practices), checked 2026-12-09), producing `403: disallowed_useragent`. So the **Google** button will likely fail inside the Folder Agent's WebView; **email/password** may work; **Apple/GitHub** need testing. Mark this as an on-device test. Do not spoof the user-agent to hide the WebView.

**Terms on automated use — quoted (this is the blocker).** The Service Agreement (effective 2026-09-10) forbids "using bots to access the Service" and "Extracting data or outputting content through automated or programmatic means" ([chat.qwen.ai terms](https://chat.qwen.ai/legal-agreement/terms-of-service), checked 2026-12-09). It also says: "The Services are for private and non-commercial use only." This is **stronger** than DeepSeek's terms (the #221 review found DeepSeek bans scraping but not automating your own chat). Qwen bans the automation itself, not just scraping.

**Data/training (consumer chat).** No in-app training switch; opt out by email: "You may opt out of model training by notifying us at privacy@qwen.com" ([terms, via Whizi](https://whizi.io/resources/is-qwen-free/), 2026-11-14). Thumbs-up/down feedback is still used after opt-out.

---

## 4. The Qwen API — Alibaba Cloud Model Studio, international (checked 2026-12-09)

**Prices, one line (Singapore/International, USD per 1M tokens):** Qwen4-Max $1.50 in / $4.50 out (cache hit $0.075); Qwen3.8-Max $2 / $6; Qwen3.7-Max $2.50 / $7.50; Qwen3.7-Plus $0.40 / $1.60; Qwen3.8-Flash $0.15 / $0.47; qwen-plus $0.40 / $1.20 non-thinking ($4 thinking), rising to $1.20 / $3.60 / $12 above 256K; qwen3-coder-flash $0.30 / $1.50 up to 32K, rising to $1.60 / $9.60 above 256K. ([Model pricing](https://www.alibabacloud.com/help/en/model-studio/model-pricing), last updated 2026-12-05; [Qwen3-Coder-Flash](https://www.alibabacloud.com/help/en/model-studio/qwen3-coder-flash), 2026-10-11.)

**Free quota.** New users get "typically 1,000,000 tokens" **per model**, "valid for 90 days", **Singapore region only**, and it bills pay-as-you-go after it runs out unless "Free Quota Only" is on. Since 2026-10-29 new accounts get **no** free quota on 209 older IDs (including qwen-plus/qwen-max); qwen4-max and qwen3.8-max still show 1M. Sources: [new-user free quota](https://www.alibabacloud.com/help/en/model-studio/new-free-quota), via [Sharkly](https://sharkly.ai/blog/is-qwen-code-free/), 2026-10-23; [LaoZhang](https://blog.laozhang.ai/en/posts/qwen-usage-limits), 2026-11-02.

**Data terms.** Standard policy: prompts/responses "retained for no longer than 30 days"; Zero Data Retention (ZDR) is an **enterprise** control; under ZDR "we will not use your business data … to train … any foundation model" without consent. ZDR regions: "Singapore, US (Virginia), Germany (Frankfurt), China (Hong Kong), Japan (Tokyo)". Separately, the privacy notice says Alibaba Cloud "will never use your data for model training". Sources: [Data Retention Policy](https://www.alibabacloud.com/help/en/model-studio/data-retention-policy), 2026-11-17; [privacy notice](https://www.alibabacloud.com/help/en/model-studio/privacy-notice), 2026-10-10.

**Regions / Canada.** Model Studio offers Singapore, China (Beijing), China (Hong Kong), US (Virginia), Germany (Frankfurt) and Japan (Tokyo). **Canada is NOT offered.** For a Canadian user the nearest endpoints are **US (Virginia)** or **Singapore**; Singapore is the one that carries the free quota. A "Global" workspace can route to any node, so choose a region-specific workspace if location matters. Sources: [Regions list, via Troiana](https://troiana.net/guides/qwen), 2026-11-05; [Data Retention Policy](https://www.alibabacloud.com/help/en/model-studio/data-retention-policy), 2026-11-17.

---

## 5. Free routes (free lanes only; checked 2026-12-09)

| Route | Qwen free? | What you actually get | Catch |
|---|---|---|---|
| **chat.qwen.ai** | Yes, manual | Free web/app chat; caps unpublished | Terms ban bots/automation; private non-commercial only |
| **Model Studio trial** | Yes, 90 days | 1M tokens **per model**, Singapore | Expires and then bills; no Canada region |
| **OpenRouter** | **No** | "OpenRouter lists none of its 43 Qwen models as free" | All Qwen rows are paid |
| **OpenCode Zen** | **No** | Qwen3.8 Max / Flash / 3.7 Max are paid; Qwen3 Coder 480B deprecated 2026-02-06 | Free roster has no Qwen |
| **Hugging Face Inference Providers** | No | Qwen4-35B-A3B is served, but billed | Paid per token |
| **Self-host open weights** | Yes | Apache 2.0: Qwen4-35B-A3B, Qwen3.8-27B, Qwen3.5-4B/8B | Your hardware/electricity |
| **ModelScope free API** | Image only | Free daily cap for Qwen-Image | Not a chat/code model |

Sources: [Whizi](https://whizi.io/resources/is-qwen-free/) — "none of its 43 Qwen models as free", 2026-11-14. [OpenCode Zen docs](https://opencode.ai/docs/zen) — free list and "Qwen3 Coder 480B | February 6, 2026", checked 2026-12-09. [HF Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B) — "Powered by OpenRouter", checked 2026-12-09.

**OpenCode Zen free list has no Qwen.** The 11–13 free models are Big Pickle, Tidepool/Seaglass/Iceman/Tinsel/SubQ stealth models, DeepSeek V4.1 Flash Free, Flint 40B Free, Hy4 Flash Free, MiMo-V2.6-Flash Free, Nemotron 3.5 Lightning/Super VL Free and Jev. DeepSeek V4.1 Flash Free is the free coding lane; Qwen is absent ([OpenCode Zen](https://opencode.ai/docs/zen), checked 2026-12-09; [LLM Price Index](https://llmpriceindex.smelterlabs.ai/free/opencode/), 2026-12-06).

### Small Qwen that fits a 16 GB phone (Nothing Phone 3, Termux + llama.cpp)

| Model | 4-bit size | Licence | Expected decode | Verdict for builder work |
|---|---|---|---|---|
| **Qwen3.5-4B** | ~2.4–3.5 GB | Apache 2.0 | ~5–15 tok/s on a flagship; a Pixel-7-class 4B ran ~4–8 tok/s sustained | Snippets, tests, regex, docs; **not** multi-file |
| **Qwen3.5-8B** | ~4.5–5 GB | Apache 2.0 | ~5–8 tok/s on 12–16 GB; slower hot | Better reasoning; still not a full builder |
| Qwen3.8-27B | ~18 GB | Apache 2.0 | does not fit | Needs a 24 GB+ desktop |
| Qwen4-35B-A3B | ~18–20 GB (35B weights; 3B active) | Apache 2.0 | ~10 tok/s on 16 GB **Mac** (unified), not a phone | Phone 16 GB cannot load it; 3B speed only helps a machine that fits it |

Sources: [Big Iron Android guide](https://www.bigiron.cc/guides/local-llms-on-an-old-android-phone) — "Qwen3 4B - roughly 2.4–2.8 GB resident", 2026-07-22; [Toolhalla](https://toolhalla.ai/blog/qwen-3-5-small-best-llm-for-phone-2026) — 16 GB: "Qwen 3.5 8B (Q8), ~6 tok/s", 2026-03-16; [llamaperf M4 16GB](https://llamaperf.com/gpu/m4-16gb) — "Qwen4 35B (3B active) … 10.0 tokens/s", checked 2026-12-09; [Sysart](https://sysart.consulting/insights/qwen-3-8-self-hosting/) — Qwen3.8-27B ~18 GB at 4-bit, 2026-11-17.

**Free server / GitHub Actions on CPU.** Only the 4B/8B sizes are realistic. Expect single-digit tok/s on a 4-core CPU runner against a few tok/s on a phone class chip (estimate; no published runner benchmark found → `NOT FOUND`). A standard GitHub-hosted runner has ~16 GB RAM, so Qwen4-35B-A3B at Q4 (~18–20 GB) does **not** fit; the 4B/8B do. Licence is Apache 2.0, so commercial builder use is allowed. **Code quality at 4B/8B is fine for one-file changes and tests, not for a multi-file PR.**

**Licence caveat.** Qwen3.8-Flash-Next is **Qwen Community License 1.0**, not Apache 2.0: commercial products over 100M MAU / $20M monthly revenue must display the model name, and any "Model as a Service" or **"AI Work Assistant"** business needs a separate Qwen licence at any size; internal use that serves no third party is exempt. If APCCS ever ships as a commercial coding assistant, use Apache-2.0 weights (Qwen4-35B-A3B, Qwen3.8-27B, Qwen3.5) or get a licence. Sources: [LICENSE file](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/main/LICENSE), checked 2026-12-09; [Gigabit licence summary](https://gigabit.agency/insights/qwen-for-business/), 2026-11-30.

---

## 6. The DeepSeek + Qwen pairing for APCCS

Free routes only: **DeepSeek V4.1 Flash Free** (OpenCode Zen, zero retention, free) and **Qwen local** (Apache-2.0 weights) or the **Qwen 90-day trial**. Qwen consumer chat is excluded from automation by its terms, so it cannot be a bot lane.

### Pattern A — Qwen writes, DeepSeek reviews (free)
- **Run:** Qwen3.5-8B local (or Qwen4-35B-A3B on a machine that fits it) drafts the patch; DeepSeek V4.1 Flash Free reviews the diff in OpenCode.
- **Cost:** $0 (electricity only). **Risk:** local Qwen misses multi-file context and may not finish; DeepSeek reviewer must be told to check tests, not just prose.
- **Fits:** #201 cheap tier → mid tier; child panel gets a free writer and a free reviewer with no budget spend.

### Pattern B — DeepSeek writes, Qwen reviews (free)
- **Run:** DeepSeek V4.1 Flash Free writes; Qwen local reviews for a different-company second opinion.
- **Cost:** $0. **Risk:** Qwen local is the weaker reviewer; use it as a **sanity check**, not the sole gate. It can still satisfy the "different model/provider lane" requirement for a second-bot verdict if it is given a strict checklist.
- **Fits:** the second-reviewer slot in the auto-merge path; child panel reviewer lane.

### Pattern C — three-tier cascade (free → free → cheap paid)
- **Run:** Qwen3.5-4B/8B local = cheap pre-filter; **DeepSeek V4.1 Flash Free** = mid coder; **DeepSeek V4 Pro API** = only for tasks the free lanes fail or that touch many files.
- **Cost:** first two $0; top tier ≈ **$0.31 per solved SWE-bench task** and **$0.04 per LiveCodeBench task** (Fireworks), off-peak DeepSeek pricing is half. **Risk:** escalation rules must be explicit or the paid tier creeps in; Qwen local failures can look like task failures.
- **Fits:** #201 cascade exactly — cheap tier is local Qwen, mid is free DeepSeek, top is paid DeepSeek. Child panel budget only needs to cap the paid top tier.

### Pattern D — different-company second reviewer (recommended)
- **Run:** primary builder is DeepSeek; second reviewer is **Qwen local** (Apache-2.0), or vice versa. Both are Chinese labs but different companies, so the "different model/provider lane" condition is met.
- **Cost:** $0. **Risk:** the reviewer must run in a separate process/lane so it is genuinely independent; a shared prompt can bias both. Never use Qwen consumer chat as the reviewer — automation is banned.
- **Fits:** AGENTS.md auto-merge second-bot `REVIEW VERDICT: PASS`; child panel "reviewer" role.

**Where each might fail the cost test.** Qwen4-Max is the only Qwen that matches DeepSeek's top reasoning, and it is **API-only and paid** ($1.50/$4.50). The free Qwen routes never give you the flagship, so a "Qwen as top tier" plan is paid, not free. Use Qwen as the **cheap/reviewer** lane and DeepSeek as the **hard-reasoning/top** lane.

---

## 7. Data rule — builder and code work only; no real family-law text

**Proposed rule:** APCCS builder/code work only; real family-law case text must never go to these consumer chats.

**Is that enough? No — for the consumer chat it is necessary but not sufficient.**
- The Qwen chat terms ban "using bots to access the Service" and "Extracting data … through automated or programmatic means", so **automating** the chat is a breach even with only code text.
- The same terms say "The Services are for private and non-commercial use only." If APCCS work is for clients or a product, that clause is a second problem, independent of the content.
- Chat data is used for training by default; opt-out is by emailing `privacy@qwen.com`, and feedback still trains.

**What is sufficient:**
- **Local Apache-2.0 weights** (Qwen4-35B-A3B, Qwen3.8-27B, Qwen3.5-4B/8B): the code never leaves the machine; the licence governs, not the consumer terms. Best default for builder work.
- **Model Studio API with a ZDR workspace**: "we will not use your business data … to train" and prompts deleted after inference; standard retention is ≤30 days without ZDR. Use for code you would not put on a phone; still **not** for real family-law text.
- **Consumer chat:** manual, synthetic/public code only; no automation; no case text, ever.

The rule should be enforced in the pipeline, not just written down: a guard that refuses prompts containing case-file paths or known party names before any Qwen call, and a hard block on the chat profile when the task is not code.

---

## 8. Adding Qwen as a third chatbot profile in the Folder Agent

Described from public info only; anything marked **TEST** needs an on-device run. No private-repo code was copied.

| Element | What it needs | Status |
|---|---|---|
| **URL** | `https://chat.qwen.ai/`; signed-in chat | Public |
| **Sign-in** | Email, Google, Apple, GitHub. Google OAuth is blocked in Android WebViews; use email inside the WebView or a Chrome Custom Tabs hand-off with cookie hand-back | **TEST** |
| **Model / mode** | Model menu top-left; "Auto" mode button; guests may see a login wall instead of the menu | Public, **TEST** |
| **Input box** | Prompt textarea/contenteditable in the composer; needs a stable selector | **TEST** |
| **Send button** | Send control beside the composer; Enter may also send | **TEST** |
| **User messages** | User turn blocks in the transcript; selector needs inspection | **TEST** |
| **Reply blocks** | Assistant turn blocks; replies stream token by token | **TEST** |
| **Still generating** | Stop button / streaming cursor present while generating; gone when done | **TEST** |
| **Limit detection** | Match the exact strings in §3; also read the `N chats remaining today` counter and **Reset time** | Public strings, **TEST** |
| **File upload** | 6 files max; images 20MB, videos 200MB; 20 files/minute | Public |

**Effort estimate.** Reusing the existing DeepSeek profile pattern: **~2–4 days** for a careful third profile — one day for DOM selectors and streaming detection, one day for login (email path + Custom Tabs fallback), one day for limit-string detection and tests, plus on-device debugging. If only email login works and Google is not needed, closer to 2 days. If Custom Tabs + cookie hand-back is required, add 1–2 days. Treat as an estimate, not a measurement.

**But the terms decision comes first.** Because Qwen's terms ban bots and automated extraction, the honest options are: (a) keep Qwen as a **manual** chat profile Micah drives, not an automated third lane; or (b) use **local Qwen** for automation and leave the web chat out. Building an automated Qwen chat scraper is the one thing this note recommends against.

---

## Sources checked (2026-12-09) and NOT FOUND

**Official:** [Qwen4 GitHub](https://github.com/QwenLM/qwen4) · [Qwen4-35B-A3B HF](https://huggingface.co/Qwen/Qwen4-35B-A3B) · [Qwen4-35B-A3B Model Studio](https://www.alibabacloud.com/help/en/model-studio/qwen4-35b-a3b) · [Qwen4-Max Model Studio](https://www.alibabacloud.com/help/en/model-studio/qwen4-max) · [Qwen-Coder](https://www.alibabacloud.com/help/en/model-studio/qwen-coder) · [Qwen3-Coder-Flash](https://www.alibabacloud.com/help/en/model-studio/qwen3-coder-flash) · [Model pricing](https://www.alibabacloud.com/help/en/model-studio/model-pricing) · [Data Retention Policy](https://www.alibabacloud.com/help/en/model-studio/data-retention-policy) · [privacy notice](https://www.alibabacloud.com/help/en/model-studio/privacy-notice) · [Qwen Terms of Service](https://chat.qwen.ai/legal-agreement/terms-of-service) · [Usage Policy](https://qwen.ai/usagepolicy) · [Qwen3.8-Flash-Next LICENSE](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/main/LICENSE) · [OpenCode Zen](https://opencode.ai/docs/zen).

**Third-party:** [Vals AI DeepSeek](https://www.vals.ai/models/deepseek_deepseek-v4-pro-0813) · [Fireworks DeepSeek](https://fireworks.ai/blog/DeepSeekV4Pro-Fable5) · [DataLearner code board](https://www.datalearner.com/leaderboards/category/code) · [AiMOS Aider runs](https://github.com/AI-Development-Work/aimos-benchmark-results) · [LaoZhang Qwen limits](https://blog.laozhang.ai/en/posts/qwen-usage-limits) · [Whizi free-Qwen](https://whizi.io/resources/is-qwen-free/) · [Sharkly Qwen Code](https://sharkly.ai/blog/is-qwen-code-free/) · [Troiana Qwen guide](https://troiana.net/guides/qwen) · [Gigabit Qwen licences](https://gigabit.agency/insights/qwen-for-business/) · [Sysart self-hosting](https://sysart.consulting/insights/qwen-3-8-self-hosting/) · [Big Iron Android](https://www.bigiron.cc/guides/local-llms-on-an-old-android-phone) · [llamaperf M4 16GB](https://llamaperf.com/gpu/m4-16gb) · [Toolhalla phone Qwen](https://toolhalla.ai/blog/qwen-3-5-small-best-llm-for-phone-2026) · [Google WebView sign-in](https://developers.google.com/identity/siwg/best-practices).

**NOT FOUND on the pages read:**
- Qwen4-35B-A3B **SWE-bench Verified** score (the card publishes DeepSWE/Terminal-Bench/FrontierCode, not Verified).
- A **HumanEval+** score for Qwen4 or DeepSeek V4 (neither current card lists it).
- A published **free-tier daily chat count** for chat.qwen.ai.
- A published **instruction-following** benchmark for Qwen4-35B-A3B.
- Any **free Qwen** row on OpenRouter or OpenCode Zen.
- A **Canada** Model Studio region.
- An official **Qwen Studio WebView** support statement.

---

## WHAT YOU NEED TO DO NEXT

Nothing is needed from you to read this. When the draft pull request appears, review it and leave it for Micah to merge. The two decisions that need Micah are: (1) keep Qwen chat **manual only** (terms ban bots), and (2) pick local Qwen (Apache 2.0) vs the 90-day API trial for the free reviewer lane.
