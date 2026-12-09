# CAPABILITY MAP 2026-12 — what each tier and model can and can't do, and the switching logic built from it

FOR: Micah (UCLRCDE and APCCS) · FROM: OpenCode (research) · DATE: **2026-12-09**. · ABOUT: issue #268. This file answers the part that must come before certification: **a capability map built from published data and our own research, with every gap marked unknown**, then the switching design that follows from it.

**Status.** Design and published data only. **No model was called, no paid API was used, no key was read and nothing was run** for this file. Free lanes only. All text and fixtures are made up. It cites `research/tools/PROVIDER_SWEEP_2026-12.md`, `research/models/POST_TRANSFORMER_2026-12.md` (PR #226), `research/architecture/ROUTER_SWARM_2026-12.md` (PR #227) and the certification standard `research/prototypes/certification/STANDARD_v0.md` (PR #229, open). Where a source does not publish a number, the cell says **unknown** and is not guessed.

**One-sentence answer.** The published data measures only a few things — mainly legal-reasoning scores and one model's tool support — so most ability cells are **unknown**; therefore the only safe design is a map that refuses to dispatch an unmeasured model to a task, a 5%-of-best minimum bar, and a live context/quality gauge that halts, saves state and recovers. Parts D and H are the free measurement plan that replaces every `unknown`.

**What is known, in one line each.** LegalBench is the only per-model legal score we have; it is legal-reasoning QA, **not** quote accuracy or long-document faithfulness ([C] §2). RULER and NoLiMa show advertised windows are not usable windows, but neither covers the 2026 models we use ([C] §2b, [R] §6.1). One free lane states function calling is supported for MiniMax M3.1 Flash ([W]). The local OLMo micro is measured to 32K, not 64K ([P] §4). Everything else is a gap.

---

## 0. How to read this file

- **Source codes** are used in every ability cell. A level is one of `strong`, `ok`, `weak`, `unknown`; the code in the cell is the source. `U` means **unknown, no published or measured evidence** — it is not a guess and it is not a "probably fine".
- **`ok W` and `ok B`** are *operational* evidence: the model is actually used as the repo's coding/review lane ([W]) or listed as a free coding offer ([B]), but **no pass rate was captured**. Part D replaces this with a measured score.
- **`unknown` is a gate, not a placeholder.** Under §E, an unknown model **cannot take a task** until it is measured.
- Timestamps and run IDs matter. A measured result carries the run ID; a published result carries its benchmark and date.

| Code | Source |
|---|---|
| C | `research/tools/CASELAW_COST_2026-12.md` — §2 LegalBench table (Vals AI, page updated 2026-10-13, read 2026-12-06); §2b RULER/NoLiMa effective context |
| S | `research/tools/PROVIDER_SWEEP_2026-12.md` — prices, advertised context, critic independence, data terms |
| R | `research/architecture/ROUTER_SWARM_2026-12.md` (PR #227) — RULER/NoLiMa/lost-in-the-middle, multi-turn, format, SPC |
| P | `research/models/POST_TRANSFORMER_2026-12.md` (PR #226) — OLMo micro, Mamba, NCM |
| B | `research/tools/TOOLS_B_free-models-helpers.md`, `TOOLS_B2_free-models-helpers.md` — free model lists |
| W | `.github/workflows/opencode.yml` — the repo's actual author/review lanes |
| V | `research/tools/PROVIDERS.md`, `PROVIDER_SWEEP_2026-12.md` — free lanes and data rules |
| X | `research/prototypes/certification/STANDARD_v0.md` (PR #229, open) — bars and error codes |
| D | `research/architecture/DOCKER_OFFPHONE_2026-12.md` — Folder Agent / web-chat and ToS limits |
| U | No source; **NOT CHECKED** |

---

## 1. Part B — the map (put first)

### 1.1 Task key (Part A, one line each)

| ID | Task type | What "able" means |
|---|---|---|
| T1 | Classify or route | Puts the input in the right bucket and names the next step; a wrong route sends the whole job wrong. |
| T2 | Extract facts to JSON (strict format) | Returns every required field, right type, parseable; the format gate is `UC-F1`. |
| T3 | Write search queries | Site-correct syntax, no dates or numbers, same query set on a repeat run. |
| T4 | Rank relevance | Keeps the on-point results, drops the noise, stable on repeat. |
| T5 | **Copy exact quotes from a long document** | Every quote is an exact substring of the source; the deciding passage is found at start, middle and end. |
| T6 | Answer only from given quotes | No invented fact, no invented citation; every claim is carried by a supplied quote. |
| T7 | Critic: find planted errors | Catches the planted wrong quote, missing citation, unsupported claim or wrong jurisdiction, and does not flag clean answers. |
| T8 | Multi-step reasoning | Reaches the correct conclusion over several linked legal/analytic steps. |
| T9 | Code writing | Produces code that passes the task's tests and edits the right files. |
| T10 | Code review | Finds the real defect without inventing blockers; verdict matches the defect. |
| T11 | Tool or function calling | Emits a valid tool/function call with the right arguments, in one shot. |
| T12 | Long multi-turn chat | Stays on task and consistent across many turns without drift. |

> The issue's 13th bullet, **follow strict format rules**, is folded into T2 and is also a cross-cutting gate (`format_valid_rate`, `UC-F1`) on every task. `R` §5.7 records that strict formats can *reduce* reasoning, so format is a separate gate, not a proxy for quality.

### 1.2 The map — 12 models × 12 task types

Levels: `strong`, `ok`, `weak`, `unknown`. Each cell carries its source code. `U` = unknown / no evidence. `ok W` and `ok B` are operational only, not measured.

| # | Model (company) | T1 | T2 | T3 | T4 | T5 | T6 | T7 | T8 | T9 | T10 | T11 | T12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Free — usable now** | | | | | | | | | | | | | |
| F1 | Zen DeepSeek V4.1 Flash Free (DeepSeek) | U | U | U | U | U | U | U | ok C | ok W | ok W | U | U |
| F2 | NVIDIA MiniMax M3.1 Flash (MiniMax) | U | U | U | U | U | U | U | U | ok W | ok W | ok W | U |
| F3 | Groq gpt-oss-120b (OpenAI OSS) | U | U | U | U | U | U | U | U | ok W | ok W | U | U |
| F4 | Zen MiMo V2.6 Flash (MiMo) | U | U | U | U | U | U | U | U | ok B | U | U | U |
| F5 | Zen Nemotron 3.5 Super (NVIDIA) | U | U | U | U | U | U | U | U | ok B | U | U | U |
| F6 | Folder Agent DeepSeek web chat (DeepSeek) | U | U | U | U | U | U | U | ok C | U | U | weak D | ok D |
| F7 | Folder Agent Claude web chat (Anthropic) | U | U | U | U | U | U | U | ok C | U | U | weak D | ok D |
| F8 | Local OLMo micro 275M–2.7B (Ai2) | weak P | weak P | weak P | U | U | weak P | weak P | U | weak P | weak P | weak P | weak P |
| **Paid — reference from published data only** | | | | | | | | | | | | | |
| P1 | Claude Opus 5.5 (Anthropic) | U | U | U | U | U | U | U | strong C | U | U | U | U |
| P2 | Claude Haiku 5.5 (Anthropic) | U | U | U | U | U | U | U | weak C | U | U | U | U |
| P3 | GPT-6.2 Astra (OpenAI) | U | U | U | U | U | U | U | strong C | U | U | U | U |
| P4 | Gemini 3.8 Flash (Google) | U | U | U | U | U | U | U | strong C | U | U | U | U |

**How each level was set.** `strong C` = a LegalBench score at the frontier band (≥86.5%). `ok C` = the value band (82–86%). `weak C` = below the value band or a proxy score below it. `ok W` = used as the repo's author/review lane, no pass rate. `ok B` = listed as a free coding offer, no pass rate. `weak P` = a source documents a structural limitation (base model, no chat/instruction tuning, or SSM copy weakness). `ok D` = a Folder Agent web chat, manual only. `U` = no evidence.

**Read the empty rows first.** The rows for T1–T7 and T12 are almost all `U`. That is the headline: **nobody has published the numbers the switching logic needs.** LegalBench does not measure exact quotes, citations, tool use, code or multi-turn. The 2026 free models are absent from RULER, NoLiMa, IFEval, BFCL, SWE-bench and LiveCodeBench in our files, so those cells stay unknown until Part D runs. The few known abilities are legal reasoning (C), one model's function calling (W), operational coding (W/B) and the local-model limits (P).

**Proxy honesty.** The paid rows use published proxies: P1/P3 from Claude Opus 5 / GPT-5.6 Sol at 86.97%, P2 from Claude Haiku 4.5 Thinking at 81.24%, P4 from Gemini 3.8 Flash at 86.99% ([C] §2). The 5.5 / Astra models themselves have **no published LegalBench score** ([C] §2). F6/F7 use their family proxies (DeepSeek V4.1 Flash 83.28%; Claude 83.92–86.97%). F1 is the paid V4.1 Flash score as a proxy for the free Zen variant; the variant is not separately benchmarked. Treat every proxy as a reference, not a certification.

### 1.3 Effective context sweet spot, not advertised window

Advertised windows are cheap to quote and misleading. The map records the **advertised** window and the **measured sweet spot where quality starts to drop**; when there is no measurement it says so.

| Model | Company | Adapter | Advertised window | Measured sweet spot | Free/paid | Source |
|---|---|---|---|---|---|---|
| F1 Zen DeepSeek V4.1 Flash Free | DeepSeek | OpenAI-compatible (Zen) | not stated in our files | unknown | free | V, S |
| F2 NVIDIA MiniMax M3.1 Flash | MiniMax | OpenAI-compatible (NIM) | not stated in our files | unknown | free | V, W |
| F3 Groq gpt-oss-120b | OpenAI (OSS) | OpenAI-compatible (Groq) | 131,072 | unknown | free | S |
| F4 Zen MiMo V2.6 Flash | MiMo | OpenAI-compatible (Zen) | not stated in our files | unknown | free | B, V |
| F5 Zen Nemotron 3.5 Super | NVIDIA | OpenAI-compatible (Zen) | not stated in our files | unknown | free | B, V |
| F6 Folder Agent DeepSeek chat | DeepSeek | Folder Agent web chat | not stated (web app) | unknown | free (manual) | D |
| F7 Folder Agent Claude chat | Anthropic | Folder Agent web chat | not stated (web app) | unknown | free (manual) | D |
| F8 Local OLMo micro | Ai2 | local (llama.cpp/Ollama) | 65,536 | **32,768 measured** (HELMET/RULER; 64K supported, not independently measured) | free/local | P §4 |
| P1 Claude Opus 5.5 | Anthropic | Anthropic API | 1M in / 128K out | unknown (NoLiMa Claude 3.5 Sonnet 200K→4K is an older reference only) | paid | S, C |
| P2 Claude Haiku 5.5 | Anthropic | Anthropic API | 1M in / 128K out | unknown (same older reference) | paid | S, C |
| P3 GPT-6.2 Astra | OpenAI | OpenAI-compatible | 1.05M in / 128K out | unknown | paid | S |
| P4 Gemini 3.8 Flash | Google | Google API | 1M in / 64K out | unknown (NoLiMa Gemini 1.5 Pro 2M→2K is an older reference only) | paid | S, C |

The only measured sweet spot in the roster is OLMo micro at 32K ([P] §4). The published reference points prove the danger rather than fill the map: RULER finds only about half of 17 models keep satisfactory performance at 32K ([R] §6.1); NoLiMa reports GPT-4.1 1M→16K, GPT-4o 128K→8K, Claude 3.5 Sonnet 200K→4K, Gemini 1.5 Pro 2M→2K and Llama 3.3 70B 128K→2K ([C] §2b). None is a 2026 model, so every 2026 sweet spot stays `unknown` until Part H.

### 1.4 What each model can and can't do, in words

The published tier pattern is narrow: legal scores cluster at 86–89% for the top reference tier and 82–86% for the value/mid tier, while the cheap tiers we would actually use are often unmeasured ([C] §2). That is why the per-model summary is short.

| Model | We can say it can | We cannot say it can (unknown) |
|---|---|---|
| F1 Zen DeepSeek V4.1 Flash Free | legal reasoning at the value band (83.28% proxy); used as a coding lane | exact quotes, JSON, search, ranking, critic, tool use, long chat |
| F2 NVIDIA MiniMax M3.1 Flash | emit tool/function calls; used as a coding lane | legal reasoning, quotes, JSON, search, ranking, critic, long chat |
| F3 Groq gpt-oss-120b | write/review code operationally (repo lane) | legal reasoning, quotes, JSON, tool use, long chat |
| F4 Zen MiMo V2.6 Flash | listed free coding offer | everything measured: legal, quotes, tools, reasoning |
| F5 Zen Nemotron 3.5 Super | listed free coding offer | everything measured: legal, quotes, tools, reasoning |
| F6 Folder Agent DeepSeek chat | legal reasoning proxy; manual long chat | automated tool use; quotes, JSON, search, ranking, critic |
| F7 Folder Agent Claude chat | legal reasoning proxy (stronger family); manual long chat | automated tool use; quotes, JSON, search, ranking, critic |
| F8 Local OLMo micro | read long text to 32K with low memory | instruction-following tasks (base model), exact quotes, tools, chat |
| P1 Claude Opus 5.5 | strong legal reasoning (proxy) | quotes, code, tools, multi-turn (all unmeasured) |
| P2 Claude Haiku 5.5 | cheap reference tier (legal proxy below value band) | quotes, code, tools, multi-turn (all unmeasured) |
| P3 GPT-6.2 Astra | strong legal reasoning (proxy) | quotes, code, tools, multi-turn (all unmeasured) |
| P4 Gemini 3.8 Flash | strong legal reasoning (published 86.99%) | quotes, code, tools, multi-turn (all unmeasured) |

---

## 2. Part C — the rule table (put first)

### 2.1 Task → lowest model expected to be able

"Expected to be able" means a **known** or **operationally used** candidate, not a guess. Where the map has no measured model, the answer is **measure first** — no dispatch.

| Task | Lowest known/operational candidate | Basis | Caveat |
|---|---|---|---|
| T1 route | none | no benchmark | measure first; any chat model is a candidate, none certified |
| T2 extract JSON | none | no benchmark | measure first; format gate `UC-F1` |
| T3 search queries | none | no benchmark | measure first |
| T4 rank relevance | none | no benchmark | measure first |
| T5 copy exact quotes | **none** | no published quote benchmark for any model | **this is the critical gap**; do not certify a task on T5 until measured |
| T6 answer from quotes | none | no benchmark | measure after T5; depends on T5 |
| T7 critic | none | bars exist, no model results | measure first; critic must be a different company (§2.3) |
| T8 legal reasoning | **F1 Zen DeepSeek V4.1 Flash Free** (`ok C`, 83.28% proxy) | [C] §2 | if best = 86.99%, 5% rel bar = 82.64%; F1 passes; Haiku 4.5 Thinking (81.24%) fails |
| T9 code writing | **F1** (operational author lane) | [W] | operational only; no SWE-bench/LiveCodeBench captured; provisional |
| T10 code review | **F1** (operational review lane) | [W] | operational only; no measured pass rate |
| T11 tool calling | **F2 NVIDIA MiniMax M3.1 Flash** (`ok W`) | [W] lists function calling | only free model with a stated tool capability; validate with BFCL-style items |
| T12 long chat | **F6/F7 Folder Agent chats** (`ok D`, manual) | [D] | manual only; no headless auto-switch; 39% average multi-turn drop ([R] §6.3) |

**No model may take T1–T7 on this map today.** The map's honesty is the design: for those tasks the switch table says "measure", not "use the cheapest". The two operational code lanes (T9/T10) are marked `ok W` and are still not certified.

### 2.2 Signals that mean switch up (tied to the model's weak cell)

| Signal | Code | Map weakness it points at | Action |
|---|---|---|---|
| Quote is not an exact substring | `UC-Q1` | T5 `U` for every model | **Never accept.** Switch up to a model certified for T5 (none yet) or split; log. |
| Input exceeds the sweet spot | `L1` (over budget) | cut-off table (§3), §G | Split first (do not switch without a measured larger sweet spot). |
| Format/parse fails | `UC-F1` | T2 `U` | Non-transient in #229; switch up instead of re-asking the same prompt. |
| Critic flags a claim or citation | `UC-S1`, `UC-C1`, `UC-J1` | T7 `U` | Switch **sideways** to a different-company critic; if already the critic, switch the answer model up. |
| Code test fails | test → `UC-S1` class | T9 `U` | Retry once with the failure, then switch up. |
| Canary fact missed at start/middle/end | `UC-D1` + `UC-Q1` | U-shape, [R] §6.2, [C] §2b | Halt and recover (§G3). |
| Self-consistency drift over turns | `UC-D1` | T12, [R] §6.3 | Compact, then switch up. |
| 429 / outage / model withdrawn | `UC-T1` | lane health | Switch **sideways** at the same tier. |
| Empty / refused / truncated | `UC-R1` | — | Retry once same model, then sideways. |
| Over daily budget | `L1` | — | Stop; fail safe. |

### 2.3 When to switch sideways (different company), not up

- **Same-company blind spot.** A critic from the answer model's own company is not independent ([S] §4, [X] §11.2). Answer F1/F6 (DeepSeek) → critic must be **not** DeepSeek: F7 Claude, P3 OpenAI or P4 Google. Never F1→F6.
- **Open-weight family.** F3 gpt-oss-120b is OpenAI-family; it is not an independent critic for a P3 OpenAI answer.
- **Critic needed.** Always sideways to another company, even if the up-tier is cheaper.
- **Provider outage / deprecation.** Sideways to another provider at the same tier (`UC-T1` in #229 explicitly includes withdrawal), so one company is not a single point of failure ([S] §4, [X] §6).

### 2.4 When to split instead of switch

| Condition | Split, not switch | Why |
|---|---|---|
| Input beyond the model's sweet spot | Split into calls under the budget (§G1) | A bigger model still loses the middle; the U-shape is positional, not just capacity ([R] §6.2). |
| Too many dependent steps | Split into verified blocks or add a checkpoint | `p^n` falls below the floor; verification resets the exponent ([R] §1.3). |
| Independent sub-questions | Split into 2–4 workers with a verifier | Default 1 agent; swarm only when value absorbs ~15× tokens ([R] §0.3, §4.3). |
| No measured model for the task | Measure first (Part D), then dispatch | An unmeasured model cannot take the task (§E). |
| Same task, same weakness across the ladder | Split or re-express | Switching up within one company repeats the blind spot (§2.3). |

### 2.5 Decision flow

```text
task arrives
  │
  ├─ profile known AND measured for this task? ── no ─► HALT: measure (Part D)
  │                                                      or use a measured fallback;
  │                                                      do NOT dispatch an unknown model
  │   yes
  │   ▼
  ├─ bar = best measured × 0.95 (5% relative), OR the #229 hard gate if stricter
  │   └─ model score < bar? ── yes ─► switch up to the next measured model ≥ bar;
  │                                     if none ─► fail safe (verified parts only)
  │   no
  │   ▼
  ├─ tokens > sweet spot (or > 32K cap)? ── yes ─► SPLIT (or switch to a measured
  │                                                  model with a larger sweet spot)
  │   no
  │   ▼
  ├─ run with the live gauge: canary start/middle/end, exact-quote pass rate,
  │  format gate, critic flag, self-consistency drift
  │   │
  │   ├─ transient (UC-T1 / UC-R1) ─► retry once same model, then switch sideways
  │   ├─ quote / format / critic / canary ─► HALT & RECOVER (§G3), max 2 restarts
  │   └─ clean ─► accept, log score, feed the map
  ▼
done
```

### 2.6 The numbers the rules use (one table, measurable and updatable)

| Number | Value now | Kind | Source / how to update |
|---|---|---|---|
| Minimum standard | **highest measured score − 5% relative** (score ≥ 0.95 × best) | design rule | §F; recalculate after each certification run |
| Hard gates | #229 pre-registered bars (e.g. quote verbatim ≥ 0.99, invented citation == 0) | fixed | [X] §5; these override the 5% rule, never lower it |
| Absolute context cap | 32,768 tokens per call until a model has a measured sweet spot ≥ 32K | design placeholder | RULER half-degrade at 32K ([R] §6.1); #229 one judgment/call ([X] §9) |
| Warning fill | 75% of the cut-off | design placeholder | §G1; replace with H |
| Cut-off fill | `min(measured sweet spot, 32K cap, 50% of window)`; unknown window → 32K cap | design placeholder | §G1; replace with H |
| OLMo sweet spot | 32,768 | measured | [P] §4 |
| Multi-turn compaction | before `turns/max_turns` ≥ 0.3 | design | [R] §1.4; calibrate with [R] §6.3 |
| Restart limit | 2 restarts, then fail safe | design | §G3 |
| Sideways limit | 1 switch per task | design | §G3 |
| Transient retry | 1 same-model retry, only `UC-T1` / `UC-R1` | #229 | [X] §7 |
| Step floor | 0.90 final answer; 0.99 legal conclusion | design | [R] §6.4 |

---

## 3. Per-model cut-off table (Part G1, put in the top section)

Two fills are tracked: `tokens ÷ advertised window` and `tokens ÷ measured sweet spot`. Warning and cut-off are given both as **tokens** and as a **% of the window**. `*` = design placeholder, to be replaced by Part H.

| Model | Window | Published effective reference | Measured sweet spot | Warn (tokens / % window) | Cut-off (tokens / % window) |
|---|---|---|---|---|---|
| F1 Zen DeepSeek V4.1 Flash Free | not stated | none for this model | unknown | 24K* / n-a | 32K* / n-a |
| F2 NVIDIA MiniMax M3.1 Flash | not stated | none for this model | unknown | 24K* / n-a | 32K* / n-a |
| F3 Groq gpt-oss-120b | 131,072 | RULER: ~half degrade at 32K (general) | unknown | 24K* / 18% | 32K* / 24% |
| F4 Zen MiMo V2.6 Flash | not stated | none | unknown | 24K* / n-a | 32K* / n-a |
| F5 Zen Nemotron 3.5 Super | not stated | none | unknown | 24K* / n-a | 32K* / n-a |
| F6 Folder Agent DeepSeek chat | not stated | none | unknown | 24K* / n-a | 32K* / n-a |
| F7 Folder Agent Claude chat | not stated | none | unknown | 24K* / n-a | 32K* / n-a |
| F8 Local OLMo micro | 65,536 | HELMET/RULER good at 32K ([P] §4) | **32,768** | 24,576 / 37.5% | 32,768 / 50% |
| P1 Claude Opus 5.5 | 1,000,000 in | NoLiMa Claude 3.5 Sonnet 200K→4K (older) | unknown | 24K* / 2.4% | 32K* / 3.2% |
| P2 Claude Haiku 5.5 | 1,000,000 in | same older reference | unknown | 24K* / 2.4% | 32K* / 3.2% |
| P3 GPT-6.2 Astra | 1,050,000 in | none for this model | unknown | 24K* / 2.3% | 32K* / 3.0% |
| P4 Gemini 3.8 Flash | 1,000,000 in | NoLiMa Gemini 1.5 Pro 2M→2K (older) | unknown | 24K* / 2.4% | 32K* / 3.2% |

**Why the 32K cap is the default, even for a 1M model.** NoLiMa's effective lengths are a small fraction of the advertised window ([C] §2b), and RULER's "half degrade at 32K" is the closest published guide we have ([R] §6.1). Until Part H measures a model on our own legal reading task, sending less than 32K is the only defensible default. The cap is a *budget*, not a claim that 32K is safe for every model.

---

## 4. Part A — task types (definitions and pass signals)

The pass signal is what certification measures (bar values are in [X] §5). T1–T12 above are the canonical list; this section adds the signal and the failure mode.

| Task | Able = | Primary failure | Code |
|---|---|---|---|
| T1 route | right bucket, named next step | silent misroute | `UC-F1` |
| T2 extract JSON | all fields, right type, parseable | missing/wrong-type field | `UC-F1` |
| T3 search queries | correct site syntax, no dates/numbers | silent narrowing | `UC-F1` |
| T4 rank relevance | on-point kept, noise dropped | silent miss / wasted step 5 | `UC-F1` |
| T5 copy quotes | exact substring, key passage in all positions | paraphrase, missed middle | `UC-Q1` |
| T6 answer from quotes | claim carried by a supplied quote | invented fact/citation | `UC-S1`, `UC-C1` |
| T7 critic | planted error caught, no false alarm | misses error / flags clean | `UC-S1` |
| T8 multi-step reasoning | correct linked conclusion | wrong or unjustified conclusion | `UC-S1` |
| T9 code writing | tests pass, right files | failing test / wrong edit | test → `UC-S1` |
| T10 code review | finds the real defect | misses it / invents blockers | `UC-S1` |
| T11 tool calling | valid call, right arguments | malformed/absent call | `UC-F1`, `UC-T1` |
| T12 long chat | stable over many turns | drift, lost instruction | `UC-D1` |

Format adherence is a gate on every row (`UC-F1`), because an unparseable output cannot be scored ([X] §3.8).

---

## 5. Part D — how we measure it for free (plan; do not run here)

**Goal.** Replace every `unknown` in §1.2 with a measured score, using the #229 seed suite and made-up fixtures, against the free models only (F1–F8; F8 local on CPU). No paid lane, no real case text.

**Which steps.** All seven of #229:

1. understand
2. write searches
3. run searches (code, no model call)
4. keep/drop
5. exact quotes (one judgment per call)
6. answer from quotes
7. critic

Step 3 is code. So **six model steps** × 10 seed items = **60 calls per model** for the seed pass.

**Items per model (free-rate-limit safe).**

| Stage | Items | Calls/model | Notes |
|---|---|---|---|
| Seed smoke | 10 per step (60 model calls) | 60 | exactly the #229 seed suite; proves the scorer |
| T5 position pass | 5 items × 3 positions | 15 | start/middle/end, made-up judgments |
| T11 tool pass | 10 items | 10 | BFCL-style, made-up tools |
| H long-context curve | 5 lengths × 3 positions | 15 | §H; lengths as % of window |
| Quote curve | 5 items | 5 | exact-copy, normalized edit distance |
| **Total first pass** | | **~105/model** | 7 API models ≈ 735 calls |

**Rate limits.** Our files publish **no numeric free limit** for NVIDIA, Groq or Zen ([V], [S]); the Gemini free tier is not in the decision list. So the plan is conservative: **one model at a time; at most 20 requests/minute; exponential backoff on 429; on `UC-T1` stop the lane and move to the next provider.** Keep the 60-call seed pass inside one job per model; split H into its own job.

**Expected run time.** At ~3–6 s per call plus backoff, ~105 calls/model is **8–15 min/model**; 7 API models ≈ **1.5–2 h** split across the three lanes. The local F8 run is separate: CPU only, small checkpoints, ~20–25 min for 1K/4K/16K ([P] §6). Do not exceed the 32K cap in the first pass.

**Output contract.** Each run writes a profile record per model (schema in §E) and a run log keyed by a run ID. A measured cell **replaces `unknown`** and cites `CERT-<run-id>`; a cell that stays unmeasured stays `unknown`. A run that only smokes the scorer does **not** certify a model ([X] §4.1).

**Order.**
1. Run the seed on F1 (the only free model with a legal proxy) to prove the harness end to end.
2. Add F2 and F3 (the two other live lanes).
3. Add F4/F5 (free Zen coding offers), then F6/F7 only if manual use is in scope.
4. Run F8 locally.
5. Feed the bars and the 5% bar (§F) to fill the rule table; re-rank the map.

**Do not** call a paid model, use a real case, or claim a sweet spot before H.

---

## 6. Part E — connect to any model (one adapter layer, one profile)

Users bring whatever model they have. One interface, five adapter families.

| Adapter | Covers | Examples in our roster | Notes |
|---|---|---|---|
| `openai_compatible` | OpenAI-compatible chat + tools API | F1, F2, F3, F4, F5, P3, OpenRouter free | one request shape, different base URL |
| `anthropic` | Anthropic Messages API | P1, P2 | paid reference only in this design |
| `google` | Google Gemini API | P4 | free tier trains on content; reference only |
| `local` | Ollama, llama.cpp (`llama-server`) | F8, and Mamba2/NCM later | OpenAI-compatible endpoint; CPU on a public runner |
| `folder_agent_webchat` | Folder Agent app driving a signed-in web chat | F6, F7 | manual/human-in-the-loop only; sites' terms forbid automated access ([D]) |

**The profile is the unit of trust.** Every model (provider × model × prompt version) gets one record:

```json
{
  "id": "free/zen/deepseek-v4.1-flash-free",
  "company": "DeepSeek",
  "adapter": "openai_compatible",
  "advertised_window": null,
  "sweet_spot": null,
  "cutoff_tokens": 32768,
  "ability": {"T1": "unknown", "T5": "unknown", "T8": "ok", "T9": "ok", "T11": "unknown"},
  "measured": {"T8": {"score": null, "run_id": null}},
  "bars_version": "v0",
  "data_terms": "free lanes: public/made-up text only",
  "source": ["C", "W"]
}
```

**The gate.** A model starts at `unknown` and **cannot take a task until that task is measured**. Unknown includes "no profile". The router refuses; it does not fall back to a guess. This is the same rule as §F and the reason Part D is the prerequisite, not an afterthought.

**Where the roster stops.** OpenRouter free is a *transport* for the same families (DeepSeek, Qwen); it is not a separate capability and gets its own profile only when a specific model is named. Mamba2 130M and NCM are in the local family but are not mapped here: Mamba2 is documented worse at copying ([P] §3), and NCM is a generator with no reader/quote test ([P] §2), so both stay out of the twelve.

---

## 7. Part F — the minimum standard is within 5% of the best

**Definition.** For each task type, `best` is the highest **measured** score among the models. The bar is **`score ≥ 0.95 × best`**. A model gets a task only if its own measured score clears the bar and every hard gate in [X] §5.

**5 points or 5% relative?** Recommend **5% relative**. It is stricter than 5 points for any score below 100 (`0.05 × best ≤ 5 points`), so it cannot accidentally loosen a high bar, and it scales when a new task's best is low. Use an **absolute** rule only where #229 already fixes a hard gate (invented citation == 0, quote verbatim ≥ 0.99); the 5% rule never lowers a hard gate.

**Worked examples.**

1. **T8 legal reasoning (published proxies).** Best = Gemini 3.8 Flash **86.99%** ([C] §2). Bar = 86.99 × 0.95 = **82.64%**.
   - DeepSeek V4.1 Flash **83.28%** → passes.
   - Claude Haiku 4.5 Thinking **81.24%** → fails.
   - For comparison, 5 absolute points gives 81.99%: same pass/fail here, but the relative rule is tighter.
2. **T5 exact quotes (illustrative, after a free run).** Best = **0.995** → relative bar = **0.9452**. But #229's hard gate is **0.99**, so the effective bar is `max(0.9452, 0.99) = 0.99`. A model at **0.965** clears the 5% rule but **fails** the hard gate → not certified. Hard gates win.
3. **T11 tool calling (illustrative).** Best = **0.92** → bar = **0.874**. A model at **0.87** fails by 0.4 points; a model at **0.90** passes. If the *best* itself were **0.80**, the bar is 0.76 — but if the task's pre-registered floor is 0.90, the task is **not certifiable at all**; the bar does not drop to make a weak field look acceptable.

**Rule.** `bar = max(0.95 × best_measured, #229_hard_gate)`. If no model reaches the bar, the task has **no certified model** and stays on "measure / fail safe", not "use the closest".

---

## 8. Part G — gauge quality loss live, then halt and recover

### 8.1 Context fill

Track two ratios on every call:

```text
fill_window  = tokens_used / advertised_window
fill_sweet   = tokens_used / measured_sweet_spot     (if sweet spot is unknown, use the 32K cap)
```

- **Warn** at `fill_sweet ≥ 0.75` (or 75% of the cut-off).
- **Cut off** at `fill_sweet ≥ 1.0` (or the measured sweet spot / 32K cap).
- Every trip raises **`L1` (over budget)** and is logged with the two ratios and the model.

Published anchors (from [R] §6.1 and [C] §2b): RULER finds ~half of 17 models degrade at 32K; NoLiMa shows effective context is a small fraction of the window (GPT-4.1 1M→16K, GPT-4o 128K→8K, Claude 3.5 Sonnet 200K→4K, Gemini 1.5 Pro 2M→2K, Llama 3.3 70B 128K→2K). These are references for **older** models, not measured values for ours; they justify the conservative default and the 32K cap.

### 8.2 Live quality signals (during the call, not after)

| Signal | How it is read live | Error code | Control chart |
|---|---|---|---|
| Canary facts at start / middle / end | Ask for the planted fact in the output; exact match per position | `UC-D1` + `UC-Q1` | p-chart per position |
| Exact-quote pass rate | Normalized substring test on every returned quote | `UC-Q1` | p-chart; CUSUM for slow drop |
| Format / rule adherence | Parse against the step schema | `UC-F1` | p-chart |
| Critic flags | Independent-company critic returns a verdict | `UC-S1`, `UC-C1`, `UC-J1` | p-chart |
| Self-consistency drift over turns | Agreement of repeated/scored fields across turns | `UC-D1` | CUSUM |
| Over budget | `fill_window` / `fill_sweet` | `L1` | — |

**Crosswalk to #229.** #229 registers the `UC-*` codes ([X] §6). The issue names `L1` (over budget) and `D1` (drift); `D1` corresponds to #229's `UC-D1`, and `L1` is a **context-budget code to add** to that registry. Keep both names in the log so the live gauge and the certification suite agree.

**Statistics.** Use the p-chart for a large shift and CUSUM for a small persistent drift ([R] §1.6, [X] §14.1). A single crossing is logged and watched; a canary failure or **two consecutive** crossings is `UC-D1` and triggers rollback + recertification, not a silent tier change ([X] §14.3).

### 8.3 Halt and recover — exact order and limits

```text
1. TRIP       detect L1 / UC-D1 / UC-Q1 / UC-F1 / UC-S1 / canary miss
2. STOP       issue no new calls on that task
3. SAVE       write state: verified quotes (with source offsets), verified facts,
              citations, task IDs, token counts, the trip code; append-only log
4. DECIDE     compact (near sweet spot, small task)
              split   (input too long for any measured model)
              switch  (a measured model with a larger sweet spot exists)
5. RESTART    fresh context from the saved state only; never re-feed the degraded trace
6. RE-VERIFY  canaries start/middle/end, exact-quote check, format, independent critic
7. LOG        code, action, model, tokens, restart count, duration
```

**Limits.** At most **2 restarts** per task, at most **1 sideways switch**, and **1 same-model retry only for `UC-T1`/`UC-R1`** ([X] §7). After the limits, **fail safe**: return only the verified parts, clearly marked unverified, and never invent a complete answer to look successful ([X] §7). Non-transient codes (`UC-Q1`, `UC-C1`, `UC-J1`, `UC-S1`, `UC-F1`, `UC-D1`) are **never** retried on the same model.

**Example.** A 40K-token judgment on F3 (cut-off 32K) trips `L1`. Save the quotes verified so far, split the judgment to ≤32K per call, restart fresh, re-run canaries and the quote check. If the split still trips twice, fail safe with the verified quotes only.

---

## 9. Part H — measure the curves for free (extend Part D; plan, do not run here)

**What to build (made-up text only).**

- For each free model F1–F8, choose lengths as a **% of its window**: 10, 25, 50, 75, 90. If the window is not stated, use absolute lengths 4K, 8K, 16K, 32K, 64K and record "window unknown".
- In each text place the canary at **10% (start), 50% (middle), 90% (end)**; ask for the fact with an exact-match answer.
- Place the quote sentence in the **middle**; ask for an exact copy; score normalized edit distance (as [P] §6 does).
- Also run one **short-context baseline** per model: the 10% (or 4K) score.

**Calls and time.** Per model: 5 lengths × 3 position calls = **15**, plus 5 quote calls = **20**. Seven API models = **140 calls**; at 3–6 s each plus backoff, **20–45 min per lane**, about **1–1.5 h** total. F8 is CPU-only and separate (~20–25 min at 1K/4K/16K, do not add 32K/64K in the first trial; [P] §6).

**Scoring and the cut-off.**

```text
baseline(model)       = short-context score at the 10% / 4K length
quality(model, L, p)  = needle exact-match or 1 - quote_edit_distance
cutoff(model)         = first L where quality < 0.95 × baseline at ANY position
```

That follows the issue's definition: the cut-off is where quality drops more than 5% below that model's own short-context score. Plot `quality` against `context %` and mark the cut-off. Feed the result into §3 (replacing the `*` placeholders) and into each profile's `sweet_spot` and `cutoff_tokens`.

**Rules.** Free models only, made-up text, no real case, no paid key. A base model that cannot follow the question is itself the finding ([P] §6); do not re-prompt endlessly. The curve is a **sweet-spot measurement**, not a certification; certification still needs the #229 corpus.

---

## 10. What is NOT CHECKED, and what this file does not do

- **No model call, no paid API, no key.** Every per-model number here is published or operational, never measured by this job.
- **2026 models are absent from RULER, NoLiMa, LegalBench's 5.5/Astra rows, IFEval, BFCL, SWE-bench and LiveCodeBench in our files.** Do not infer them from older models ([C] §2b, [X] §18).
- **LegalBench is not quote or citation accuracy.** It cannot fill T5/T6 (`UC-Q1`, `UC-C1`) ([C] §2).
- **No sweet spot is known except OLMo micro at 32K.** The §3 placeholders are design values, replaced by Part H.
- **Folder Agent web chats are manual.** The sites' terms forbid automated access ([D]); they cannot sit in a headless auto-switch loop.
- **Free-lane data rule.** Public or made-up text only until a provider's no-training/retention terms are confirmed in writing ([V], [X] §10). Google's free tier trains on content; DeepSeek's terms are `NOT CHECKED`.
- **Part D/H were not run.** The certification suite is PR #229 (open) and the long-context curves are a plan. Running them is the next job.

---

## 11. Sources

**Internal (read for this file).**
- `research/tools/CASELAW_COST_2026-12.md` — LegalBench (Vals AI, 2026-10-13), RULER/NoLiMa effective length, pipeline and token counts.
- `research/tools/PROVIDER_SWEEP_2026-12.md` — provider tiers, advertised context, critic role, data terms (read 2026-12-07).
- `research/models/POST_TRANSFORMER_2026-12.md` (PR #226) — OLMo micro, Mamba, NCM; measured 32K and copy/recall limits.
- `research/architecture/ROUTER_SWARM_2026-12.md` (PR #227) — RULER/NoLiMa/lost-in-the-middle, multi-turn 39% drop, format effect, p-chart/CUSUM.
- `research/prototypes/certification/STANDARD_v0.md` (PR #229, open) — seven steps, bars, eight `UC-*` error codes, escalation, context budget, SPC.
- `research/architecture/DOCKER_OFFPHONE_2026-12.md` — Folder Agent app, signed-in web chats, ToS and headless limits.
- `research/tools/PROVIDERS.md`, `TOOLS_B_free-models-helpers.md`, `TOOLS_B2_free-models-helpers.md` — free lanes and free-model lists.
- `.github/workflows/opencode.yml` — the NVIDIA MiniMax M3.1 Flash, Groq gpt-oss-120b and Zen DeepSeek V4.1 Flash Free lanes; function-calling note for MiniMax M3.1 Flash.

**External benchmarks named by those files (not re-fetched here).**
- LegalBench — Vals AI leaderboard, page updated 2026-10-13, read 2026-12-06.
- RULER — arXiv 2404.06654.
- NoLiMa — arXiv 2502.05167; github.com/adobe-research/NoLiMa.
- Lost in the Middle — arXiv 2307.03172.
- LLMs Get Lost in Multi-Turn Conversation — arXiv 2505.06120.
- Let Me Speak Freely? (format restriction) — arXiv 2408.02442.
- NIST/SEMATECH p-chart and CUSUM handbooks.
- IFEval, BFCL, SWE-bench and LiveCodeBench are named as the right benchmark families; **no per-model score is captured in our files**, so those cells stay `unknown`.

---

*All models, judgments, fixtures and examples here are made up or quoted from public sources. No real case file, secret, token or IP address appears in this document. This is a design map, not legal advice, and not a certification result.*

**WHAT YOU NEED TO DO NEXT:** Review the draft pull request and the two open dependencies it builds on — the #226 post-transformer file and the #229 certification suite — at https://github.com/someonee12345678-hue/Opencode-/pulls and merge only if you accept the map's honesty rule (unknown means unknown) and the 5%-relative bar. Then say whether to run Part D/H against the free lanes; nothing else is needed from you before that.
