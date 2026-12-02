# arXiv 2026 recon (phase 1)

Run date: 2026-12-02. Window: 2026-01-01 to 2026-12-02. Cap: 150 results per topic. Scoring: keywords only.

## Queries used

Categories: cs.CL, cs.AI, cs.LG, cs.IR, cs.SE, cs.MA, cs.CY.
Date filter: `submittedDate:[202601010000 TO 202612022359]`.

**Topic 1 — Recency bias and lost context**

```
(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR cat:cs.IR OR cat:cs.SE OR cat:cs.MA OR cat:cs.CY) AND (abs:"lost in the middle" OR abs:"context rot" OR abs:"positional bias" OR abs:"attention sink" OR abs:"lost in conversation" OR abs:"instruction drift" OR abs:"prompt order" OR abs:"long-context" OR abs:"context compression" OR abs:"context engineering" OR abs:"recency bias" OR abs:"primacy bias" OR abs:"multi-turn degradation") AND submittedDate:[202601010000 TO 202612022359]
```

**Topic 2 — RAG accuracy**

```
(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR cat:cs.IR OR cat:cs.SE OR cat:cs.MA OR cat:cs.CY) AND (abs:"retrieval-augmented generation" OR abs:"hybrid retrieval" OR abs:BM25 OR abs:"reranking" OR abs:"chunking" OR abs:"faithfulness" OR abs:"attribution" OR abs:"hallucination detection" OR abs:"RAG evaluation" OR abs:"RAG" OR abs:"citation accuracy") AND submittedDate:[202601010000 TO 202612022359]
```

**Topic 3 — Legal AI**

```
(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR cat:cs.IR OR cat:cs.SE OR cat:cs.MA OR cat:cs.CY) AND (abs:"legal question answering" OR abs:"statute retrieval" OR abs:"legal hallucination" OR abs:"case-law citation" OR abs:"legal reasoning benchmark" OR abs:"access to justice" OR abs:"self-represented litigant" OR abs:"family law" OR abs:"legal AI" OR abs:"legal reasoning" OR abs:"legal citation") AND submittedDate:[202601010000 TO 202612022359]
```

**Topic 4 — Agents and coding agents**

```
(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR cat:cs.IR OR cat:cs.SE OR cat:cs.MA OR cat:cs.CY) AND (abs:"coding agent" OR abs:"coding agents" OR abs:"multi-agent orchestration" OR abs:"agent reliability" OR abs:"tool use" OR abs:"cost-aware routing" OR abs:"model routing" OR abs:"automated code review" OR abs:"agent evaluation" OR abs:"multi-agent" OR abs:"LLM routing") AND submittedDate:[202601010000 TO 202612022359]
```

**Topic 5 — Evals and guardrails**

```
(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR cat:cs.IR OR cat:cs.SE OR cat:cs.MA OR cat:cs.CY) AND (abs:"LLM-as-a-judge" OR abs:"LLM as judge" OR abs:"abstention" OR abs:"calibration" OR abs:"over-refusal" OR abs:"uncertainty" OR abs:"groundedness evaluation" OR abs:"groundedness" OR abs:"guardrails" OR abs:"abstain" OR abs:"confidence calibration") AND submittedDate:[202601010000 TO 202612022359]
```

**Topic 6 — Memory and prompts**

```
(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR cat:cs.IR OR cat:cs.SE OR cat:cs.MA OR cat:cs.CY) AND (abs:"agent memory" OR abs:"conversation memory" OR abs:"prompt optimization" OR abs:"prompt compression" OR abs:"instruction hierarchy" OR abs:"memory management" OR abs:"prompt engineering" OR abs:"context memory") AND submittedDate:[202601010000 TO 202612022359]
```

**Topic 7 — Small and on-device models**

```
(cat:cs.CL OR cat:cs.AI OR cat:cs.LG OR cat:cs.IR OR cat:cs.SE OR cat:cs.MA OR cat:cs.CY) AND (abs:"on-device LLM" OR abs:"mobile inference" OR abs:"quantization" OR abs:"small language model" OR abs:"small language models" OR abs:"distillation" OR abs:"on-device" OR abs:"edge inference" OR abs:"mobile LLM") AND submittedDate:[202601010000 TO 202612022359]
```

## Counts

| Topic | Name | Kept (deduped) | Raw API total | Status |
|---|---|---|---|---|
| 1 | Recency bias and lost context | 150 | 1972 | capped at 150 |
| 2 | RAG accuracy | 150 | 12094 | capped at 150 |
| 3 | Legal AI | 150 | 193 | capped at 150 |
| 4 | Agents and coding agents | 150 | 8283 | capped at 150 |
| 5 | Evals and guardrails | 150 | 13910 | capped at 150 |
| 6 | Memory and prompts | 150 | 1494 | capped at 150 |
| 7 | Small and on-device models | 150 | 10488 | capped at 150 |

Unique papers in `index.csv`: 943.

## What was missed or capped

These topics hit the 150 cap, so relevant papers beyond the newest 150 per query were not saved: Topic 1, Topic 2, Topic 3, Topic 4, Topic 5, Topic 6, Topic 7.

