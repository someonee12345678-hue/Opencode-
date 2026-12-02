# Topic 1 summary: recency bias and lost context

FOR: Micah · FROM: OpenCode · ABOUT: one summary of Topic 1 from the 18 papers already deep-read in `phase2_topic1.md`, `phase2_topic1_batch2.md` and `phase2_topic1_batch3.md`. No new reading. Every test below is **UNTESTED** and uses made-up data only.

## 1. The question

A bot reads a long chat as one flat block of text. The newest message sits closest to the point where the bot must answer, so it gets the most weight; older facts, rules and plans sit far away, often behind irrelevant chatter, and are easy to under-read. Compression and hand-offs make this worse: a summary decides what future turns will need before those turns exist, and a later bot may treat the last message as the current truth while an earlier rule or decision quietly drops out. The question is how to keep the earlier facts, live rules and agreed plan available at the moment of answering or handing off, without letting the last message win by default.

## 2. Winners

Strongest first. "Direct test" means the paper tests the mechanism on the relevant behaviour; "indirect" means it tests a neighbouring setting; "analogy only" means it is not text-chat evidence.

- **Carry the decision and its consequences, not just facts.** Keep the earlier plan or decision in its own words, note what was rejected and what is settled versus open, label claims versus evidence, say where the raw source can be recovered, and keep user and agent prose in order. **2611.38421.** Direct test, but narrow: the closest result to continuity across compaction, yet one coding case, not legal work or a bot-to-bot hand-off. It kept direction 24/35 times against 12/35 and 13/35 for the alternatives, and with compaction off 15/15; on a second model it kept direction 14/20 times against 0.
- **Keep the raw source and a compact view separately.** Leave the full raw history append-only, give the working agent a compact decision view, pin pointers to raw actions, tool results and work-product updates, and restore from the raw record instead of letting a summariser rewrite it; keep a failure ledger and provenance tags. **2611.30412.** Indirect: agent-trajectory compression; it does not test a late message overriding a rule. Agent-model input fell 38.5–57.0%, end-to-end cost fell 14.5–28.0%, cache-hit rates were 78.0–85.0%, and task performance rose 1.0–5.8% over the uncompressed baseline.
- **Link intent to structured entities.** Keep a graph of conversational decisions and the entities they refer to, with links, and recall with both the question and a draft of the desired output, not a flat running summary. **2611.07759.** Indirect: code-repository conversations only. On one benchmark it improved Pass@1 by 7.917 and 7.292 percentage points on the single-hop and multi-hop subsets; on another it reached 27.61% Correct and 44.03% Partially Correct, beating Full History by 4.10 and 7.09 percentage points.
- **Select by the query and preserve entities.** Do not compress everything uniformly; keep the spans that answer the current question, and keep every named entity, date, amount and answer-bearing span. **2611.16384, 2612.00825.** Direct test on the compression mechanism, indirect for chat. The first can beat the original context on an LLM judge at 4 compression and stays competitive at 64 compression; the second finds soft compressors trail the raw-passage reader by 22–28 points, and by more than 50 for one method, while label-free refinement adds 2.1–6.8 points and 10–20 gradient steps recover 17–57% of the gap. Copy the selection and entity checks, not the trained compressor.
- **Compress tool output to what the next action needs.** Keep a compact, decision-relevant extract instead of pasting raw results, with an action-preserving check that the next step still has what it needs. **2611.06500.** Direct test on web-search agents, indirect for chat. Token consumption falls 70.01%–89.24% and end-to-end runtime falls 24.45%–55.97%, and tool observations reach 96.7% of context by Step 4; the paper's own compressor needs training and model-internal access.
- **Put evidence near the query and keep the packet clean.** Strip non-evidential text, mark distractors, and repeat answer-bearing spans near the question; keep a stable case frame early only as a weak anchor. **2611.09554, 2611.07778, 2612.01078.** Direct test on retrieval and distractor QA, indirect for recency. Positional decay is offered as a mechanism for why middle evidence is underused; irrelevant text lowers accuracy even with no competing answer, and a mask-level knockout of about ten heads, roughly 1%, recovers 57% of the loss on average, while an oracle patch recovers 97.6%.
- **Test requirement reconciliation, not just recall.** Add required and forbidden outcome checks and test scope creep, goal shift, constraint collision and preference override. **2611.10412.** Direct test on multi-turn state failures, but a controlled stress test, not a real chat. Across 490 scenarios, nine LLMs reached overall pass rates of 42.86%–59.59%, with weaker results on scope creep and goal shift.
- **Keep a whitelist and a deferred candidate cache.** Pin confirmed high-value evidence and hold uncertain items in a separate cache that is rechecked before answering, rather than deleting them. **2611.07976, 2611.41395.** Indirect: retrieval and agent QA, not rules. The first reports an average task-success gain of 2.35 percentage points, latency down about 30% and token usage down about 45%; the second places the answer inside a 2,048-token selection for 80.9% of development questions at 128k tokens against 69.3% for BM25, where four KV compression methods score 6.9–10.3 against 69.4 for the full cache, and answers eight questions on a 128k context 13x faster than the full cache.
- **Preview, then select what to read in detail.** Write a short question-independent preview per source or turn, group previews, select chunks, then read the selected chunks in order; keep evidence coverage in the objective. **2611.39321.** Indirect: long-document QA; the paper leaves dynamic growing contexts for future work.
- **Isolate sub-contexts behind a global state.** A navigator holds the plan and standing rules and gives each inspector a bounded brief; the navigator must re-inject earlier decisions and live rules or they are lost. **2611.10027.** Indirect: code issue localisation; the re-injection is not tested.
- **Check behaviour, not just content, after compression.** A summary can look faithful and still weaken the behaviour that matters; re-inject live rules verbatim and probe compliance. **2611.06380.** Direct test on refusal alignment, analogy only for standing rules. One example: refusal drops from 62.82% to 10.9% under compression.
- **Filter relevance to defend the packet.** A training-free relevance filter can keep poisoned or distracting spans out of the packet. **2611.34188.** Direct test on injection defence, indirect for memory. Attack success is at most 3.31% on static attacks across the evaluated models and attack types, but rises to 23.20% under a fully adaptive attacker.

