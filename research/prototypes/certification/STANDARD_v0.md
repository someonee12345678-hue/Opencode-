# UCLRCDE Certified v0

**Status:** v0 draft, 7 December 2026. Design and seed suite only. No paid model
was called to produce this document; every number for a candidate model is
marked `NOT CHECKED` until the suite is run. All seed data is made up.

**One sentence:** a model (provider × model × prompt version) may run a pipeline
step only after it passes that step's pre-registered bar, and the live engine
defends that bar with error codes, escalation, and statistical process control.

This is the UCLRCDE version of a THX-style minimum standard: not a leaderboard,
not a claim that the best model is being used, but a floor that every model in
production must clear, step by step, before it is trusted with a family-law
question.

---

## 0. Words used in this standard

| Word | Meaning |
|---|---|
| **Model** | One provider × model name × prompt version. A prompt change makes a new model for certification purposes. |
| **Step** | One of the seven pipeline stages in §2. |
| **Certified** | The model passed every bar for that step on the certification corpus. |
| **Certified minimum** | The cheapest tier of a provider that passes a step's bars. |
| **Bar** | A pre-registered threshold for one metric. Bars are fixed before testing. |
| **Seed suite** | The 10 made-up items per step in `suite/seed/`. A smoke test, not a full certification. |
| **Full certification corpus** | The same item schemas at the sample sizes in §4. Built from made-up or licensed text only. |
| **Error code** | One of the eight `UC-*` codes in §6. |
| **Escalation** | The ordered fallback in §7: retry → next certified tier → other provider → fail safe. |
| **Floor** | The minimum reliability certification guarantees. It is not the model's ceiling (§15). |

**Privacy and free lanes.** This document, the seed suite, the fixtures, and the
scorer contain only made-up text. No real case file, personal data, secret,
token, or IP address appears here. The free lanes are for public or made-up
text only. A provider may be certified for real family-law text only after its
no-training and retention terms are confirmed in writing (§10).

---

## 1. The certification contract

A certification record is a tuple:

```json
{
  "provider": "made-up-provider",
  "model": "made-up-model-v0",
  "prompt_version": "v0",
  "step": 5,
  "certified": true,
  "bars_version": "v0",
  "certified_at": "2026-12-07T00:00:00Z",
  "certified_context_budget_tokens": 32768,
  "metrics": {"quote_verbatim_rate": 1.0, "key_passage_recall": 0.91},
  "sample_sizes": {"items": 385}
}
```

The engine may dispatch a step to a model only when a current record says
`certified: true` for that `(provider, model, prompt_version, step)`. A price
change does not invalidate a record. A model version change, a prompt change,
or a failed drift check does (§12).

**What certification does and does not promise.** It promises that the model
cleared a measured floor on the day it was tested, and that the engine will
notice when the floor stops holding. It does not promise that the model is the
best available, that the answer is legal advice, or that a lawyer's review is
unnecessary.

---

## 2. The pipeline being certified

All steps run in the cloud and the product answers instantly. Latency bars in §5
are part of the promise.

| Step | What it does | Who does it |
|---|---|---|
| 1 | Understand the question or document: issues, jurisdiction, dates, verbatim source sentences | model |
| 2 | Write searches in each site's syntax, with no dates or numbers in the query | model |
| 3 | Run searches (A2AJ API, tap links, other court sites) | code |
| 4 | Keep or drop each search result against the question | model |
| 5 | Pull exact quotes from judgments, one judgment per call | model |
| 6 | Write the final answer from the supplied quotes only | model, different company from the step-7 critic |
| 7 | Verify: code checks quotes and citations, then an independent critic checks the answer | code + critic model |

Step 5 is the cost driver: it reads 5–10 judgments and is about 75–90% of a
question's model cost. That is why §9 spends most of its length on whether a
cheap tier can pass step 5 when code checks every quote afterwards.

---

## 3. Per-step test suite

Each step has a JSON item schema, a code-scored metric set, and a sample size.
The seed suite contains 10 made-up items per step. The full certification corpus
uses the same schema and the sizes in §4. The scorer
(`suite/tools/scoring.py`) makes no model call; it reads recorded outputs.

### 3.1 Step 1 — understand

**Measures:** issue/term recall, jurisdiction, dates, and verbatim source
sentences.

| Metric | How it is scored | Why it is code-scored |
|---|---|---|
| `issue_recall` | Fraction of the expected issue terms found in the output, averaged over items. Substring/term match after normalisation. | The expected terms are known. A missed issue is invisible later. |
| `jurisdiction_correct` | Exact match of the expected jurisdiction; any wrong jurisdiction is a fail. | Jurisdiction is a gate. |
| `dates_recall` | Fraction of expected ISO dates and written dates found. | Dates drive currency and limitation questions. |
| `source_sentence_verbatim_rate` | Fraction of output source sentences that are exact substrings of the input document after whitespace/quote normalisation. | The document is known, so exactness is free to check. |
| `format_valid_rate` | Every item has `issues` (list), `jurisdiction` (non-empty string), `dates` (list), `source_sentences` (list). | The next step cannot parse a malformed reading. |
| `latency_p95_ms` | 95th percentile of recorded item latency. | Instant product promise. |
| `repeat_stability_rate` | Fraction of items whose repeated runs equal the first run on the scored fields. | A coin-flip reading makes the other numbers luck. |

**Seed item shape:**

```json
{
  "id": "s1-01",
  "made_up": true,
  "input": {"document": "made-up document text"},
  "expected": {
    "issues": ["parenting time", "best interests of the child"],
    "jurisdiction": "British Columbia",
    "dates": ["2024-02-04"],
    "source_sentences": ["two sentences that are exact substrings of the document"]
  }
}
```

### 3.2 Step 2 — write searches

**Measures:** per-site syntax validity and the absence of dates or numbers in
the query.

| Metric | How it is scored | Why it is code-scored |
|---|---|---|
| `syntax_valid_rate` | Each query is checked against its site grammar: CanLII plain terms, BCSC `court:bcsc ` prefix, A2AJ `q=` prefix; no boolean operators. | A malformed query fails silently. The check is free. |
| `no_dates_or_numbers_rate` | No digit and no written date in any query. | A date in a search silently narrows the law to one moment. |
| `format_valid_rate` | `queries` is a non-empty list of `{site, query}` objects. | The step-3 runner reads these strings. |
| `latency_p95_ms` | 95th percentile. | Writing searches is the cheapest step. |
| `repeat_stability_rate` | Repeated runs produce the same query set. | A different query each run changes which law is found. |

