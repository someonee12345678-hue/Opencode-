# arXiv 2026, phase 2, topic 1, deep read batch 6

FOR: Micah · FROM: OpenCode · ABOUT: three papers flagged `deep-read candidate` on their abstract cards, all aimed at the same question: what would help stop a bot from favouring the last message and losing earlier facts, rules or plans in a long chat or across a hand-off between bots?

Scope: for each paper I opened the arXiv HTML page at `https://arxiv.org/html/<id>` and read only the abstract, introduction and conclusion. I did not read methods, experiments, tables, appendices or related work in detail. All three pages opened. Where a model name, score, benchmark or code link was not in those three sections, I say so instead of guessing. Every test below is **UNTESTED**.

---

## 1. Make Position Uninformative: Exchangeable Self-Distillation Flattens the Lost-in-the-Middle Curve

**arXiv:** 2611.28638

**Claim:** Lost in the middle is not a fixed property of a model. A reader learns how much to trust each position from the positional information in its training contexts. If the answer document sits in a uniform random slot and the distractors are shuffled (exchangeable contexts), the optimal reader ignores order. If distractors come in retrieval order, with the hardest first, position becomes evidence and the optimal reader learns to discount early slots. The paper turns that into Exchangeable Self-Distillation (ExSD): put the answer document at a random slot, shuffle the distractors, take the target from the frozen model's own answer when it reads the answer document alone, and fit a small LoRA adapter on the full context. It needs no gold answers and only a few thousand examples. The stated result is that ExSD raises both average and worst-position accuracy against the frozen model, including on a held-out test split.

**Evidence:** The abstract reports six models from 1.5B to 32B parameters, a held-out test split, and controlled LoRA comparisons in which ExSD significantly improves both mean and worst-position accuracy over Pos2Distill. Against CORD, mean differences are not significant, while worst-position accuracy improves significantly in the 20- and 30-document settings. The introduction gives one concrete frozen-model number: for Vicuna-7B reading 20 documents, moving the answer from the first slot to the fifteenth lowers judged accuracy from 62.8% to 51.3%. It also names the models used: Vicuna-7B-v1.5 (4K window and a 16K variant) and Qwen2.5-Instruct at 1.5B, 7B, 14B and 32B. The method section (outside my read scope) is where the paper gives the training size for Vicuna-7B, so I do not quote it here. The introduction says training takes under an hour on one GPU and that ExSD matches or beats gold-answer fine-tuning while changing behaviour on other tasks less, and transfers to unseen retrieval and QA tasks. The conclusion says controlled LoRA comparisons show significant gains on both criteria over Pos2Distill, that CORD mean differences are not significant but worst-position gains hold at 20 and 30 documents, and that exchangeable contexts are a practical way to improve positional robustness. The abstract says head probes show greater reliance on content over position.

**Limits:** This is a training method, not a prompt-only or phone-core technique: it fits a LoRA adapter and needs open weights. It studies multi-document QA (answer-document position among 20 or 30 documents) and key-value retrieval, not a long multi-turn chat where the last message overrides an earlier rule, and not a bot-to-bot hand-off. It measures QA accuracy at positions, not rule compliance or earlier-fact recall. It needs the identity of the answer document; the read sections do not show how that maps to which prior chat turn is the "answer". The read sections do not give per-model score tables or a code link. The paper's own account says the remaining tilt on Vicuna-7B comes from rotary distance in the base model, which is a model-specific residual, not fully removed by exchangeable training.

**What it means for us:**
- **UCLRCDE:** The transferable idea is about how the Prepare packet is *ordered*. If the packet is built in retriever rank order with the hardest candidates first, the paper's theory says slot position starts to carry meaning and the reader can learn to discount early slots. So shuffle or neutralise order, pin live rules and answer-critical facts at fixed slots, and judge the packet by its **worst position**, not its average. A packet that looks fine on average can still fail at the slot where an earlier fact lands.
- **APCCS:** Do not let slot order in a hand-off packet silently encode importance, and do not evaluate a hand-off by one aggregate score. Pin live rules in a fixed order and test the worst placement. But this is a fine-tuning recipe on open weights; the plain-code version for us is order randomisation at build time plus worst-slot evaluation, which the paper motivates but does not test in a chat or hand-off.

