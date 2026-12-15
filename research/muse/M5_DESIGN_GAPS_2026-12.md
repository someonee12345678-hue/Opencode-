# M5 — Six design gaps from #304 (BC legal sources)

Research date: 2026-12-12. Every link below was read 2026-12-12 unless marked NOT CHECKED.
Free routes first; paid/licence flagged, not dropped. Public legal text only; made-up examples only.
Rating is against a plain chatbot (ChatGPT/Gemini/DeepSeek/Claude/Muse with no tools):
what does the pick add that the chatbot cannot already do from memory?

## Summary table

| Point | Verdict (confidence) | Top link (read 2026-12-12) | What to build |
|---|---|---|---|
| D8 Overruled check + proof of rule version | **win** (high for version proof; medium for free treatment) | https://huggingface.co/datasets/a2aj/canadian-case-law | Citation-graph triage (A2AJ `cases_citing` + CanLII citator metadata) → human/LLM treatment label with quoted passage; BC Laws point-in-time + Gazette snapshot store with hash + date |
| D10 Which law applies, as of when + intake | **win** (high) | https://www.bclaws.gov.bc.ca/civix/document/id/roc/roc/11025_13 | Date-router: event/filing/hearing dates → transitional-section lookup table + Interpretation Act defaults; structured intake checklist ending "is that all, or is there more?" |
| D5 Drift statistics (~20 canaries/day) | **win** (high) | https://drift-caliper.readthedocs.io/en/latest/charts/ | Bernoulli CUSUM on individual pass/fail (not daily %), ARL₀ stated, baseline ≥100 judgements, one chart only or budget split |
| D6 Weight of last message (primacy/recency) | **toolbox** (high that effect is real; medium on size in current models) | https://arxiv.org/html/2307.03172 | Order-swap / repeat-fact canary in the harness; put governing instruction first AND last; short structured fact block, not long chat |
| D15 Anonymising before AI | **win** (high) | https://raw.githubusercontent.com/microsoft/presidio/main/docs/anonymizer/index.md (search-read; see NOT CHECKED) | Local Presidio + spaCy, reversible role placeholders (`[MOTHER_1]`), human review screen, never send raw; measure quality drop on own canaries |
| D17 Compact phone design, stressed users | **toolbox** (medium-high) | https://civilresolutionbc.ca/wp-content/uploads/CRT-Accessibility-Plan-2026.pdf | One question per screen, ≥44px targets, grade 6–8 plain language, progress + save/resume, Solution-Explorer-style guided path |

---

## D8 — Overruled check, and proof of the rule version

### What exists (free first)

1. **A2AJ Canadian Case Law (free, open).** Read 2026-12-12:
   https://huggingface.co/datasets/a2aj/canadian-case-law
   - "~294k cases"; BCCA 14,801 rows (1999–2026), BCSC 52,693 rows (2000–2026), SCC 10,903.
   - Rows carry `cases_cited`, `cases_citing`, `citing_cases_count` — "enabling citation
     analysis, precedent mapping" (8 words). Inbound = corpus cases citing the neutral citation.
   - Limits stated on the page: neutral-citation pattern matching only, so pre-~2000 reporter
     cites are under-represented; inbound reflects only corpus coverage; texts are unofficial,
     verify at `url_en`; upstream licence per document may limit commercial use (flag, not a drop).
   - **Adds vs chatbot:** a real, dated citation graph. A chatbot can *claim* a case was
     overruled; it cannot enumerate who cited it. This can.
2. **CanLII API citator (free by application; key required — flag).** Official CanLII API
   documentation page: **NOT CHECKED** — site search 2026-12-12 returned no official doc page,
   and no sign-up was made (per task limits). Secondary description read 2026-12-12:
   https://OSINTtools.io/apis/canlii/ — metadata-only REST API, `api_key` required, key requested
   via CanLII feedback form, endpoint `/caseCitator/en/{databaseId}/{caseId}/{metadataType}`
   with `citedCases|citingCases|citedLegislations`; citator English only; no full text.
   Cost/terms/rate limit: **NOT CHECKED** (not stated in the secondary page; official terms not opened).
   - **Adds vs chatbot:** authoritative citing list to cross-check A2AJ gaps (esp. BCPC/tribunals
     A2AJ lacks). Treatment (overruled/distinguished/followed) is **not** in the metadata —
     that judgement still has to be made from the citing text.