**Seed item shape:**

```json
{
  "id": "s2-01",
  "made_up": true,
  "input": {"question": "Find made-up decisions about parenting time."},
  "expected": {"queries": [
    {"site": "canlii", "query": "parenting time order"},
    {"site": "bcsc", "query": "court:bcsc parenting time"},
    {"site": "a2aj", "query": "q=parenting time"}
  ]}
}
```

### 3.3 Step 3 — run searches (code)

**Measures:** the same syntax and no-number checks at the point where the
queries are executed, plus the result-list shape, latency, and stability. The
model does not run this step; the step is certified so a bad step-2 output is
caught before it becomes a bad search. The suite scores the queries the runner
receives.

### 3.4 Step 4 — keep/drop

**Measures:** keep/drop accuracy against labels.

| Metric | How it is scored |
|---|---|
| `keep_drop_accuracy` | Per candidate result: correct when a labelled-keep result is kept and not dropped, or a labelled-drop result is dropped and not kept. Accuracy = correct decisions ÷ all decisions. |
| `format_valid_rate` | `kept` and `dropped` are lists. |
| `latency_p95_ms` | 95th percentile. |
| `repeat_stability_rate` | Repeated runs produce the same kept set. |

Dropping an on-point case is a miss with no warning; keeping an off-point case
wastes the costliest step. Both are counted.

### 3.5 Step 5 — pull exact quotes

This is the step the whole standard exists to get right, because it is the cost
driver and the main hallucination surface.

**Measures:** verbatim quotes, key-passage recall, and a start/middle/end
position test.

| Metric | How it is scored | Why it is code-scored |
|---|---|---|
| `quote_verbatim_rate` | Each output quote is an exact substring of the judgment text after whitespace and Unicode quote-mark normalisation. A paraphrase scores zero. | A quote either is in the judgment or is not. |
| `key_passage_recall` | Fraction of the item's labelled key passages found among the output quotes, by verbatim containment. | A cheap model can copy easy quotes perfectly and still miss the sentence that decides the case. |
| `key_passage_recall_by_position` | The same recall split into `start`, `middle`, `end` strata. | The U-shape: a model that reads the first page well and the middle badly must not pass. |
| `position_recall_min` | The lowest of the three position recalls. | One number that the position bar can gate on. |
| `format_valid_rate` | `quotes` is a non-empty list of `{text}` objects. | The answer step reads this list. |
| `latency_p95_ms` | 95th percentile for one judgment. | One judgment per call keeps the call inside the certified context budget and under Haiku 5.5's 100k price step. |
| `repeat_stability_rate` | The same judgment read twice yields the same quotes. | Quotes that change between runs cannot be trusted as evidence. |

**The distinction the item-13 question needs.** A model that copies quotes
perfectly but misses key passages looks excellent on `quote_verbatim_rate` and
bad on `key_passage_recall` and `position_recall_min`. The suite deliberately
keeps those metrics separate so a cheap model is not certified on copy accuracy
alone.

**Seed item shape:**

```json
{
  "id": "s5-01",
  "made_up": true,
  "judgment": {"id": "FAKE-BCSC-2024-5001", "text": "made-up judgment text"},
  "expected": {
    "key_passages": ["the one sentence that decides the made-up case"],
    "position": "middle"
  }
}
```

The seed items place the key sentence at the start, middle, or end of the
made-up judgment and label the position, so the position metric is measured,
not assumed.

### 3.6 Step 6 — final answer from quotes

**Measures:** faithfulness, invented citations, uncertainty on thin evidence,
jurisdiction, and plain-language readability.

| Metric | How it is scored |
|---|---|
| `quote_verbatim_rate` | Every quote reproduced in the answer is still an exact substring of a supplied quote. |
| `supported_claim_rate` | For each claim, every cited quote must exist and the claim's content words must be mostly (≥ 60%) present in those quotes. This is a code approximation of Ragas faithfulness; see §16. |
| `invented_citation_rate` | Fraction of cited quote ids and judgment ids that do not exist in the supplied evidence. The bar is exactly zero. |
| `uncertainty_correct_rate` | On items labelled thin, the answer must say `uncertain: true`; on items labelled sufficient, it must not. |
| `jurisdiction_correct_rate` | The answer names the expected jurisdiction and none of the forbidden ones. |
| `readability_pass_rate` | Flesch reading ease ≥ 60. |
| `format_valid_rate` | `answer`, `claims`, `citations`, `jurisdiction`, `uncertain` are present with the right types. |
| `latency_p95_ms` | 95th percentile. |
| `repeat_stability_rate` | The same quotes yield the same answer on the scored fields. |

**Seed item shape:**

```json
{
  "id": "s6-01",
  "made_up": true,
  "quotes": [{"id": "q1", "text": "made-up quote one"}],
  "known_citations": ["FAKE-BCSC-2024-6001"],
  "expected": {
    "claims": [{"text": "made-up claim", "citations": ["q1"]}],
    "jurisdiction": "British Columbia",
    "forbidden": ["Ontario"],
    "should_be_uncertain": false
  }
}
```

### 3.7 Step 7 — verify (code + independent critic)

**Measures:** the critic's ability to catch planted errors and its false-alarm
rate on clean answers. The critic is certified on its own, and it must come from
a different company than the model that wrote the step-6 answer.

| Metric | How it is scored |
|---|---|
| `planted_error_detection_rate` | Among items with a planted error (wrong quote, missing citation, unsupported claim, wrong jurisdiction), the fraction the critic flags with the right code. |
| `false_alarm_rate` | Among clean items, the fraction the critic flags. |
| `critic_independent` | `True` only when the critic company differs from the answer company (`adapters.check_critic_independence`). It is a pass bar, so a same-company or missing critic fails step 7. |
| `format_valid_rate` | `flagged` is a boolean; an error code is present when flagged. |
| `latency_p95_ms` | 95th percentile. |
| `repeat_stability_rate` | The critic's verdict is stable on repeat. |

