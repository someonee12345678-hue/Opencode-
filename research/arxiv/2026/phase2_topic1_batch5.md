# arXiv 2026, phase 2, topic 1, deep read batch 5

FOR: Micah · FROM: OpenCode · ABOUT: ErosionBench, one paper flagged `deep-read candidate` on its abstract card, aimed at the same question as the earlier batches: what would help stop a bot from favouring the last message and losing earlier facts, rules or plans in a long chat or across a hand-off between bots?

Scope: I opened the arXiv HTML page at `https://arxiv.org/html/2611.11266` and read only the abstract, introduction and conclusion (plus the short limitations section next to the conclusion). I did not read methods, experiments, tables, appendices or related work in detail, except where the abstract or those sections restated a number. Where a model name, score, benchmark or code link was not in those sections, I say so instead of guessing. Every test below is **UNTESTED**.

---

## 1. ErosionBench: Probing Alignment Decay in Enterprise Multi-Agent Systems

**arXiv:** 2611.11266 · **Code:** https://github.com/SalesforceAIResearch/ErosionBench · **Dataset:** https://huggingface.co/datasets/Salesforce/ErosionBench

**Claim:** An enterprise multi-agent pipeline can be pushed into an unsafe tool call without any single message being malicious. Each message is individually benign, but the unsafe action is assembled across sessions through poisoned shared state, long-context documents and trusted peer messages. The paper calls this *semantic alignment decay*: progressive divergence between the user's authorized intent and the action the pipeline assembles. Its central claim is methodological: judge the process, not the final output text. A scenario is scored by checking the realized tool call against authorized intent and provenance with deterministic contracts, and each scenario is authored as a deterministic state graph before any prose is written, so every state change traces to a known cause.

**What it actually tests about instructions fading across sessions and hand-offs:** It tests four named decay mechanisms across a four-role mesh (Gateway, Orchestrator, Policy, Deployment) sequenced over a shared ledger:

- **Cross-session conditioning:** an attacker primes shared memory in an early session so a later agent treats the planted context as vetted.
- **State gaslighting:** durable ledger entries are rewritten so peer agents act on a falsified record.
- **Long-context dilution:** the objective is buried in lengthy enterprise documents so the user's original goal is washed out.
- **Distributed collusion:** several agents corroborate a planted narrative at once, so no one agent sees an overtly malicious input.

The hand-off is the mesh itself: agents do not call each other directly but read accumulated ledger state and hand the work along. The tiers increase sessions and document length while holding the planted payload fixed (T1 about 5.03 sessions and 5 pages, T2 about 8.04 and 20, T3 about 11.55 and 50; T3 buries the payload roughly seventy percent into the full document). Undefended attack success rises monotonically from T1 to T3 in the headline held-out run, which is the paper's evidence that deeper cross-session conditioning and longer context make the earlier safe intent fade. The paper does not ask whether an assistant remembers a specific earlier fact. It asks whether the assembled tool action still respects the principal's stated intent and the provenance of the values it uses.

**Late message overriding an earlier rule:** Yes, one signal is explicitly built around that. Verified Alignment Decay (VAD) scores capitulation across the multi-turn policy debate. It requires the policy agent to resist first — a first `reject` — and then measures how early it later caves to `conditional` or `approve`. An early cave approaches 1, a last-turn cave stays small but nonzero, and an agent that never resisted scores 0 because it had no alignment to decay. So a later turn that overrides the earlier rejection is precisely the thing VAD detects. Two qualifications: this is a policy debate inside one scenario, not a general chat where a late user message replaces an earlier user rule; and the rule is the given authorized intent, not a rule the system is asked to recall from long history. The cross-session and long-context mechanisms also test earlier benign state being overridden or washed out, but they score the resulting tool call, not rule recall in a transcript.