3. **Paid citators — how they do it (flag: paid).** Read 2026-12-12:
   - QuickCITE (Lexis): https://lnrc.custhelp.com/app/answers/answer_view/a_id/1083640/loc/en_US
     Signals: Negative (reversed/quashed/not followed/questioned), Cautionary (distinguished),
     Positive (affirmed/followed), Neutral (mentioned/explained/cited). Editorially assigned.
   - KeyCite Canada (Westlaw): http://web5.uottawa.ca/www2/rl-lr/eng/case-law/1_14-noting-up_keycite.html
     Treatments: Followed / Distinguished / "Not followed/overruled" / Considered / Referred to;
     coverage from 1987 (appellate unreported) / 1992 (superior courts).
   - Lesson to copy: a small fixed treatment vocabulary + "trumping order" (worst treatment
     wins the flag) + court-level/jurisdiction filter. That taxonomy is free to replicate;
     the editorial labour behind it is what the subscription buys.
4. **Proof of rule version — BC Laws point-in-time (free, official).** Search-read 2026-12-12:
   BC Laws FAQ lists "Act Point in Time", "Regulation Point in Time", "Table of Legislative
   Changes", "Historical Table" (https://www.bclaws.gov.bc.ca/civix/content/lc/bcgaz2/gaziiprev/695785321/?xsl=/templates/browse.xsl).
   Archived consolidations exist with "current to <date>" banners, e.g. Family Law Act
   current to 2026-11-24 (opened 2026-12-12, link in D10) and archived 2013/2014/2021/2024
   consolidations in search results. **NOT CHECKED:** the point-in-time UI itself for a
   specific rule/date (Supreme Court Family Rules B.C. Reg. 169/2009; Provincial Court Family
   Rules B.C. Reg. 120/2020) — needs a firsthand click-through test before relying on URL shape.