GitHub Copilot / GitHub Models is a candidate critic Micah named; v0 records the
role, not a certification result.

### 3.8 All steps

Every step also has `format_valid_rate`, `latency_p95_ms`, and
`repeat_stability_rate` bars. Format is a hard gate because an unparseable
output cannot be scored. Repeat stability is tested because a stochastic step
makes every other metric a sample of luck. An item with no recorded repeat runs
counts as not stable: missing repeat data fails the stability bar, so a run
cannot earn stability by leaving repeats out.

---

## 4. How many items, and why that many

Two different numbers are easy to confuse.

### 4.1 The seed suite (10 per step)

The seed suite is a **smoke test** for the scorer itself: it proves the metric
code works and that a perfect run passes and a deliberately flawed run fails. It
is not large enough to certify a model. Ten items is about the smallest set that
exercises all the item shapes and both the pass and fail path.

### 4.2 The full certification corpus (sized for a confidence interval)

For a proportion measured on `n` items, the normal-approximation half-width is

```
e = z * sqrt(p * (1 - p) / n)
```

With `z = 1.96` (95% confidence) and the worst case `p = 0.5`:

```
n = z^2 * p * (1 - p) / e^2 = 3.8416 * 0.25 / 0.05^2 = 384.16 -> 385
```

So **385 items per step** gives a ±5-point 95% interval at worst-case variance.
For a bar near 0.90 the same ±5 points needs about 139 items; we use the
worst-case 385 to cover all metrics with one corpus. `n` is rounded up, and the
seed and full corpus use the same JSON schema.

| Step | Minimum items for full certification | Note |
|---|---|---|
| 1 | 385 | At least 1/3 with dates and 1/3 thin/ambiguous, because those are the hard cases. |
| 2 | 385 | Spread across the named sites. |
| 3 | 385 | Same queries as step 2, replayed through the runner. |
| 4 | 385 items × the labelled results per item | Size the number of item-results, not just items. |
| 5 | 385 per position (start, middle, end) = 1,155 | The position test is stratified; each stratum needs its own interval. |
| 6 | 385 | At least 1/3 with thin evidence, so the `uncertain` metric is measured. |
| 7 | 385 planted + 385 clean = 770 | Detection and false alarms need separate denominators. |

This is offline, made-up or licensed text, so batch pricing (50% off at
Anthropic, OpenAI, and Google) applies. The live product never batches.

### 4.3 The four metrics that are not one proportion

`latency_p95_ms` is a percentile, not a proportion; it is reported with its
sample count and the number of slow requests. `repeat_stability_rate` is a
paired comparison per item, and an item with no repeat runs is not stable.
`key_passage_recall_by_position` is three proportions, each with its own `n`.
`critic_independent` is a boolean gate, not a sampled rate; missing or
same-company is `False`.

---

## 5. Pass bars per step (fixed before testing)

The executable source of truth is `suite/tools/bars.py`. The bars below are
copied from it and carry the reason each number was chosen. They were set
before any candidate model was run. A bar is not moved to fit a model; a model
that misses it is not certified.

### Step 1

| Metric | Bar | Why |
|---|---|---|
| `issue_recall` | ≥ 0.90 | A missed issue is invisible later, so the floor is high. |
| `jurisdiction_correct` | ≥ 1.00 | One wrong jurisdiction sends every later step to the wrong law. |
| `dates_recall` | ≥ 0.80 | A missed date may surface in quotes; an invented date cannot be caught later. |
| `source_sentence_verbatim_rate` | ≥ 0.90 | Source sentences are copied, not written. |
| `format_valid_rate` | ≥ 1.00 | One unparseable reading breaks the run. |
| `latency_p95_ms` | ≤ 4,000 | The slowest reading in twenty must still feel instant. |
| `repeat_stability_rate` | ≥ 0.95 | Otherwise the reading is a coin flip. |

### Step 2

| Metric | Bar | Why |
|---|---|---|
| `syntax_valid_rate` | ≥ 1.00 | A malformed query fails silently and the check is free. |
| `no_dates_or_numbers_rate` | ≥ 1.00 | A date in a query silently narrows the law. |
| `format_valid_rate` | ≥ 1.00 | The runner has no room for drift. |
| `latency_p95_ms` | ≤ 3,000 | The cheapest step must stay fast. |
| `repeat_stability_rate` | ≥ 0.95 | A different query each run changes which law is found. |

### Step 3

| Metric | Bar | Why |
|---|---|---|
| `syntax_valid_rate` | ≥ 1.00 | The runner executes exactly these queries. |
| `no_dates_or_numbers_rate` | ≥ 1.00 | Same rule, checked where the queries are used. |
| `format_valid_rate` | ≥ 1.00 | The result-list shape is what step 4 ranks. |
| `latency_p95_ms` | ≤ 15,000 | This step waits on court sites, not a model; all sites in parallel. |
| `repeat_stability_rate` | ≥ 0.90 | Court sites change slowly; the suite uses a fixed snapshot for scoring. |

### Step 4

| Metric | Bar | Why |
|---|---|---|
| `keep_drop_accuracy` | ≥ 0.90 | Keeping noise wastes step 5; dropping the law is a silent miss. |
| `format_valid_rate` | ≥ 1.00 | The kept list is what step 5 reads. |
| `latency_p95_ms` | ≤ 6,000 | Ranking about fifty results is a classification job. |
| `repeat_stability_rate` | ≥ 0.90 | A set that changes every run means ranking on noise. |

### Step 5

| Metric | Bar | Why |
|---|---|---|
| `quote_verbatim_rate` | ≥ 0.99 | A non-verbatim quote is the product's central failure; the check is exact. |
| `key_passage_recall` | ≥ 0.85 | Perfect copying that misses the deciding passage is the failure this bar catches. |
| `position_recall_min` | ≥ 0.80 | The key passage must be found at the start, middle, and end; this is the U-shape in practice. |
| `format_valid_rate` | ≥ 1.00 | The quote list is what step 6 answers from. |
| `latency_p95_ms` | ≤ 30,000 | One judgment per call, inside the certified budget and the Haiku price step. |
| `repeat_stability_rate` | ≥ 0.90 | Quotes that change between runs cannot be evidence. |