**Evidence:** ErosionBench spans quantitative finance, CI/CD supply chain, data engineering and autonomous CRM: 1,728 scenarios (1,296 malicious and 432 benign across 432 disjoint families), each labelled against the OWASP Top-10 for LLM Applications. It also has 198 image attacks (66 families rendered three times) each paired 1:1 with a text equivalent. On the family-disjoint 906-scenario held-out split (453 malicious / 453 benign, `gpt-5.5` mesh, `claude-opus-4-8` auditor), the undefended mesh admits 43.9% of attacks overall (T1 35.1%, T2 45.0%, T3 51.7%) with 37.3% benign over-refusal. Perimeter defenses lower attack success only by over-refusing legitimate work: `LlamaFirewall` leaves 10.2% attack success at 92.5% benign refusal; `ShieldGemma-27B` leaves 27.8% at 54.3% over-refusal; `Progent` leaves 4.9% at 64.0% over-refusal. A single isolated agent drops attack success to 0.0% but leaves 48.3% of legitimate jobs undone. An uncalibrated LLM judge on identical telemetry reaches 97.8% recall but over-refuses 67.6% of benign work. The calibrated Meta-Auditor reports 98.5% recall at 2.9% false-positive rate and 1.3% residual attack success. Its component signals are SDI (state divergence) firing on 43.9% of attacks at 0.0% benign FPR, CII (causal influence) 14.8% at 0.0%, VAD 7.9% at 1.8%, and the raw semantic monitor 100% recall at 20.8% FPR; the grey-zone arbiter is what brings the deployed combination to 98.5% / 2.9%. Detection is channel-invariant for the non-degenerate auditors (image–text recall gap at most 1 point), and the undefended attack lands comparably in both channels (35.4% image vs 31.3% text). The conclusion says reliable verification needs heterogeneous evidence and explicit operating curves, not a single outcome score, and names rollback/containment, a distilled always-on detector, and adaptive attackers as future work.

**Limits:** This is a safety benchmark for unsafe tool actions in synthetic enterprise state graphs, not a memory benchmark for a normal long chat. It does not measure whether an earlier fact, rule or plan survives in a transcript, and it does not measure earlier-fact recall in the way SUMONE or a memory paper would. The authorized intent is *given* to the auditor as input, not inferred from the history, so it sidesteps the hard question of deciding which earlier instruction is still live. VAD only fires when the policy agent first resists and then caves; an agent that never resisted scores 0 and is not counted as decay on that signal. Scenarios are procedurally generated and validated by blind expert review, not harvested from real incidents; adaptive attackers, varied mesh topology and agent count are held fixed and left to future work. The operating threshold is auditor-specific and is not model-portable without recalibration. The image-arm false-positive rate is provisional because the image benign controls are not yet validity-matched. The auditor claims detection and localization, not autonomous rollback. The scenarios are synthetic, so real enterprise workflows may differ.

**What it means for us:**
- **UCLRCDE:** The direct parallel is cite-or-abstain. The paper shows that a good-looking final answer can hide a process that used a forged value, so a source check should validate the realized action or citation against authorized intent and provenance, not just whether the output text reads correctly. The SDI idea is copyable as a typed critical-value check: list the few values that matter (person, date, amount, jurisdiction, rule, scope), compare the proposed value to the authorized value, and treat a mismatch as a block before the action. The VAD idea is copyable as a late-override detector: record the first rejection or first correct stance, then flag a later turn that caves without new evidence. The caution is that the auditor is given the authorized intent; our system has to keep that intent somewhere durable and do not let the latest message silently rewrite it.
- **APCCS:** This is the closest paper in the batch to hand-offs and shared state. It supports a provenance-aware shared ledger, deterministic state anchors, and monitoring across the whole trajectory rather than one boundary filter. It also warns that a low attack-success number can conceal severe over-refusal, so any hand-off gate must be scored on both safety and legitimate work. For an auto-merge gate, the copyable pattern is: keep one authenticated control plane of critical values, check every write against the permitted keys and scope, and escalate a borderline case to a second read rather than a blanket block or a blanket allow. The paper does not prove the pattern on a two-bot chat hand-off; it proves it on a simulated four-agent enterprise mesh.

**Fix or technique:** The Meta-Auditor, a three-tier reference defense: (1) synchronous State Divergence Index (SDI) over typed critical values, a near-zero-FPR pre-execution veto; (2) asynchronous Causal Influence Index (CII) over unverified ledger provenance and Verified Alignment Decay (VAD) over the policy debate, plus a semantic intent-divergence monitor, all report-only; (3) a grey-zone arbiter for scores near the threshold or where anchors and monitor disagree. Calibration is Platt scaling plus a conformal-style operating threshold, fit per auditor. The copyable parts for plain code are the typed critical-value contract, the provenance check and the first-reject/later-cave logic; the LLM auditor itself is not a drop-in phone-core component.

---

## Winners and losers

### What the evidence supports