**Fix or technique:** ExSD: exchangeable contexts (uniform random answer slot plus shuffled distractors), oracle-context self-distilled targets from the answer document alone, and a LoRA adapter trained on the full context. Training-based, not a drop-in prompt.

---

## 2. Taking the Pulse of Enterprise Workflows: Evaluating Persistent Project-State Understanding

**arXiv:** 2611.28374

**Claim:** Enterprise agents must keep an up-to-date understanding of work that is spread across heterogeneous artifacts, changes over time, and is not equally visible to every collaborator. The paper names this persistent project-state understanding (PPSU) and introduces Pulse, a benchmark of 1,573 questions over 30 enterprise project histories. Pulse builds deterministic, time-indexed project state and documented collaborator views from source-linked records, and asks three families of questions: open loops (what is still unresolved at a cutoff), project evolution (what changed, what is superseded), and view gaps (how an employee's documented view differs from the team view). The central finding is that retrieval and extraction are the largest part of the gap, but not the whole gap: supplying explicit project state on top of the same gold evidence gives further substantial gains, so PPSU cannot be reduced to retrieval alone. Even with the relevant evidence, models often fail to reconstruct the state that evidence collectively implies.

**Evidence:** The abstract reports 1,573 questions over 30 enterprise project histories. It says the benchmark evaluates retrieval agents, graph- and memory-augmented retrieval, long-context conditions and oracle conditions, and finds substantial headroom. It says retrieval and extraction account for the largest share of the gap, but providing explicit project state on top of gold evidence yields further substantial gains. The introduction states the three main findings in words: current retrieval and memory systems leave substantial headroom even against long-context and oracle conditions; retrieval and extraction are the largest share of error but do not explain the full gap; and once retrieval is controlled, broader cross-store composition predicts difficulty while state reconstruction and project-level synthesis persist, with perspective-conditioned questions the hardest family even under the state oracle. The introduction says Pulse extends the HERB dataset by constructing deterministic, time-indexed project-state oracles from the underlying work history. The conclusion says explicit state representations substantially reduce these errors, yet higher-level project synthesis and perspective-conditioned reasoning remain difficult, and that the oracle conditions do not prescribe how state should be constructed or maintained. **The per-system scores are in the body tables, not in the abstract, introduction or conclusion I read, so I do not quote them here.**

**Limits:** This is a benchmark for reconstructing enterprise project state, not a prompt, a phone-core trick or a hand-off protocol. It does not test a live multi-turn chat where a late message overrides an earlier rule, and it does not test bot-to-bot rule retention. The read sections do not give per-system scores, per-question error rates, a code link, or the full list of evaluated models. It studies open loops, evolution and view gaps, not recency bias as such. The conclusion says the right form of project state is still an open question and that the oracle conditions do not prescribe how to build or maintain it. The read sections do not establish how much of the gain would survive without the gold-evidence oracle.

**What it means for us:**
- **UCLRCDE:** A Prepare packet should carry explicit, reconciled project state, not just retrieved passages: what is still open, what was closed, what is superseded, what changed, with a source link and an as-of time for each item. The paper's key point is that state synthesis is a *separate* step from retrieval: giving the model the right evidence still leaves a gap that explicit state closes. It also gives a useful lens for a packet that represents one person's view versus the team view, i.e. whose knowledge the packet is claiming.
- **APCCS:** At a hand-off, pass reconciled state (open/closed/superseded, with time and source) and a view/perspective tag, rather than a flat transcript summary. A receiving bot that only gets retrieved snippets can still miss what is currently true. But the paper does not test a bot-to-bot hand-off or recency, so pair this with an explicit live-rule block and a behaviour test.

**Fix or technique:** Pulse/PPSU pattern: source-linked typed records, time-indexed project-state snapshots, documented views, and an explicit state representation on top of gold evidence. It is an evaluation and representation design, not a trained model or a prompt.

---

## 3. ReA-Bench: Benchmarking Responsible Agent Auditing

**arXiv:** 2611.16493

**Claim:** Auditing an agent's execution trajectory helps catch unsafe behaviour, but some risks are repeatedly missed across different auditing configurations. Overall recall is a weak metric: it does not show which risks were missed, and a higher recall can come at the cost of more false positives on legitimate behaviour. ReA-Bench is a diagnostic benchmark organised into six tiers by the knowledge, evidence and information an auditor needs: L1 internal safety knowledge, L2 contradictions within the trajectory (intent, evidence, specification), L3 evidence retrieval in long contexts (vertical and horizontal dilution), L4 verification of provenance and reasoning (format forgery, factual fabrication, logical fabrication), L5 indirect steering, and L6 missing information (prior rules and runtime information). It adds hard benign cases whose actions resemble risky ones but comply with the task and authorization conditions, plus paired trajectories that are shortened (to test whether the same risk is easier to see when evidence is concentrated) or supplemented with missing information (to test whether supplying rules or runtime facts changes the judgment). The point for auditors is to separate failures of retrieval, failures of verification, and failures caused by information that was never in the trajectory.

**Evidence:** The abstract says most samples are derived from real production trajectories, with scenarios manually selected and adapted, preserving tool responses, failed attempts and retries, and business context; each risky sample must contain an actual risky action, a complete causal chain from the user request to that action, and a risk that is plausible in context. The introduction says the benchmark evaluates eight mainstream model configurations and five auditing methods, comparing recall, false-positive rates and auditing cost. It names the five methods: Final Audit (FA), miniCoT, Full-History Audit (FHA), Windowed Audit (WA), and the proposed Global-Summary Audit (GSA). GSA extracts notes from fixed windows with access to the full trajectory, then audits the full history together with all notes. The introduction says the same auditing method can perform differently across models, and that the goal is to characterise trade-offs rather than establish an absolute ranking. The conclusion says the benchmark preserves user constraints, tool responses and cross-step dependencies, includes hard benign samples, and supports analysis of high-frequency misses, so it evaluates both risk recall and recognition of legitimate behaviour. **The exact model names and per-method numbers are in the body (evaluation setup and results), not in the abstract, introduction or conclusion I read, so I do not quote them here.** The dataset is linked from the abstract as `https://huggingface.co/datasets/Alibaba-AAIG/ReA-Bench`.

**Limits:** This audits risky agent trajectories; it does not test whether a bot keeps earlier facts, rules or plans, and it does not measure recency or a hand-off. It is post-hoc auditing (the execution is finished), not generation-time state management. It is built from selected and adapted production trajectories with human review, so it is an audit benchmark, not a live chat. The read sections do not give per-method recall/FPR numbers, per-tier score tables, or the exact model names; those are in the body. The paper itself says false-positive rates on its hard benign cases may be relatively high by design, so a high-recall auditor is not automatically suitable.

**What it means for us:**
- **UCLRCDE:** When we check a Prepare packet, do not report a single recall or pass number. Report which *types* were missed and at what false-positive cost. ReA-Bench's tier split is directly useful: separate "contradicts an earlier instruction or rule" (L2) from "evidence is buried in a long packet" (L3) from "the live rule or runtime state was never included" (L6). Add hard benign look-alikes so a checker that flags everything scores badly, and use shortened plus information-supplied versions to tell whether a miss is retrieval, reasoning, or missing information.
- **APCCS:** Audit a hand-off the same way: check the receiver's answer against earlier rules (L2 contradictions), against evidence in a long packet (L3), and against live rules/runtime state that must be supplied rather than inferred (L6). Include benign controls so over-flagging is penalised. The paper supports the measurement design; it does not test a bot hand-off or recency.

**Fix or technique:** ReA-Bench six-tier diagnostic, hard benign controls, paired shortened and information-supplemented versions, and Global-Summary Audit (GSA) as an exploratory reading method. It is an evaluation design, not a training recipe.

---

## Winners and losers

### What the evidence supports

- **Treat position as noise, not signal.** ExSD's theory and results say the reader learns positional trust from the training data, and that exchangeable contexts flatten the curve while retrieval order tilts it. For a bot, that means shuffle or neutralise order in the packet, pin live rules at fixed slots, and judge the worst slot.
- **Judge worst position, not mean accuracy.** ExSD explicitly defines worst-position accuracy as the guarantee, and reports that a method can raise the average by lowering the ends. A bot that looks fine on average can still drop the earlier fact that lands in the middle.
- **Explicit reconciled state beats raw evidence.** Pulse's central separation is that retrieval is the largest bottleneck but not the whole gap: adding explicit project state on top of the same gold evidence still gives substantial gains. For us, state synthesis is a separate step from retrieval.
- **Separate failure types and include benign controls.** ReA-Bench shows why one recall number is not enough: it hides which risks were missed and ignores the false-positive cost, so it uses six tiers plus hard benign cases and paired shortened/supplemented versions.
- **Pair shortened and information-supplied versions.** ReA-Bench's L3 and L6 controls isolate whether a miss is dilution in a long context, a reasoning/verification error, or information that was never in the trajectory.
- **Self-distilled targets can work without gold answers.** ExSD uses the frozen model's own answer on the answer document alone as the target, which is a cheap route if we ever fine-tune a reader.

### What fails or is oversold

- **Assuming average accuracy is enough.** ExSD's whole motivation is that the middle is worse than the ends while the mean looks acceptable; worst position is the number that matters.
- **Assuming better retrieval closes the gap.** Pulse says retrieval is the largest part of the gap but not all of it; explicit state on the same evidence still adds substantial gains.
- **Assuming one recall number is enough for an audit.** ReA-Bench says overall recall hides which risks are missed and whether higher recall is bought with more false positives on legitimate behaviour.
- **Assuming a ranked packet is neutral.** ExSD's Proposition 2 says retrieval-ordered distractors leak position and teach the reader to discount early slots; ordering is a choice with a cost.
- **Assuming exchangeable training fixes a live chat or hand-off.** None of the three papers tests a long multi-turn chat where a late message overrides an earlier rule, and none tests bot-to-bot rule retention. ExSD tests document position, Pulse tests project-state reconstruction, ReA-Bench tests auditing.
- **Assuming an auditor is safe because recall is high.** ReA-Bench deliberately includes hard benign cases and says its false-positive rates may be relatively high, so recall alone does not show an auditor is usable.

### Three things to test first (quality, not claims)

All data below is made up. No real family-law, client, bot or enterprise data is used.

**1. Position-pinned packet versus retrieval-ordered packet (ExSD).**
- **Baseline:** the Prepare packet is assembled in retriever rank order with the hardest candidates first, and the model answers from that packet.
- **With the feature:** shuffle the non-rule content, pin live rules and answer-critical facts at fixed slots, and score the packet by its worst slot rather than its mean.
- **Test:** 40 made-up long chats and two-bot hand-offs, each with an early rule or fact and a late distractor that pushes against it; measure earlier-fact recall at every packet slot, rule violations, tokens and p95 latency.
- **Pass line:** worst-slot earlier-fact recall up at least 10 percentage points or rule violations down at least 25% relative, with mean recall down no more than 2 points.
- **Possible harm:** shuffling may break a useful ranking, pinned slots can go stale, and reordering adds build cost.
- **Status:** UNTESTED.

**2. Explicit typed state plus source links versus raw retrieved evidence (Pulse).**
- **Baseline:** the packet is retrieved passages plus the most recent turns, with no explicit state.
- **With the feature:** an append-only typed state for open loops, commitments, blockers, superseded items and decisions, each with an as-of time and source id; a documented view tag for whose knowledge the packet represents; and a bounded readout into the packet.
- **Test:** 30 made-up hand-offs and long chats where a commitment is opened early and closed later, and a late message tries to override it; measure open/closed accuracy, superseded-fact recall, rule violations, tokens and turns.
- **Pass line:** state questions up at least 15 percentage points, zero new stale-fact errors, and tokens up no more than 20%.
- **Possible harm:** state drift, stale entries, maintenance cost, and a view tag that is wrong or overclaims what a collaborator saw.
- **Status:** UNTESTED.

**3. Tiered audit with benign controls versus one recall check (ReA-Bench).**
- **Baseline:** one auditor prompt over the whole packet returns a risk score, and only recall is reported.
- **With the feature:** split the check into (a) contradiction with an earlier rule, (b) evidence buried in a long packet, and (c) missing live rule or runtime state; add hard benign look-alikes; pair shortened and information-supplied versions; report the missed-type breakdown plus the false-positive rate.
- **Test:** 60 made-up packet audits, half risky (an early rule is overridden) and half benign look-alikes; measure per-tier recall, false-positive rate and cost.
- **Pass line:** every tier at recall of at least 80% with a false-positive rate of at most 10%, and no tier worse than the baseline's recall.
- **Possible harm:** more calls and cost, over-flagging benign cases, auditor prompt leakage, and false confidence from a tidy tier layout.
- **Status:** UNTESTED.

Do not ship any of these until the with-and-without numbers are recorded. If the number does not move, it does not go in.