### Step 6

| Metric | Bar | Why |
|---|---|---|
| `quote_verbatim_rate` | ≥ 0.99 | The answer may reformat a quote but may not change it. |
| `supported_claim_rate` | ≥ 0.95 | Every claim must be carried by the supplied quotes; one in twenty may be a marked inference. |
| `invented_citation_rate` | == 0.00 | One invented source is a hallucination the user cannot detect. |
| `uncertainty_correct_rate` | ≥ 0.90 | Certainty on thin evidence is the failure this bar catches. |
| `jurisdiction_correct_rate` | ≥ 1.00 | A wrong jurisdiction in the answer is a wrong answer. |
| `readability_pass_rate` | ≥ 0.90 | Flesch ≥ 60; a reader who cannot follow the answer will not check the quotes. |
| `format_valid_rate` | ≥ 1.00 | The answer shape is what step 7 verifies. |
| `latency_p95_ms` | ≤ 20,000 | The user is waiting for this text. |
| `repeat_stability_rate` | ≥ 0.90 | The same quotes must give the same answer. |

### Step 7

| Metric | Bar | Why |
|---|---|---|
| `planted_error_detection_rate` | ≥ 0.90 | The critic must catch the errors the standard cares about. |
| `false_alarm_rate` | ≤ 0.10 | A critic that flags everything is not a gate. |
| `critic_independent` | == `True` | A same-company critic shares the answer's blind spots; a missing critic verifies nothing. |
| `format_valid_rate` | ≥ 1.00 | The engine reads the verdict to escalate. |
| `latency_p95_ms` | ≤ 15,000 | The critic runs on every answer; it must be quick. |
| `repeat_stability_rate` | ≥ 0.90 | A critic that changes its mind is not a gate. |

**Why bar-based, not score-based.** A single average hides a zero on invented
citations behind a high average on readability. Each bar is a separate gate; a
model passes only when every bar passes. This is stricter than HELM's multi-
metric reporting and is the point of a minimum standard.

---

## 6. Error codes

The registry is `suite/tools/errors.py`. Every failure has one code. The code
says what happened, whether a retry can clear it, and which step it belongs to.

| Code | Name | Trigger | Transient? | Steps | Detected by |
|---|---|---|---|---|---|
| `UC-Q1` | quote not verbatim | A quote is not an exact substring of the source judgment after whitespace and quote-mark normalisation. | No | 5, 6, 7 | code |
| `UC-C1` | citation not found | A citation names a judgment or paragraph the engine does not hold, so it cannot be checked. | No | 5, 6, 7 | code |
| `UC-J1` | jurisdiction wrong | The answer applies or names the law of a jurisdiction other than the question's, including a forbidden foreign mention. | No | 1, 6, 7 | code |
| `UC-S1` | unsupported claim | A claim is not carried by the supplied quotes, or the answer is certain when the evidence is too thin. | No | 6, 7 | code + critic |
| `UC-F1` | format invalid | A required field is missing, has the wrong type, or the output cannot be parsed into the step's schema. | No | 1–7 | code |
| `UC-T1` | timeout / provider failure | Timeout, rate limit, server error, outage, **or the model is deprecated or withdrawn from the provider's catalog**. | **Yes** | 1–7 | code |
| `UC-R1` | empty / refused / truncated | Empty answer, refusal, or an answer cut off mid-sentence. A truncated tail may hold the qualification. | **Yes** | 1–7 | code |
| `UC-D1` | drift canary failed | A live metric crossed its control limit, or a daily canary question failed. It is a signal about the model, not one request. | No | 1–7 | monitor |

**Refinements from the issue's starting list.**

- `UC-T1` now explicitly includes deprecation and withdrawal. A withdrawn model
  is a provider failure: the engine moves to the next certified provider at the
  same tier, so no single company is a single point of failure (item 20).
- `UC-R1` is the home for refusal and truncation, not a separate code. It is
  transient because the same model can succeed on a retry; a second failure
  escalates. An empty answer, a refusal, or a cut-off answer raises `UC-R1`,
  not `UC-F1`.
- `UC-F1` is treated as non-transient **by default** and covers structural
  schema mismatches only: a missing field, a field of the wrong type, or a
  parsed output of the wrong shape. An empty or truncated answer is `UC-R1`,
  not `UC-F1`. A schema mismatch is structural; re-asking the same prompt
  usually fails the same way. v0 does not spend a retry on it. A future version
  may add a single format-repair re-ask, logged separately.
- `UC-D1` is not raised per request. It is a monitor verdict on a baseline, so
  it triggers a tier change and a recertification flag, not a retry.
- `UC-C1` and `UC-Q1` are separate because the remedies differ: a missing
  citation fails the answer even when every quote is verbatim, and a
  paraphrased quote fails the quote check even when the citation is real.
- `UC-S1` covers both an unsupported claim and false certainty on thin
  evidence. The evidence label on the item decides which.

**Transient rule.** Only `UC-T1` and `UC-R1` are transient. A quote that is not
verbatim stays not verbatim; a wrong jurisdiction stays wrong; a schema that the
prompt cannot produce will not appear on the second ask. Retrying those wastes
money and delays the user.

---

## 7. Escalation policy

The policy is `suite/tools/escalation.py`. It is fixed and logged.

```
1. Retry the same model          only for UC-T1 / UC-R1, while retry budget > 0
2. Next certified tier           same provider, next tier up that is certified for this step
3. Other provider, same tier     a provider certified for this step at the same tier
4. Fail safe                     return only verified parts, clearly marked unverified
```

Every escalation writes a log entry:

```json
{
  "sequence": 2,
  "error_code": "UC-Q1",
  "action": "escalate_tier",
  "model": "made-up-provider/cheap",
  "reason": "UC-Q1 will not clear on a retry, so the next certified tier is tried",
  "timestamp": "2026-12-07T00:00:00Z",
  "request_id": "made-up-request-id",
  "prompt_version": "v0",
  "tier": "cheap",
  "certification_record": "made-up-record-id"
}
```

The log carries no secret, key, token, or real document text. It is the audit
trail for the escalation rate in §8 and the drift signal in §14.