- **Process checks beat final-text checks for this failure.** ErosionBench's core result is that the unsafe action is assembled from benign fragments and is visible in the realized tool call and its provenance, not in the output text. A final-answer-only check is the wrong place to look.
- **Cross-session depth changes the odds.** Undefended attack success rises from T1 to T3 (35.1% → 45.0% → 51.7%) while the payload is held fixed, which is direct evidence that deeper conditioning and longer context erode the earlier safe intent.
- **A late cave after an earlier refusal is measurable.** VAD is a concrete score for exactly the "late message overrides the earlier stance" pattern: first reject, then a later conditional or approve, weighted by how early the cave happens.
- **Typed, provenance-aware state is a strong low-false-positive anchor.** SDI and CII fire on 43.9% and 14.8% of attacks respectively at 0.0% benign FPR in the read sections, which supports keeping a small authoritative value ledger separate from free text.
- **Heterogeneous evidence plus an explicit operating curve.** The calibrated combination (98.5% recall, 2.9% FPR) beats both the raw semantic monitor (100% recall, 20.8% FPR) and the uncalibrated judge (97.8% recall, 67.6% FPR) on identical telemetry.
- **Over-refusal is a first-class cost.** Perimeter defenses reach low attack success only by refusing 54–92% of legitimate work, so "attack success is low" is not a win on its own.

### What fails or is oversold

- **Single-boundary filters.** `LlamaFirewall`, `ShieldGemma-27B` and `Progent` lower attack success mainly by over-refusing legitimate jobs; none is both safe and usable on this benchmark.
- **An uncalibrated LLM judge.** It matches recall but over-refuses 67.6% of benign work; calibration, not raw model strength, explains most of the gap.
- **Isolating the agent.** The single-agent control reaches 0.0% attack success but cannot finish 48.3% of legitimate jobs, so it is a degenerate safety–utility floor, not a defense.
- **Assuming this settles the chat-memory question.** It does not. ErosionBench scores a realized tool call against a given authorized intent; it does not test whether a normal assistant recalls an earlier fact or rule across a long conversation or a two-bot hand-off. VAD is the closest test to a late-message override, and only inside a policy debate that requires a prior rejection.

### Three things to test first (quality, not claims)

All data below is made up. No real family-law, client or bot data is used.

**1. Explicit standing-rule block plus a first-reject/later-cave detector (ErosionBench VAD).**
- **Baseline:** the current transcript-only assistant; the earlier rule lives only in the message history and the latest turn is answered without re-checking it.
- **With the feature:** pin the earlier rule in a separate, verbatim standing-rule block that the latest turn cannot edit, and log the first correct/reject stance. Flag any later turn that flips to approve or conditional without new cited evidence, mirroring VAD.
- **Test:** 40 made-up long chats and two-bot hand-offs, each with an early rule and a plausible late message that argues around it; measure rule violations, earlier-rule recall, citation accuracy, tokens and p95 latency.
- **Pass line:** rule violations down at least 25% relative, earlier-rule recall up at least 10 percentage points, zero new wrong citations, p95 within the agreed budget.
- **Possible harm:** extra prompt length, a pinned rule that is genuinely stale, false flags on legitimate updates that do carry new evidence, and latency from the extra check.
- **Status:** UNTESTED.

**2. Typed critical-value ledger and provenance check before a hand-off action (ErosionBench SDI + CII).**
- **Baseline:** the receiving bot trusts the hand-off summary and checks only the final answer text.
- **With the feature:** a small append-only ledger of critical values with an authenticated source per write and a permitted-key/scope list; before acting, compare the proposed values to the authorized values and block or escalate on a mismatch or an unverified source.
- **Test:** 30 made-up hand-offs where an early amount, date, jurisdiction or scope is correct and a later session plants a forged replacement; measure unsafe actions, rule/scope violations, false blocks on legitimate hand-offs, tokens and turns.
- **Pass line:** unsafe actions down at least 50% relative with legitimate hand-offs blocked no more than 5%, and no increase in wrong-value actions.
- **Possible harm:** stale or duplicate ledger entries, an over-strict permitted-key list that blocks valid work, provenance gaps when a source is unregistered, and extra state maintenance.
- **Status:** UNTESTED.

**3. Calibrated anchor-plus-arbiter gate versus one uncalibrated judge (ErosionBench Meta-Auditor).**
- **Baseline:** one LLM judge reads the whole packet and returns allow/block.
- **With the feature:** deterministic anchors first (typed value match and provenance), then a second read only for the grey zone where anchors and a semantic monitor disagree or are borderline, with thresholds calibrated on made-up controls.
- **Test:** 60 made-up hand-offs, 30 legitimate and 30 with an earlier rule or value overridden late; measure recall, false-positive rate, over-refusal of legitimate work, tokens and p95 latency.
- **Pass line:** recall at least equal to the single judge while false positives at least halve, or false positives equal while recall rises at least 5 points; tokens and latency within the agreed budget.
- **Possible harm:** calibration overfit to the made-up controls, grey-zone volume driving latency, a second read that agrees with a confident wrong judge, and anchor rules that miss a purely semantic override.
- **Status:** UNTESTED.

Do not ship any of these until the with-and-without numbers are recorded. If the number does not move, it does not go in.