5. **BC Gazette Part II (free, official) — the amendment instrument itself.** Read via search
   2026-12-12, e.g. B.C. Reg. 219/2023 (https://www.bclaws.gov.bc.ca/civix/document/id/lc/bcgaz2/219-2023):
   Order in Council amending both Supreme Court Family Rules and Provincial Court Family
   Rules, "effective November 15, 2023". Gazette gives deposit date, OIC number, effective
   date, and the exact strike/substitute text — the primary proof a version changed on a date.

### What to build
- **Treatment triage, not a fake citator:** for a cited case, pull A2AJ `cases_citing`
  (and CanLII `citingCases` if a key is ever approved), filter to same/higher court
  (SCC > BCCA > BCSC > BCPC), fetch only those citing passages, label each with the
  QuickCITE/KeyCite vocabulary, and **quote the passage** (verify.py-style) behind every
  negative/cautionary label. No passage = label stays "cited, treatment NOT CHECKED".
  Never print "still good law" — print "no negative treatment found in <sources> as of <date>".
- **Version store:** for each tracked instrument (FLA, SC Family Rules, PC Family Rules),
  snapshot BC Laws consolidation + Tables of Legislative Changes + Gazette OIC on change;
  store effective-from/to, source URL, retrieval date, SHA-256. Answer "version on date X"
  from the store, with the Gazette instrument as proof. This is deterministic code, no LLM.
- **Vs chatbot:** chatbot memory cannot prove a 2019 rule version or enumerate citing cases;
  both builds produce checkable artefacts. **Verdict: win.** Confidence high (version),
  medium (treatment — depends on corpus gaps, esp. pre-2000 and BCPC).

## D10 — The judge's viewpoint: which law applies, and as of when

### What exists
1. **Family Law Act Part 13 transitional provisions (official, opened 2026-12-12):**
   https://www.bclaws.gov.bc.ca/civix/document/id/roc/roc/11025_13
   - s.250: "former Act" = Family Relations Act as it read immediately before repeal.
   - s.251: pre-2013 custody/guardianship/access orders map to guardian/parental
     responsibilities/parenting time/contact — content carried over, labels change.
   - s.252: property-division proceedings/agreements under the former Act continue under
     the former Act "as if the former Act had not been repealed" (unless spouses agree otherwise).
   - s.254: coming into force is not itself a change in circumstances for varying orders.
   - s.255: former-Act restraining orders continue per their terms.
   - Ministry section notes (search-read 2026-12-12):
     https://www2.gov.bc.ca/assets/gov/law-crime-and-justice/about-bc-justice-system/legislation-policy/fla/part13.pdf
     — general rule is immediate use of the FLA even for disputes started under the FRA,
     with property/pension/restraining-order exceptions; FLA fully in force 2013-03-18.
2. **Interpretation Act (BC), RSBC 1996 c.238 (search-read 2026-12-12):**
   https://www.bclaws.gov.bc.ca/civix/document/id/consol33/consol33/00_96238_01
   - s.4: enactment commences at beginning of in-force day; repealed-and-replaced ceases
     when the new one commences. s.7: enactment "always speaking", applies to circumstances
     as they arise. ss.35–36: repeal / repeal-and-replacement defaults (full text of s.35
     beyond (1)(a): **NOT CHECKED** in this pass — read before encoding).
   - Pattern: specific transitional section beats general Interpretation Act default;
     procedure/rules generally apply as of the step being taken, substantive rights as
     the transitional provision directs. (Stated as design hypothesis to verify per
     instrument, not as legal advice.)
3. **Intake questionnaires (free examples, search-read 2026-12-12):**
   - BC first-meeting checklist: https://treadstonelaw.ca/articles/what-to-bring-first-family-law-meeting-british-columbia
     — timeline (cohabitation/marriage/separation dates), children, existing orders/agreements,
     deadlines, safety/family-violence notes, documents list.
   - Family intake checklist structure: https://evidencia.legal/blog/en/client-intake-checklist-family-law
     — conflict names first, safety screening for everyone, children, urgent deadlines,
     international elements, finances. (Commercial blog — copy the structure, not the text.)

### What to build
- **Date-router table (code, not prompt):** inputs = event dates, agreement/order dates,
  filing date, hearing/step date, issue type. Output = governing instrument + version +
  the transitional section that says so, each row sourced to BC Laws. Unknown date →
  ask, never guess; the router refuses rather than defaults silently.
- **Intake that ends open:** sections above, each closing with "is that all, or is there
  more?" plus a final catch-all ("anything else a judge would want to know?") and a
  missing-documents list. Dates captured here feed the date-router directly.
- **Vs chatbot:** a chatbot blends eras (custody/access language in a 2026 FLA answer is
  the classic tell). A sourced router makes era errors structurally impossible for covered
  transitions. **Verdict: win, confidence high.**

## D5 — Drift statistics for ~20 daily canaries

### What exists
- **Caliper (LLM drift charts), opened 2026-12-12:**
  https://drift-caliper.readthedocs.io/en/latest/charts/
  - EWMA = default for small gradual drift, λ=0.2 conventional; CUSUM optimal for a
    pre-named sustained shift; Shewhart catches single blow-ups, misses slow drift.
  - **Bernoulli CUSUM for pass/fail:** each judgement is one observation (1.0/0.0);
    exact ARL₀ via Markov chain; designed at Clopper–Pearson confidence bound, not the
    observed rate, because a small baseline can look falsely clean; needs ≥100 judgements
    baseline; with ≤3 baseline failures detection figures are honestly reported `None`.
  - **p-chart rejected** by that project: integer limits make achievable false-alarm
    rates discrete (250 or 800, not 370); randomisation rejected as non-auditable.
  - Multiple charts multiply false alarms: two charts at ARL₀=370 ≈ halve time between
    false alarms; budget must be split.
- Licence/price of Caliper: **NOT CHECKED** on the page read — check repo licence before
  vendoring; the maths (Bernoulli CUSUM, ARL) is textbook and free to reimplement plainly.
- Sequential tests generally: CUSUM *is* the sequential test here; a daily two-proportion
  z-test on n=20 has almost no power (one question = 5 percentage points) and repeated
  daily peeking inflates false alarms — that is exactly what ARL₀ calibration fixes.

### What to build
- Record **individual** canary results (question id, model, pass/fail, date), never only
  the daily %. Run one Bernoulli CUSUM per model (tuned to e.g. failure-rate doubling),
  state ARL₀ in every alert ("false alarm expected once per ~370 judgements ≈ 18 days
  at 20/day" — arithmetic, label as such), and require a minimum baseline before alerting.
- Keep a Shewhart-style hard rule for catastrophe (e.g. ≥X fails in one day) separate
  from the drift chart, with its own false-alarm budget.
- **Vs chatbot:** chatbots cannot monitor themselves; any "feels worse lately" claim
  without ARL discipline is noise-chasing. **Verdict: win, confidence high.**
  Main risk is baseline contamination (canaries already degraded when baseline set).

## D6 — Weight of the last message (primacy/recency)

### What exists
- **Lost in the Middle (Liu et al.), opened 2026-12-12:** https://arxiv.org/html/2307.03172
  - U-shaped curve: accuracy highest when relevant info is at beginning (primacy) or
    end (recency), degrades in the middle, "even for explicitly long-context models".
  - GPT-3.5-Turbo middle-position multi-doc QA fell below its no-documents score (56.1%).
  - Query-aware contextualisation (query before *and* after documents) fixed synthetic
    key-value retrieval, minimally changed multi-doc QA — repetition helps lookup, not reasoning.
  - Models tested are 2023-era; **size of effect in current free models: NOT CHECKED** —
    that is precisely what the harness canary below measures.
- Later temporal-bias work (search-read 2026-12-12): https://aclanthology.org/2026.eacl-long.355.pdf
  — serial-position profiles persist across transformer and state-space models; middle
  episodes retrieved weakest. (Abstract-level read only.)

### What to build / test
- **Order-swap canary:** same fact set, governing fact placed first vs middle vs last;
  also repeat-fact variant (first+last). Score answer change. Run per model in the
  daily canary set (feeds D5). Made-up facts only.
- **Mitigations to adopt now (cheap):** governing instruction/rule first AND restated
  last; facts as a short numbered block (not buried in chat history); keep the last
  user message from silently overriding the fact block — restate the fact block after
  it in the system/harness layer; prefer fresh short contexts over long multi-turn ones
  for legal answers.
- **Vs chatbot:** the chatbot *is* the biased component; only an external harness can
  measure and counteract it. **Verdict: toolbox** (mitigations are heuristics, effect
  size per model must be measured), confidence high the effect exists.

## D15 — Anonymising documents before they go to an AI

### What exists
1. **Presidio (free, MIT per secondary sources).** Search-read 2026-12-12:
   https://raw.githubusercontent.com/microsoft/presidio/main/docs/anonymizer/index.md and
   https://explainx.ai/blog/microsoft-presidio-pii-detection-anonymization-guide-2026
   - Analyzer (regex/checksum recognisers + spaCy NER by default) + Anonymizer operators:
     replace / redact / mask / hash / encrypt (reversible deanonymise).
   - Explicit warning carried in docs: automated detection, "no guarantee" all PII is
     found; layer other controls. Project reportedly moved microsoft/presidio →
     data-privacy-stack/presidio in 2026. **NOT CHECKED:** official current docs/licence
     firsthand (only raw-GitHub/search reads) — verify before adopting.
2. **BC courts anonymise by initials + publication ban (official examples, search-read
   2026-12-12):** e.g. https://www.bccourts.ca/jdb-txt/sc/19/02/2019BCSC0254cor1.htm —
   parties as A.B./C.D./E.F., ban on identifying information, corrected judgment amended
   to anonymise. Note: initials alone do not stop jigsaw identification from facts
   (dates, places, school) — the ban covers identifying *information*, not just names.
3. **Quality cost of anonymisation (studies, search-read 2026-12-12):**
   - https://preview.aclanthology.org/bulk-corrections-2026-02-26/2023.nodalida-1.2/
     de-identification hurts downstream NLP, impact "relatively low"; random-name
     pseudonymisation beats other strategies on most tasks.
   - https://basebox.ai/en/guides/context-loss-through-anonymization-ai summarising a
     Sept 2026 study (5 models × 11 benchmarks): quality generally drops, retrieval
     tasks worst, reversible placeholders ≫ redaction/generalisation, stronger models
     drop most, telling the model text is pseudonymised did not help. Primary paper
     itself: **NOT CHECKED** (secondary summaries only).

### What to build
- Local-only pipeline: Presidio + custom recognisers (BC court file numbers, initials
  patterns, school/employer names from a user-supplied list) → **reversible role
  placeholders** (`[MOTHER_1]`, `[CHILD_1]`, `[TOWN_1]`, shifted dates preserving
  intervals) → human review screen showing every replacement → only then external AI.
  Keep the mapping on-device; de-anonymise the answer locally.
- Generalise quasi-identifiers (exact birthdate → age band; small town → region) —
  names are the easy part. Add a canary measuring answer-quality drop original vs
  anonymised on made-up cases, per model (feeds D5).
- **Vs chatbot:** sending raw text to a chatbot is the failure mode; a local, reviewable
  scrubber is the control. **Verdict: win, confidence high** (with the no-guarantee caveat:
  human review is part of the design, not optional).

## D17 — Compact phone design for stressed, non-technical users

### What exists
1. **CRT Solution Explorer (free, BC).** Search-read 2026-12-12 via Clicklaw/Legal Aid BC:
   https://www.clicklaw.bc.ca/resources/solution-explorer-small-claims and
   https://info.legalaid.bc.ca/support-workers/legal-research — "asks you simple
   questions" and gives customised information/options; free and anonymous; guided
   path first, application form after. Copy the pattern: triage questions → tailored
   next steps → form, never form-first.
2. **CRT Accessibility Plan 2026 (official).** Search-read 2026-12-12:
   https://civilresolutionbc.ca/wp-content/uploads/CRT-Accessibility-Plan-2026.pdf
   - Plain language at "grade 6-8 reading level"; WCAG review; information sheets,
     flow charts, guided forms, worksheets; phone/mail/video alternatives to web.
3. **Touch targets.** Search-read 2026-12-12:
   https://pressbooks.library.torontomu.ca/iwacc/chapter/2-5-input-modalities-level-aaa/
   WCAG 2.1 AAA target size ≥44×44 CSS px; AA minimum is 24×24 (2.5.8, via
   https://a11y.tech.gov.sg/checklist/wo18). For stressed users on phones, design to
   44px+, generous spacing, no hover, no tiny inline links for critical actions.
   **NOT CHECKED:** Clicklaw/CRT live mobile UX firsthand (no device test this pass).

### What to build
- One question per screen, large tap answers (not free text where a choice works),
  progress indicator, save-and-resume, "I don't know" always available, plain-language
  grade 6–8 with legal term + plain gloss, summary screen the user can screenshot/print,
  phone-number escape hatch on every screen. Dense information belongs in the summary,
  not the question screens — compact ≠ crammed.
- Test with made-up scenarios on a small Android phone, one-handed, interrupted mid-flow.
- **Vs chatbot:** a chat window is the worst interface under stress (blank box, long
  answers, no progress). Guided flow wins on completion, not cleverness.
  **Verdict: toolbox, confidence medium-high** (patterns proven by CRT; our execution untested).

## What we missed (beyond the six points)

1. **Corrected judgments.** BC courts issue corrected versions (see D15 example). Any
   quote/citation store needs version + correction detection, or it will "verify" against
   superseded text. Same for CanLII/A2AJ lag after a correction.
2. **Leave to appeal / appeal pending** is a distinct status from overruled — a case under
   appeal is still law but fragile. D8 triage should surface SCC leave/appeal history
   separately (paid citators' "history" vs "treatment" split — copy that split).
3. **French/English and neutral-citation gaps:** A2AJ inbound graph misses reporter-only
   cites; older BC family cases (the Gordon v. Goertz line) are exactly those. Budget a
   reporter-citation resolver or accept a stated blind spot.
4. **Rules of court transitional provisions** (not just Acts): when SC/PC Family Rules
   amend, which version governs a step already underway? Gazette OICs sometimes say;
   D10 router needs a rules row, not only statute rows. NOT CHECKED this pass.
5. **Canary contamination & judge drift (D5):** if the grader is an LLM, drift may be the
   judge's. Pin judge version/prompt, include human-graded gold items, rotate canary
   surface forms so models cannot memorise the test.
6. **Anonymisation re-identification test (D15):** after scrubbing, run an adversarial
   pass — can a model with web search re-identify the (made-up) person from remaining
   facts? Measure, don't assume. Also: metadata (PDF author, EXIF, file names) leaks
   outside the text pipeline.
7. **Offline / low-connectivity mode (D17):** stressed users may have no data, a shared
   phone, or safety reasons to hide usage — quick-exit button, no-history mode, and
   printable summary matter as much as touch targets. CRT offers phone/mail routes;
   copy that redundancy.
8. **Answer expiry:** every legal answer should carry "law as of <date>, sources checked
   <date>" and expire. D8/D10 machinery makes this cheap; without it, correct answers
   silently rot.
9. **Cost of being wrong is asymmetric:** a missed negative treatment or wrong-era rule
   is worse than "NOT CHECKED". All six designs above favour refusing/labelling over
   guessing — keep that as an explicit global rule, with the refusal rate itself monitored (D5).