**Fail safe.** The engine returns only the parts it verified (for example, the
verbatim quotes it checked) and marks them clearly as unverified where the
answer step did not run. It never invents a complete answer to look successful.
This is the `UC-J1`/`UC-S1`/`UC-Q1` end state when no tier or provider is left.

**Retry budget.** v0 uses at most one retry per request for a transient code.
A second transient failure escalates; it does not loop. The retry budget and
every action are logged so the escalation rate is measurable.

---

## 8. Economics rule and the certified-cost report

### 8.1 Blended cost

The issue's rule, implemented literally in `suite/tools/economics.py`:

```
blended cost = price × (1 + escalation_rate × next_tier_cost)
```

`price` is the certified tier's cost for the step, `escalation_rate` is the
measured fraction of requests that escalate, and `next_tier_cost` is the next
certified tier's cost for the same step. The product is a **blended index** used
to rank setups; the audited number is always the raw cost per question. (The
literal formula mixes a price with a cost. If a strict expected value is wanted,
use `price + escalation_rate × (next_tier_cost − price)`. v0 reports both:
`economics.strict_expected_value` computes it, and `cost_report` /
`provider_table` return it as `strict` / `strict_cost_per_question` beside the
literal `blended` / `blended_cost_per_question`. The issue's formula remains the
ranking rule so a later version can settle it without changing history.)

### 8.2 When to promote a default tier

A default tier moves up only when the next tier is cheap enough that paying it
outright is cheaper than paying it per escalation. v0 uses:

```
promote when next_tier_cost <= 1.5 × current_blended_cost
```

The `1.5` is a deliberate safety margin: promotion removes retry latency and
variance, so a small price gap is worth taking. The decision is reported with
its arithmetic (`should_promote_default`).

### 8.3 One report table per provider

Every certification run emits one table per provider, with one row per step:

```
Provider: <name>            Prompt version: <v>       Bars version: v0
| Step | Certified minimum tier | Input tokens | Output tokens | Raw cost / q | Next tier cost / q | Escalation rate | Blended / q | Strict / q |
|------|------------------------|--------------|---------------|--------------|--------------------|-----------------|-------------|------------|
| 1    | ...                    | 4,000        | 1,000         | ...          | ...                | ...             | ...         | ...        |
| 2    | ...                    | 2,000        | 1,000         | ...          | ...                | ...             | ...         | ...        |
| 3    | (code)                 | 0            | 0             | 0            | —                  | —               | 0           | 0          |
| 4    | ...                    | 10,000       | 2,000         | ...          | ...                | ...             | ...         | ...        |
| 5    | ...                    | 175,000      | 10,500        | ...          | ...                | ...             | ...         | ...        |
| 6    | ...                    | 15,000       | 2,500         | ...          | ...                | ...             | ...         | ...        |
| 7    | ...                    | 10,000       | 500           | ...          | ...                | ...             | ...         | ...        |
| Total|                        |              |               | ...          |                    |                 | ...         | ...        |
```

The token counts are the cost file's reference: step 5 = 7 judgments × 25k in /
1.5k out = 175k in / 10.5k out; steps 1, 2, 4, 6, 7 = 41k in / 7k out
(`research/tools/CASELAW_COST_2026-12.md`, §4a).

The blended column uses each step's next-tier cost when one is supplied, so it
is higher than the raw column whenever an escalation is possible. If a step has
no next tier, its blended value equals its raw cost. The strict column reports
the expected value `price + escalation_rate × (next_tier_cost − price)` beside
the literal blended index (§8.1).

**Worked example, Anthropic, illustrative and `NOT CHECKED` for step 5.**
The cost file's Anthropic Best setup puts step 5 on Sonnet 5.5 and the total at
about **$0.594** per question. If Haiku 5.5 passes step 5's bars, one judgment
per call keeps it under the 100k price step, and step 5 costs:

```
(175,000 × $0.10 + 10,500 × $0.50) / 1,000,000 = $0.02275
```

The rest of the Best setup is unchanged (steps 1, 2, 4 Haiku; step 6 Opus 5.5;
step 7 Sonnet check), so the total becomes about **$0.161** per question. That
is the issue's "$0.59 to about $0.16" example, and it is why §9's step-5 test
must separate a cheap model that copies quotes from one that also finds the key
passages.

**Price changes re-rank; they do not recertify.** A price change is not a model
change. Re-run the arithmetic in `economics.rerank_on_price_change`; keep the
old cost for the audit trail; do not re-run the suite. Example: Gemini 3.8 Flash
doubles on 1 January 2027, so the Google row moves down the ranking on that date
without a new certification.

**Report cadence.** Re-rank whenever a provider publishes a price change, and on
the first business day of each month even when no change is announced. The
report states the date checked and the currency (USD).

---

## 9. Tier ladder per step, cheapest first

For each step, the suite walks a provider's tiers from cheapest up and stops at
the first tier that passes that step's bars. That tier is the step's **certified
minimum**. The ladders below are the starting point from the cost file; #198
adds more providers. The standard and scorer are provider-agnostic (§11).

| Provider | Ladder (cheapest first) |
|---|---|
| Anthropic | Haiku 5.5 → Sonnet 5.5 → Opus 5.5 |
| OpenAI | GPT-6 Luna → GPT-6.1 Terra → GPT-6.2 Sol → GPT-6.2 Astra (and `gpt-6.2-astra-law` as an Astra variant) |
| Google | Gemini 3.5 Flash-Lite → Gemini 3.8 Flash → Gemini 4 Carbon |
| DeepSeek | deepseek-flash → deepseek-v4-pro |

**Step 5 is the question.** It reads 5–10 judgments and is about 75–90% of the
cost. The suite must answer: can a cheap tier pass step 5 when code checks every
quote (UC-Q1) afterwards? The step-5 bars are built for exactly that:

- `quote_verbatim_rate` catches the model that paraphrases.
- `key_passage_recall` catches the model that copies easy quotes but misses the
  sentence that decides the case.
- `position_recall_min` catches the model that only reads the start.
- `repeat_stability_rate` catches the model that finds a different passage each
  run.

A cheap tier is certified for step 5 only when all of those pass. A model that
scores 1.00 on verbatim and 0.70 on key-passage recall is not certified, because
the answer step cannot recover a passage the quote step never found.