Queries are OR-combined seed phrases, so a paper only enters a topic if its abstract matches one of that topic's phrases. Papers behind unrelated wording are missed. Scoring is substring keyword counting only; no abstract was read by a model, so ranks are a coarse first pass, not a judgement.

## Suggested phase 2 reading plan (batches of ~10)

Read the shortlist topic by topic, newest/highest score first, about 10 papers per batch. Stop a topic early if the first batch adds nothing new.

- **Batch 1 — Topic 1 (Recency bias and lost context), 10 papers:** 2611.16384, 2612.01078, 2611.06500, 2612.01437, 2612.00825, 2611.39144, 2611.34776, 2611.30130, 2611.28522, 2611.27084
- **Batch 2 — Topic 1 (Recency bias and lost context), 10 papers:** 2611.20403, 2611.19349, 2611.10412, 2611.10175, 2611.09554, 2611.07542, 2611.07256, 2611.40469, 2611.33625, 2611.28995
- **Batch 3 — Topic 1 (Recency bias and lost context), 5 papers:** 2611.24301, 2611.10463, 2611.39543, 2611.39321, 2611.30554
- **Batch 4 — Topic 2 (RAG accuracy), 10 papers:** 2612.01982, 2611.41367, 2612.01130, 2611.41116, 2611.40413, 2612.02208, 2612.01339, 2612.00801, 2611.41170, 2612.01288
- **Batch 5 — Topic 2 (RAG accuracy), 10 papers:** 2611.41053, 2611.40458, 2612.00868, 2612.01979, 2612.01132, 2611.41208, 2611.39979, 2612.02056, 2612.01614, 2612.01547
- **Batch 6 — Topic 2 (RAG accuracy), 5 papers:** 2612.01543, 2611.40294, 2611.39468, 2612.01976, 2612.00706
- **Batch 7 — Topic 3 (Legal AI), 10 papers:** 2605.10186, 2605.21057, 2608.08830, 2610.19427, 2611.19643, 2611.17622, 2604.11699, 2611.21823, 2610.38336, 2606.23716
- **Batch 8 — Topic 3 (Legal AI), 10 papers:** 2605.17639, 2603.26332, 2610.18611, 2608.01292, 2605.26530, 2606.18699, 2605.28120, 2605.25920, 2605.14665, 2605.12012
- **Batch 9 — Topic 3 (Legal AI), 5 papers:** 2604.09069, 2611.37706, 2609.02954, 2609.17546, 2608.14610
- **Batch 10 — Topic 4 (Agents and coding agents), 10 papers:** 2611.40996, 2611.38421, 2611.37216, 2611.40622, 2611.39755, 2612.00411, 2611.40631, 2611.38998, 2611.37149, 2611.41454
- **Batch 11 — Topic 4 (Agents and coding agents), 10 papers:** 2611.36339, 2612.01133, 2612.00978, 2611.40554, 2611.39516, 2611.39242, 2611.36353, 2611.36217, 2612.02421, 2612.01134
- **Batch 12 — Topic 4 (Agents and coding agents), 5 papers:** 2612.00909, 2611.41440, 2611.41382, 2611.40707, 2611.39423
- **Batch 13 — Topic 5 (Evals and guardrails), 10 papers:** 2612.01182, 2612.00274, 2612.01905, 2612.01915, 2611.40112, 2612.02065, 2612.00700, 2612.00829, 2612.00503, 2612.00401
- **Batch 14 — Topic 5 (Evals and guardrails), 10 papers:** 2612.02318, 2612.01019, 2612.00235, 2612.01200, 2611.41314, 2612.02118, 2611.41302, 2611.40870, 2611.40653, 2611.40702
- **Batch 15 — Topic 5 (Evals and guardrails), 5 papers:** 2612.02376, 2612.02348, 2612.02281, 2612.01356, 2611.41522
- **Batch 16 — Topic 6 (Memory and prompts), 10 papers:** 2611.02766, 2611.09721, 2611.35212, 2611.20144, 2611.07123, 2611.04342, 2611.36061, 2611.14009, 2611.03930, 2610.34722
- **Batch 17 — Topic 6 (Memory and prompts), 10 papers:** 2611.40858, 2611.35282, 2611.22102, 2611.19199, 2611.05636, 2611.25461, 2611.20156, 2611.17068, 2611.01700, 2610.40305
- **Batch 18 — Topic 6 (Memory and prompts), 5 papers:** 2610.34673, 2611.24422, 2611.22179, 2611.16414, 2611.12068
- **Batch 19 — Topic 7 (Small and on-device models), 10 papers:** 2611.39696, 2612.01295, 2612.00568, 2611.40625, 2612.01891, 2611.39471, 2611.39994, 2611.39870, 2611.39396, 2612.02106
- **Batch 20 — Topic 7 (Small and on-device models), 10 papers:** 2612.01219, 2612.00324, 2611.40045, 2612.01130, 2612.00510, 2611.41807, 2611.40119, 2611.39489, 2612.01389, 2611.39690
- **Batch 21 — Topic 7 (Small and on-device models), 5 papers:** 2612.00445, 2612.01177, 2612.01483, 2612.00985, 2611.41515