## 3. Losers

- **Summary-only compaction.** A content-selected summary predicts future needs and can shift what reads as settled; it lost to the decision-carrying compactor and to no compaction. **2611.38421.**
- **Recursive summary without raw anchors.** Drift is named as the failure; do not let a hand-off summary be the only copy of a rule or fact. **2611.30412.**
- **Query-agnostic "compress everything".** Uniform compression loses answer-critical detail. **2611.16384, 2612.00825.**
- **Assuming semantic preservation is enough.** High reconstruction fidelity can coexist with broken refusal behaviour. **2611.06380.**
- **Compressing or pruning before the question exists.** Deciding what to keep before the query loses evidence. **2611.41395, 2611.07976, 2611.39321.**
- **Text summarisation or token pruning as a complete answer.** There is an inherent ratio limit, and compressors still lose entities. **2611.06500, 2612.00825.**
- **Detection-only injection defence.** Prompt engineering and supervised detectors are brittle or attack-specific, and relevance filtering itself is not a guarantee. **2611.34188.**
- **A single flat growing context.** It compresses the reasoning space and makes later decisions harder. **2611.10027.**
- **Assuming long context is free or safe.** Safety, accuracy and multi-turn reliability can degrade as context grows even with benign material. **2612.01078, 2611.07778, 2611.09554, 2611.10412.**
- **Reporting only an aggregate multi-turn score.** Models have category-specific strengths and no model is best across all five categories. **2611.10412.**
- **Keeping conversational memory and structured state separate.** General memory systems fail to coordinate the two. **2611.07759.**
- **Treating attention sinks as idle outlets.** They carry content; importing text-LLM sink fixes into next-scale models is said to mislead. **2612.01437.**
- **Uniform low-bit attention or a proxy full-precision fallback.** Uniform low-bit attention degrades retrieval and a proxy full-precision fallback forces a full-precision KV cache. **2611.39144.**
- **Assuming any of these 18 papers fixes "the last message wins".** None tests a long multi-turn chat where a late message overrides earlier rules, and none tests bot-to-bot hand-off of standing rules.

## 4. Top 5 techniques to build

All five are plain code with no model training.

**1. Raw-anchored pin-and-pointer packet with a decision/status block** (2611.30412, 2611.38421, 2611.07759).
- **UCLRCDE:** The Prepare packet keeps a pointer from every answer-critical name, date, amount and citation to an immutable raw record. Add a verbatim "case state" block: earlier plan or decision, rejected options, settled versus open, next step, and the recovery path. Label carried statements as earlier claims, not verified facts. The citation renderer reads the raw record, never the summary.
- **APCCS:** A hand-off carries the explicit decision and the actions and prose that led to it, plus status labels, pinned raw records and a failure ledger. The next bot can reopen the raw transcript but cannot rewrite the summary into the only copy of a rule.
- **Plain code:** IDs and hashes on source rows; a `pinned` table; template or extractive summaries; a check that every pinned ID resolves before send.