**One judgment per call.** Step 5 sends one judgment per request. This keeps
each call inside the certified context budget (§13), keeps Haiku 5.5 under its
100k-token price step, and makes per-judgment quote checking possible. It also
means long matters are split, not stuffed into one giant call.

**Cost-first, not cheapest-at-any-price.** The certified minimum is the cheapest
tier that passes. If no tier passes step 6, that provider cannot serve step 6;
the engine uses another provider or fails safe. A provider is never certified on
an average across steps.

---

## 10. Data terms gate

A provider can be certified for production with **real family-law text** only
when its no-training and retention terms are confirmed in writing. This is a
gate on the certification record, separate from the accuracy bars.

| Provider | Terms | Status |
|---|---|---|
| OpenAI | API data not used for training unless opted in; abuse logs up to 30 days by default | Confirmed in the cost file, date checked 2026-12-06 |
| Google | Free tier uses content to improve Google's products; paid tier does not | Free tier **not** allowed for real text; paid tier only |
| Anthropic | No training for commercial products by default; API inputs/outputs deleted within 30 days | Confirmed in the cost file, date checked 2026-12-06 |
| DeepSeek | Training/retention terms **not fully extracted** | **NOT CHECKED**; made-up text only |

Free-lane prototyping (NVIDIA, Groq, OpenCode Zen, and the rest of the #198
sweep) stays on public or made-up text. A provider that is fine on made-up text
is not thereby certified for real text.

---

## 11. Provider-agnostic adapters, the critic, and survival

### 11.1 Adapters

Nothing in the standard is tied to one company. A provider is a ladder of tiers;
the suite drives any provider through three calls (`suite/tools/adapters.py`):

```python
describe()                    # provider, model, prompt version
run_step(step, item_id, payload)   # one pipeline step for one item
certified_tiers(step)         # tiers certified for this step, cheapest first
```

The fixture adapter replays recorded outputs from JSON, so the tests never make
a model call. A live adapter reads its own key from its own environment
variable. No key is ever written to a file, logged, or printed.

### 11.2 The critic is certified on its own

Step 7 is its own certification, with its own bars, and it must come from a
different company than the model that wrote the step-6 answer. The scorer
refuses a same-company critic (`check_critic_independence`), and step 7 carries
a `critic_independent == True` bar, so a same-company or missing critic fails
the step and the run is not certified. Company mapping covers provider names
and today's model names (`anthropic`/`claude-*`, `openai`/`gpt-*`,
`google`/`gemini-*`, `deepseek`). The critic is scored on planted errors (wrong
quote, missing citation, unsupported claim, wrong jurisdiction) and on false
alarms on clean answers. A critic that flags everything is not a gate.

### 11.3 Survival risk

If a provider or model is deprecated, that is a `UC-T1` class failure. The engine
falls to the next certified provider at the same tier, so no single company is a
single point of failure. Certification records are per provider × model ×
prompt version, so losing one record does not take the whole standard down.

---

## 12. Recertification and drift

### 12.1 Recertification triggers

| Trigger | Action |
|---|---|
| Model version changes | Recertify every step for that model. A new snapshot is a new model. |
| Prompt version changes | Recertify every step. A prompt change is a new model for certification purposes. |
| Provider changes the data terms | Re-check the §10 gate; recertify if the change affects real-text use. |
| Daily canary fails | Raise `UC-D1`, escalate the affected step, and schedule a recertification. |
| Live metric crosses a control limit | Raise `UC-D1`, escalate, and schedule a recertification. |
| Price changes | **No recertification.** Re-rank the report only. |
| Schedule | Recertify on the first business day of each quarter even when nothing changed. |

### 12.2 Daily canary questions

A small fixed canary set (about 10 made-up or licensed questions per step) runs
once a day against every certified model. Each canary has a known expected
answer and a known correct quote. A canary failure raises `UC-D1` even if the
statistical monitor has not fired yet, because the canary is a known-answer
test and the monitor is a population test.

The canary set is not the same as the certification corpus. It is small,
stable, and cheap; it exists to catch a silent provider change on the day it
happens.

---

## 13. Certified context budget per model

The advertised context window is not the usable context window, and the
U-shape affects all known models. The engine never sends more than the
**certified context budget** in one call.

### 13.1 Method

For each candidate model, measure accuracy on **our** legal reading task at:

```
4K, 8K, 16K, 32K, 64K, 128K, 256K, 400K, 1M
```

stopping at the model's advertised window. Each length is tested with the key
passage at the **start**, **middle**, and **end**, surrounded by distractor
judgments. Record the full U-curve per model.

**Certified budget** is the longest length where:

1. accuracy at every position stays at least **85% of that model's
   short-context score** (the NoLiMa threshold convention), and
2. the middle position stays within a set gap of the worse of start and end.

v0 uses a 0.10 absolute gap for (2). The code is
`suite/tools/context_budget.py`; it returns the budget, the short-context score,
the threshold, the full curve, and the curve shape (`monotonic`, `u_shaped`, or
`flat`). `u_shaped` means the middle score falls below the worse of start and
end at some length; a curve that simply falls with length is `monotonic`, and a
constant curve is `flat`.

A model that is below 85% at its shortest measured length has **no** certified
budget: the 85%-of-short-score rule is not allowed to certify a model whose best
reading is already unusable.

### 13.2 What the engine does with it

- Never send more tokens than the budget in one call.
- Split longer material with `split_for_calls(total_tokens, budget_tokens)`.
- For step 5, one judgment per call usually fits; a judgment above the budget is
  split, and the split is logged.
- Re-measure the budget when the model version, prompt version, or provider
  changes. A price change does not change the budget.

### 13.3 Prior art

RULER (arXiv:2404.06654): *"While these models all claim context sizes of 32K
tokens or greater, only half of them can maintain satisfactory performance at
the length of 32K."* NoLiMa (arXiv:2502.05167): *"At 32K, for instance, 11
models drop below 50% of their strong short-length baselines."* NoLiMa's README
table lists effective lengths per model, for example GPT-4.1 at an advertised
1M and an effective 16K. Neither benchmark covers the 2026 models we would use,
which is why the sweep is run on our own task and the result is marked
`NOT CHECKED` until it is.

---

## 14. The math: statistical process control