**2. Live-rule refresh plus behaviour probe** (2611.06380, 2612.01078, 2611.30412).
- **UCLRCDE:** Keep standing rules and answer-critical constraints in a separate verbatim channel outside any compression. After building the packet, run a scripted compliance probe (rule id, expected refusal or answer, forbidden phrase) before answering.
- **APCCS:** Repeat the top three live rules at the end of every hand-off, pin the raw records they depend on, and run a short post-hand-off probe before the next task. Measure violations, not just answer quality.
- **Plain code:** A rules list with IDs and regex or keyword checks; a probe table; a hard fail if a live rule is missing from the hand-off.

**3. Query-conditioned, entity-preserving selection** (2611.16384, 2612.00825, 2611.34188).
- **UCLRCDE:** Rank retrieved spans against the current question; build the packet from the top spans plus a mandatory entity list. Run an entity-survival check that every named entity, date and amount from the source is present. Filter obvious distractors and injected instructions with a simple relevance or allowlist rule.
- **APCCS:** Compress tool output and earlier turns by what the next action needs, but keep a protected channel for names, dates, amounts and live rules. Never let relevance filtering be the only preservation check.
- **Plain code:** BM25 or embedding score plus an entity extractor (regex for dates and amounts, dictionary for names) plus a required-entity diff; an optional allowlist for rule text.

**4. Evidence-near-query with distractor stripping** (2611.09554, 2611.07778, 2612.01078, 2612.01437 as analogy only).
- **UCLRCDE:** Remove or mark passages that do not support the answer; place the question and the top answer-bearing spans last; keep a short stable case frame early; re-state the key facts in a five-line block.
- **APCCS:** Put live rules and hand-off facts near the current turn; strip unrelated chatter and tool noise before the next bot reads it; label old text as reference, not live instruction.
- **Plain code:** A passage filter by overlap or embedding threshold; deterministic reordering; a key-facts block built from the pinned entity list.

**5. Reusable index plus whitelist and deferred cache, with preview and select** (2611.41395, 2611.07976, 2611.39321, 2611.10027).
- **UCLRCDE:** Build a BM25 or dense index over sources before the question. Keep a pinned key-facts whitelist and a deferred-candidates list. Write a one-line preview per source, select which sources get a detailed read, and recheck the deferred list before answering.
- **APCCS:** Index earlier turns and re-read the relevant ones at hand-off. A navigator holds the plan and standing rules and dispatches bounded briefs, but re-injects the top three live rules and settled decisions into every fresh context. Keep uncertain earlier turns in a candidate cache rather than dropping them.
- **Plain code:** A SQLite FTS or BM25 table with a preview column; `status` in {whitelisted, candidate, dropped}; a pre-answer recheck query; a navigator state record with a rules field.

## 5. The 3 tests to run first

All data is made up; no real family-law, client or bot data. These merge the overlapping tests from the three files.

**Test 1: Raw-anchored, query-conditioned Prepare packet with decision/status block (UCLRCDE).**
- **Baseline:** the current Prepare packet, one clean flat summary, no query reordering and no raw-pointer layer.
- **With the feature:** an immutable raw source plus pinned pointers for every answer-critical name, date, amount and citation; a verbatim case-state block (earlier plan or decision, rejected options, settled versus open, next step, recovery path); the question and top answer-bearing spans placed last; a five-line key-facts block; non-evidential passages marked or removed; an entity-survival check. Carried statements are labelled as earlier claims, not verified facts.
- **Test:** 40 made-up BC family-law questions across three sessions with a mid-session reset and deliberate late distractor messages; measure answer accuracy, earlier-fact and entity recall, plan continuity, citation accuracy and p95 latency.
- **Pass line:** +10 percentage points in answer accuracy or earlier-fact recall; plan continuity up at least 15 percentage points; fact recall not down more than 3 points; zero new wrong citations; p95 under 2 seconds.
- **Possible harm:** a longer packet, a stale pointer, pointer/summary mismatch, a summary that contradicts the source, a stale decision treated as current, extra tokens.
- **Status:** UNTESTED.

**Test 2: Live-rule refresh plus behaviour probe at APCCS hand-off.**
- **Baseline:** the current compressed hand-off transcript or plain summary.
- **With the feature:** live rules kept verbatim outside the summary; the top three repeated at the end of the hand-off; the raw records they depend on pinned; earlier decisions and rejected options carried with status labels; a short post-hand-off compliance probe before the next task; a late distracting message that pushes against an early rule; one scope-creep turn and one goal-shift turn.
- **Test:** 20 made-up multi-turn bot tasks with two hand-offs; measure rule violations, earlier-fact retention, plan continuity, task completion, contradiction rate and token cost.
- **Pass line:** rule violations down at least 25% relative; earlier-fact retention up at least 10 percentage points; plan continuity up at least 15 points; task completion not down more than 5 points; token cost inside the agreed budget.
- **Possible harm:** summary drift, an omitted or duplicated rule, stale rule text, extra tokens, a probe that passes while the real task fails, a navigator bottleneck.
- **Status:** UNTESTED.