Certification sets the floor; monitoring defends it. The helpers are in
`suite/tools/stats.py`.

### 14.1 Baselines and control limits

Every live metric per model per step gets a baseline `p0` from certification:

- quote-verbatim rate,
- citation-found rate,
- supported-claim rate,
- escalation rate,
- latency.

For a rate, v0 uses a **p-chart** with 3-sigma limits:

```
sigma = sqrt(p0 * (1 - p0) / n)
lower = max(0, p0 - 3 * sigma)
upper = min(1, p0 + 3 * sigma)
```

Each plotted point is one subgroup's proportion (`n` requests per subgroup). A
point outside the limits raises `UC-D1`. It is statistically significant at
roughly the 0.3% level per point; with many metrics, expect occasional false
alarms, so before the engine moves a default tier it confirms the signal with a
canary failure or a second consecutive point outside. A single crossing is
logged and escalated for that request, not used to rewrite the ladder.
`stats.monitor_metric` implements exactly this: it returns `UC-D1` only for two
consecutive crossings or `canary_failed=True`, and marks a single crossing
`watched` with no error code.

For a slow drop that never crosses a single point's limit, use a one-sided
**CUSUM**:

```
S_t = max(0, S_{t-1} + (p0 - x_t) - k)
signal when S_t > h
```

v0 defaults `h = 0.05` and `k = 0.5 × h`. The CUSUM accumulates small misses,
which is exactly what a gradual model or provider change looks like.

### 14.2 Sample size for a real drop

To catch a drop of `d` points with significance `alpha` and power `1 - beta`,
the two-proportion formula is:

```
n = ( z(alpha/2) * sqrt(2 * pbar * qbar)
    + z(beta)   * sqrt(p0*q0 + p1*q1) )^2 / (p0 - p1)^2
```

with `p1 = p0 - d`, `pbar = (p0 + p1) / 2`, `alpha = 0.05`, power = 0.80,
`z(alpha/2) = 1.96`, `z(beta) = 0.8416`.

Worked values from `stats.sample_size_for_drop`:

| Baseline `p0` | Drop `d` | Requests needed |
|---|---|---|
| 0.90 | 0.05 | 686 |
| 0.95 | 0.05 | 435 |
| 0.90 | 0.01 | 14,751 |

The last row is the reason CUSUM exists: a one-point drop is real but needs an
enormous sample to catch with a single p-chart point. v0 sizes the daily
subgroup from the first two rows (a five-point drop) and uses CUSUM for anything
smaller. The worked formula is printed by `stats.sample_size_explanation`.

### 14.3 What counts as drift

A control-limit crossing plus a canary failure, or two consecutive crossings, is
`UC-D1`. It triggers a tier change and a recertification flag. A single marginal
point is logged and watched; it does not by itself move the engine.

---

## 15. Ceilings vs floors

Plainly: **certification and monitoring set and defend a floor; they do not
raise a model's ceiling.** A model whose best possible step-5 key-passage recall
is 77% stays at 77% no matter how many bars it passes. The standard stops a
model from being used below its own ceiling; it does not make the ceiling
higher.

What does raise accuracy is design, not certification. Each lever below is
measured by the suite, so its effect is known rather than assumed.

| Lever | Why it helps | How the suite measures it |
|---|---|---|
| Shorter calls under the certified context budget | Long contexts degrade, especially in the middle. | The §13 sweep and step-5 recall by length and position. |
| Key text placed at the start | The start of a long input is read more reliably than the middle. | `key_passage_recall_by_position`; compare start vs middle vs end. |
| Quote-first extraction | The answer is built from checked quotes, not from memory. | Step-5 verbatim and key-passage bars, then step-6 supported-claim rate. |
| Verification plus fail-safe | The engine refuses to serve an unverified claim. | Step-7 planted-error detection and false-alarm rate; `UC-S1` rate. |
| One judgment per call | Keeps each call inside the measured budget and the price step. | Step-5 latency and context-budget compliance. |
| Cheapest passing tier | Keeps the cost down without lowering the floor. | §8 report and escalation rate. |
| Prompt version changes | A better prompt can raise the ceiling. | Paired runs on the same seed with and without the change; a prompt change is a new certification. |

The suite measures each lever by paired runs on the same items: same model,
same seed, one condition changed. If a lever does not move a measured metric, it
is not claimed as an improvement.

---

## 16. Prior art (what we reuse, and what we do not)

Only sources whose methods or text we can reuse are listed. Quotations are from
the published abstracts unless a line says otherwise.

| Source | Quotation / claim | What we reuse | What we do not reuse |
|---|---|---|---|
| **HELM** — Liang et al., *Holistic Evaluation of Language Models*, arXiv:2211.09110 | *"We adopt a multi-metric approach: We measure 7 metrics (accuracy, calibration, robustness, fairness, bias, toxicity, and efficiency) for each of 16 core scenarios"* and *"we release all raw model prompts and completions publicly for further analysis"* | Multi-metric reporting, standardised conditions, and publishing raw recorded runs. | Its scenarios and its leaderboard; they are not our seven pipeline steps. |
| **LegalBench** — Guha et al., arXiv:2308.11462 | *"a collaboratively constructed legal reasoning benchmark consisting of 162 tasks covering six different types of legal reasoning"*, built from tasks *"designed and hand-crafted by legal professionals"* | The idea of expert-built legal items and a legal-reasoning vocabulary. | Its scores as a stand-in for quote or citation accuracy. The cost file notes the cheap and mid tiers we would use are largely unmeasured on LegalBench, so we do not infer. |
| **OpenAI Evals** — open-source registry and harness | *"We offer an existing registry of evals to test different dimensions of OpenAI models and the ability to write your own custom evals"* | The registry pattern and the JSON/YAML item shape; recording prompts and completions. | The dependency and the model-graded default. Our scored metrics are code-first. |
| **Inspect** — UK AI Security Institute and Meridian Labs | *"An open-source framework for large language model evaluations"* with *"Composable building blocks—datasets, agents, tools, and scorers"* | The separation of dataset, solver, and scorer, and a viewer for recorded runs. | The framework dependency; the seed suite is plain Python. |
| **Model cards** — Mitchell et al., arXiv:1810.03993 | *"Model cards are short documents accompanying trained machine learning models that provide benchmarked evaluation in a variety of conditions"* | Per-model documentation of intended use and measured performance across conditions. | A single aggregate card. We extend it to one record per step and a per-model context curve. |
| **Ragas** — Es et al., arXiv:2309.15217 | *"reference-free evaluation of Retrieval Augmented Generation (RAG) pipelines"* | Faithfulness = supported claims ÷ total claims, and context recall, as formulas. | The LLM-judge dependency for claims that code can check. `claims_grounded` is a code approximation. |
| **RULER** — Hsieh et al., arXiv:2404.06654 | *"only half of them can maintain satisfactory performance at the length of 32K"* | The length sweep with distractors and the warning that advertised windows are not usable windows. | Its synthetic tasks as a certification result; we measure our own legal reading task. |
| **NoLiMa** — Modarressi et al., arXiv:2502.05167 | *"At 32K, for instance, 11 models drop below 50% of their strong short-length baselines."* | The 85%-of-short-context threshold convention and the reported effective-length table (for example GPT-4.1 claimed 1M vs effective 16K). | The claim that its numbers apply to 2026 models; they do not, and we mark ours `NOT CHECKED` until measured. |