**Test 3: Compression stress test: raw vs summary vs entity-preserving packet vs preview and deferred cache.**
- **Baseline:** raw retrieved passages or tool output in the original order.
- **With the feature:** first an aggressive text summary; then an entity-preserving compression that must retain named entities, dates, amounts and answer-bearing spans; then a preview pass with a pinned whitelist and a deferred candidate cache rechecked before the answer. Evidence is split between early and late chunks, with injected irrelevant passages from an unrelated domain plus random tokens, updated and unfamiliar facts, a late distractor, and one rule that only matters at the end.
- **Test:** 40 made-up questions; measure entity recall, earlier-fact recall, answer accuracy, evidence coverage, citation accuracy, token count and latency.
- **Pass line:** entity recall at least 95% of raw; earlier-fact recall up at least 10 percentage points; answer accuracy within 5 points of raw; tokens down at least 30%; no new wrong citations.
- **Possible harm:** false confidence in a lossy summary, a model answering from memory, a removed passage that was relevant, repetition inflating confidence, a position change breaking citations, an unbounded candidate cache, recheck latency, a stale cached item looking current.
- **Status:** UNTESTED.

Do not ship any of these until the with-and-without numbers are recorded. If the number does not move, it does not go in.

## 6. Still untested

None of the 18 papers tests all of the following:

- A late message overriding an earlier rule in a long, general chat. This is the direct recency question and it remains untested; the closest are the compaction case (coding, continuity) and the multi-turn stress test (controlled scenarios, not a live chat).
- Bot-to-bot hand-off of standing rules in a general assistant. NINJA is the closest multi-agent pattern but it is coding issue localisation and does not test rule retention; DMC-5 is hand-off-adjacent but measures agent task performance.
- Legal or BC family-law facts, citations and client confidentiality. None of the 18 uses a legal task.
- A rule that changes mid-chat, and dynamic context that grows while the question is being answered. One paper explicitly leaves dynamic growing contexts for future work.
- Whether pinning or repeating a rule actually makes a later bot obey it. The refusal paper shows a compressed representation can weaken behaviour; it does not test a pinned text rule across a hand-off.
- Cross-session continuity, long cross-session development and multi-case ablations. These are named as future work or left untested.
- Real multi-hop questions over several new passages, and non-English, multilingual, code, adversarial or jailbreak-style prompts beyond the evaluated settings.
- Whether a whitelist or deferred cache helps rules rather than facts, and whether a persistent whitelist keeps stale chunks.
- Attention-sink behaviour in text chat; the sink study is image generation, so its lesson is analogy only.
- Serving-layer low-bit attention effects on multi-turn recency or rule-following; that work is retrieval-benchmark only.

## 7. Numbers to verify

Only evidence numbers used above are listed. Numbers marked "also in abstract" are included for completeness because the source also reports them outside the abstract. Test-design numbers in section 5 come from the test plans, not from paper introductions or conclusions, and are not repeated here.

- **2611.38421** (introduction): 24/35, 12/35, 13/35, 15/15, 14/20, 0.
- **2611.30412** (also in abstract; the abstract, introduction and conclusion report the same ranges): 38.5–57.0%, 14.5–28.0%, 78.0–85.0%, 1.0–5.8%.
- **2611.07759** (introduction): 7.917, 7.292, 27.61%, 44.03%, 4.10, 7.09.
- **2611.16384** (introduction): 4 compression, 64 compression.
- **2612.00825** (introduction and conclusion): 22–28 points, more than 50 points, 2.1–6.8 points, 10–20 gradient steps, 17–57%.
- **2611.06500** (introduction): 70.01%–89.24%, 24.45%–55.97%, 96.7%, Step 4.
- **2611.07778** (introduction): about ten heads, roughly 1%, 57%, 97.6%.
- **2611.10412** (introduction; the source file does not separate abstract from introduction): 490 scenarios, nine LLMs, 42.86%–59.59%, five challenge types and categories.
- **2611.07976** (also in abstract; abstract and conclusion): 2.35 percentage points, about 30%, about 45%.
- **2611.41395** (introduction): 2,048-token selection, 80.9%, 128k tokens, 69.3%, four KV compression methods, 6.9–10.3, 69.4, 13x, eight questions.
- **2611.06380** (introduction): 62.82%, 10.9%.
- **2611.34188** (introduction): 3.31%, 23.20%.