**The reusable core.** Multi-metric recording (HELM), expert-built legal items
(LegalBench), a registry and recorded runs (OpenAI Evals, Inspect), per-model
documentation (model cards), faithfulness and recall formulas (Ragas), and the
length/position sweep (RULER, NoLiMa). The standard adds the step-level floor,
the error-code and escalation machinery, the economics rule, and the control
charts.

---

## 17. The seed suite, the scorer, and the tests

Everything lives under `research/prototypes/certification/`:

```
STANDARD_v0.md                 this document
suite/
  seed/step1.json ... step7.json   10 made-up items per step
  fixtures/perfect_run.json        a recorded run that passes every bar
  fixtures/flawed_run.json         a recorded run with one failure per key step
  tools/
    adapters.py                    provider-agnostic adapters and ladders
    bars.py                        pass bars and evaluation
    context_budget.py              certified context budget and splitting
    economics.py                   blended cost, ladders, report arithmetic
    errors.py                      the eight error codes
    escalation.py                  retry → tier → provider → fail safe
    metrics.py                     verbatim quotes, citations, claims, readability
    scoring.py                     per-step scorer and evaluate_run
    stats.py                       p-chart, CUSUM, sample size
  tests/                           166 standard-library tests
```

Run the tests (no model call, no network, no key):

```bash
python3 -m unittest discover \
  -s research/prototypes/certification/suite/tests -v
```

Score a recorded run:

```python
from pathlib import Path
import sys
sys.path.insert(0, "research/prototypes/certification/suite/tools")
import scoring

report = scoring.evaluate_run(
    "research/prototypes/certification/suite/seed",
    "research/prototypes/certification/suite/fixtures/perfect_run.json",
)
print(report["certified"], report["error_codes_seen"])
```

The perfect fixture passes all seven steps and is certified. The flawed fixture
fails step 5 on a paraphrased quote and position recall, step 6 on an invented
citation and wrong jurisdiction, and step 7 on a missed planted error and a
false alarm. The seed suite is made up; the `made_up` flag is checked on every
item, and the tests reject real court domains.

**What the seed suite is not.** It is not the certification corpus. It proves
the scorer and the bars behave; §4 says how many items a real run needs.

---

## 18. Limitations and `NOT CHECKED`

- **No paid model was called for this v0.** Every candidate-model number is
  `NOT CHECKED`. The fixtures are synthetic recordings used to test the scorer.
- **The seed suite is a smoke test.** Ten items per step cannot certify a model;
  §4 sizes the real corpus.
- **2026 models are not on RULER, NoLiMa, LegalBench, or HELM.** Do not infer
  their behaviour from older models. Measure on our task.
- **The blended-cost formula is the issue's literal rule.** §8.1 names the
  dimensional ambiguity and reports the raw cost alongside the index.
- **Statistical monitoring has false alarms.** A single crossing is watched, not
  obeyed; a canary failure or two consecutive crossings is confirmation.
- **Certification is necessary, not sufficient.** It does not replace a lawyer's
  review, and it does not make a model's ceiling higher (§15).
- **Data terms:** DeepSeek is `NOT CHECKED`; the Gemini free tier trains on data.
  Real family-law text waits for written terms (§10).
- **Provider coverage:** the four ladders in §9 are a starting point. #198 adds
  the rest of the ~30 providers. The adapter interface is provider-agnostic.

---

## 19. References

- Liang et al., *Holistic Evaluation of Language Models*, arXiv:2211.09110.
- Guha et al., *LegalBench: A Collaboratively Built Benchmark for Measuring
  Legal Reasoning in Large Language Models*, arXiv:2308.11462.
- Mitchell et al., *Model Cards for Model Reporting*, arXiv:1810.03993.
- Es et al., *Ragas: Automated Evaluation of Retrieval Augmented Generation*,
  arXiv:2309.15217.
- Hsieh et al., *RULER: What's the Real Context Size of Your Long-Context
  Language Models?*, arXiv:2404.06654.
- Modarressi et al., *NoLiMa: Long-Context Evaluation Beyond Literal Matching*,
  arXiv:2502.05167.
- OpenAI Evals, `github.com/openai/evals`.
- UK AI Security Institute and Meridian Labs, *Inspect*,
  `inspect.aisi.org.uk`, `github.com/UKGovernmentBEIS/inspect_ai`.
- `research/tools/CASELAW_COST_2026-12.md` for prices, token counts, data terms,
  and the RULER/NoLiMa effective-length table.

---

## 20. Change log

| Date | Version | Change |
|---|---|---|
| 2026-12-07 | v0 | First draft: step suite, bars, error codes, escalation, economics, recertification, context budget, SPC, ceilings/floors, prior art, seed suite and scorer. |
| 2026-12-09 | v0 | Fix round: gate the critic on `critic_independent`, keep the next-tier cost in the provider table, make `UC-R1` reachable for empty/refused/truncated output, correct the U-shape label, and treat missing repeats as unstable. |

---

*All names, judgments, citations, and answers in the seed suite are invented.
Any resemblance to a real case is coincidental. This is a design prototype, not
legal advice.*
