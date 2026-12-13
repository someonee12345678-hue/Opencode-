# TOOLS G3 — 2026-12-08 — Legal rules, legal knowledge formats and BC/Canadian legal sources

Group G3 of Micah's 8 Dec list (issue #253 in bundle B8 / Opencode- #471). Every link below was opened firsthand on **2026-12-12** unless marked could not open. Short quotes are under 15 words. Price, terms and difficulty are never a rejection reason below — they are flagged with a free path or copy-the-idea route.

Judged against: UCLRCDE pipeline (1 understand document, 2 write searches, 3 search A2AJ, 4 keep/drop, 5 exact quotes, 6 answer from quotes, 7 different-company critic; tier certification; costs), APCCS (issues→PRs→logs, phone-runner queue, second-bot review/auto-merge, tier switching/swarm, planned child panel with cost caps), and Micah's local-server / own trainable model plan.

**Limit:** existing `research/tools/` files and PRs #226–#229 were not in the local bundle given for this run, so complements/competes is judged against the pipeline/features named in the issue and against the other links in G3/G4 themes only. That comparison is NOT CHECKED against those PR files.

## Summary

| Link | What it is | Verdict | Where it plugs in |
|---|---|---|---|
| https://github.com/oasis-tcs/legalruleml | OASIS standard/examples for marking up legal norms in XML | toolbox | UCLRCDE steps 1/6/7: structured norm record between quote and answer |
| https://github.com/RinkeHoekstra/lkif-core | OWL ontology library of basic legal concepts (15 modules) | toolbox | Steps 1/4: shared vocabulary for roles, norms, rights, powers |
| https://github.com/Lexpedite/blawx | Visual, open-source Rules-as-Code tool (Blockly + s(CASP) reasoner, explanations) | **win** | Steps 6/7 deterministic rule checks; APCCS policy gates |
| https://www2.gov.bc.ca/assets/gov/law-crime-and-justice/courthouse-services/court-files-records/transcribers-forms-information/sc_bc_electronic_document_formatting_requirements.pdf | BC Supreme Court oral-reasons Word formatting rules for transcribers (Jan 2012) | toolbox | Step 5 parsing expectations; output-format checklist only |
| https://www.canlii.org/en/commentary/doc/2024CanLIIDocs830 | CanLII commentary document — could not open (403) | toolbox (unverified) | Unknown until opened; do not plug in yet |
| https://www.lexisnexis.com/en-us/lawschool/pre-law/how-to-brief-a-case.page | LexisNexis pre-law guide to briefing a case — could not open (domain blocked) | toolbox (unverified) | Steps 1/6: case-brief template idea, written in our own words |
| https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5491908 | 2025 paper introducing A2AJ Canadian Legal Data as open alternative to CanLII | **win** | Step 3 source strategy; costs/tier evidence |
| https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4322881 | Paper using GPT-3 to extract data from Federal Court stay-of-removal dockets | toolbox | Steps 1/4/5 structured extraction method; judicial-analytics caution |
| https://a2aj.ca/projects/ | A2AJ projects: grants, Canadian-law benchmarks, prototype tools | **win** | Step 7 / tier certification: citation-accuracy and legal-reasoning benchmarks; citation verification; redaction idea |
| https://sfu.primo.exlibrisgroup.com/nde/fulldisplay?vid=01SFUL_INST:SFUL_NDE&context=L&tab=Everything&lang=en&docid=alma991030342159603611&searchScope=default_scope | SFU library catalogue record — could not open (403) | loser (unidentified) | No plug-in can be shown until the item is identified |
| https://www.lib.sfu.ca/help/research-assistance/subject/criminology/library-scene-investigation/lexbox | SFU Library criminology/Lexbox page — could not open (Access Denied) | loser (unidentified) | No plug-in can be shown until opened |
| https://databases.lib.sfu.ca/record/61245133040003610 | SFU Library database record: HeinOnline (terms page only) | toolbox | Manual legal research only if Micah has authorised access; never pipeline bulk source |

---

## 1. LegalRuleML — oasis-tcs/legalruleml
- **Link / date read:** https://github.com/oasis-tcs/legalruleml — 2026-12-12.
- **What it is:** Examples repository for the OASIS LegalRuleML standard, extending RuleML "with formal features specific to legal norms" (quote, <15 words). Intended as an intermediate language between textual provisions and logical implementations, neutral between logic formalisms. Use case #1 serialises GDPR articles.
- **Six criteria:** (1) Real job: yes, a norm record (bearer, deontic type, condition, exception, source quote) between steps 5–7 — but no current pipeline step is blocked waiting for XML. (2) Runs/copyable: it is a markup standard + examples, not a runnable engine; the *idea* copies easily into a JSON schema on phone/Actions. (3) Verified: README quote above. (4) Licence: GitHub shows "Other (NOASSERTION)"; README says content is "freely available for all to use" subject to OASIS policies — flag: check LICENSE.md/OASIS IPR before copying example files; borrowing the concept is the free path. (5) Stability: 56 stars, 5 forks, 39 commits, 0 releases, created 2018; last-commit date NOT CHECKED (not shown in fetch). Standards-example repo, not alpha software. (6) Adds: a principled norm structure we do not have.
- **Verdict: toolbox.** Confidence: medium-high. Plug in later as the field list for a plain-JSON norm record; do not adopt the full XML schema now.
- **Complements/competes:** Complements Blawx (representation vs execution) and LKIF (norms vs concepts); competes with both if all three were adopted — pick one executable layer (Blawx/s(CASP)) and borrow fields from the others.

## 2. LKIF Core — RinkeHoekstra/lkif-core
- **Link / date read:** https://github.com/RinkeHoekstra/lkif-core — 2026-12-12.
- **What it is:** "The LKIF Core Ontology of Basic Legal Concepts" — 15 OWL/Turtle modules: top, place, mereology, time, process, role, action, expression, legal-action, legal-role, norm, modification, rules/argumentation. Quote: "a library of ontologies relevant for the legal domain".
- **Six criteria:** (1) Real job: vocabulary for step 1 (who/what role/norm) and step 4 (keep/drop by concept), not an engine. (2) Runs/copyable: static .owl/.ttl files; importing OWL reasoning is heavy for phone, but copying term names/definitions into our own schema is free and light. (3) Verified: README quote above. (4) Licence: README release note says "Updated License to CC BY 4.0" (note dated 20260223 as shown — a future-looking date in the repo, recorded as shown, NOT CHECKED further); attribution required if terms are copied. (5) Stability: 183 stars, 49 forks, 95 commits, 0 GitHub releases; ontology versions are old (v1.1, 2008) with a recent licence/Turtle refresh — mature-but-dormant, not alpha. (6) Adds: tested distinctions (right vs power, role vs person, norm as qualification) we would otherwise invent badly.
- **Verdict: toolbox.** Confidence: high on what it is, medium on usefulness. Borrow a short term list; do not import the ontology stack.
- **Complements/competes:** Complements LegalRuleML/Blawx as the concept dictionary; competes with LegalRuleML as "the" formalisation — use LKIF for words, Blawx for executable rules.

## 3. Blawx — Lexpedite/blawx
- **Link / date read:** https://github.com/Lexpedite/blawx — 2026-12-12.
- **What it is:** "A user-friendly web-based tool for Rules as Code" — Blockly visual editor, Django server with REST API, SWI-Prolog/s(CASP) reasoner that answers questions and explains answers, hypothetical reasoning, scenario explorer. Quote: "encoding, testing and using rules".
- **Six criteria:** (1) Real job: yes — deterministic checks the LLM pipeline cannot be trusted with alone: eligibility, deadlines, threshold tests at steps 6/7, and APCCS policy gates (e.g. cost caps, merge conditions) expressed as inspectable rules. (2) Runs/copyable: Docker image (`docker run lexpedite/blawx`) or hosted demo at dev.blawx.com; a full Django+Prolog stack is a free-server/Actions job, not phone-native — free path is the demo for learning, Docker on a free server for use, or copy the block→logic + explanation idea into a small s(CASP)/Prolog checker. (3) Verified: README quotes above. (4) Licence: MIT — use and borrowing both allowed. (5) Stability: 162 stars, 20 forks, 1,134 commits, 85 releases; README itself says "not production-quality software", educational/experimental — flag as alpha-grade for production, fine for a checker whose output is reviewed. Last-commit date NOT CHECKED. (6) Adds: explainable, hypothetical rule reasoning — nothing else in the pipeline does this.
- **Verdict: win.** Confidence: high. Plug in as a sidecar rule-checker at step 7 (critic alongside the different-company LLM critic) for a small set of BC family-law rules first; keep the LLM for search/quotes.
- **Complements/competes:** Complements A2AJ search and the quote pipeline; competes with LegalRuleML/LKIF only as the formalisation choice — Blawx is the executable one. Also complements G4 neuro-symbolic tools: plain symbolic first, neural-symbolic only if Blawx-style rules prove insufficient.

## 4. BC Supreme Court electronic document formatting requirements (PDF)
- **Link / date read:** https://www2.gov.bc.ca/assets/gov/law-crime-and-justice/courthouse-services/court-files-records/transcribers-forms-information/sc_bc_electronic_document_formatting_requirements.pdf — 2026-12-12.
- **What it is:** Jan 2012 self-training document for transcribers/court reporters preparing BC Supreme Court oral reasons in Word 2007/2010: Arial 12, mixed case headings, automatic level-one paragraph numbering "[1], [2]…", quote styles, citation formatting appendix. Quote: "Level one automatic paragraph numbering is not optional".
- **Six criteria:** (1) Real job: narrow — explains why BC reasons look the way they do (numbered paragraphs), which helps step 5 quote extraction (cite by paragraph number) and any court-facing output formatting. It is not a research source. (2) Runs/copyable: a PDF checklist; copy the conventions, no software needed. (3) Verified: quote above; official gov.bc.ca host. (4) Licence: NOT CHECKED in the document; it is a government training PDF — use the facts/conventions, do not republish the document. (5) Stability: dated January 2012, Word 2007/2010 era — flag as old; current requirements NOT CHECKED. (6) Adds: small, concrete parsing/formatting expectations.
- **Verdict: toolbox** (narrow). Confidence: high on content, low-medium on current applicability. Free path: re-check the current BC court formatting page before relying on any detail.
- **Complements/competes:** Complements step 5 quote anchoring; competes with nothing.

## 5. CanLII commentary doc 2024CanLIIDocs830
- **Link / date read:** https://www.canlii.org/en/commentary/doc/2024CanLIIDocs830 — attempted 2026-12-12.
- **Could not open (403 access denied).** Title, author and content NOT CHECKED; no facts guessed. From the URL alone it is a 2024 CanLII commentary document.
- **Six criteria:** all NOT CHECKED except (2) free path: open it in Micah's signed-in browser, or find the same commentary via A2AJ/public sources, then re-judge. CanLII bulk/programmatic restrictions are documented in item 7 below, so even if useful it is a read-and-cite source, not a pipeline feed — flag, not a rejection.
- **Verdict: toolbox (unverified).** Confidence: low. Do not plug in until opened and identified.
- **Complements/competes:** Unknown until opened; potentially complements A2AJ as commentary vs primary data.

## 6. LexisNexis — How to brief a case
- **Link / date read:** https://www.lexisnexis.com/en-us/lawschool/pre-law/how-to-brief-a-case.page — attempted 2026-12-12.
- **Could not open (domain blocked by fetch policy).** Content NOT CHECKED; no facts guessed. From the URL/title alone it is a pre-law guide to briefing a case.
- **Six criteria:** (1) Plausible job at theme level only: a fixed case-brief structure for steps 1/6. (2) Copyable: write our own brief template (facts / issue / rule / reasoning / outcome fields) — free path, no Lexis account needed. (3) Verified: NOT CHECKED. (4) Licence: NOT CHECKED; do not copy their text. (5) Stability: NOT CHECKED. (6) Adds: possibly a checklist; our pipeline may already cover it — NOT CHECKED against research/tools.
- **Verdict: toolbox (unverified).** Confidence: low.
- **Complements/competes:** Complements LKIF vocabulary if turned into a template; competes with nothing.

## 7. SSRN 5491908 — Introducing A2AJ's Canadian Legal Data
- **Link / date read:** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5491908 — 2026-12-12. Wallace & Rehaag, written 15 Sep 2025, 28 pages.
- **What it is:** Introduces A2AJ Canadian Legal Data as an open-source alternative to CanLII, arguing CanLII "restricts bulk and programmatic access" (quote) and that A2AJ provides "over 116,000 court decisions and 5,000 statutes" via APIs, ML datasets and AI integration protocols.
- **Six criteria:** (1) Real job: directly validates step 3's source choice and gives citable numbers for costs/tier work. (2) Runs/copyable: paper is evidence; the underlying A2AJ data/API is the usable part (already in pipeline). (3) Verified: abstract quotes above. (4) Licence: paper access terms NOT CHECKED beyond the public abstract; A2AJ data terms are a separate check already tracked in the legal-source API watch. (5) Stability: Sep 2025, recent; counts will age — flag date when citing. (6) Adds: authoritative framing + scale numbers we did not have in one place.
- **Verdict: win** (as evidence/strategy, not new software). Confidence: high. Plug into step 3 documentation and any CanLII-vs-A2AJ decision.
- **Complements/competes:** Complements the existing A2AJ step; competes with CanLII as the bulk source (and explains why CanLII item 5 cannot be a feed).

## 8. SSRN 4322881 — Luck of the Draw III (AI extraction from Federal Court dockets)
- **Link / date read:** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4322881 — 2026-12-12. Rehaag, written 11 Jan 2023, revised 24 Dec 2024, 54 pages.
- **What it is:** Uses GPT-3 to extract structured data from thousands of Federal Court stay-of-removal dockets, finds wide variation in grant rates by justice, and shares code + dataset with non-commercial researchers. Quote: "extract data from online Federal Court dockets".
- **Six criteria:** (1) Real job: method template for steps 1/4/5 (LLM extraction into structured fields over many decisions) and a caution for any judge/outcome analytics. Subject matter (immigration stays) is not BC family law. (2) Runs/copyable: copy the extraction-schema + validation idea with free models; GPT-3 itself is dated/paid — flag, free path is a current free-tier model with the same schema discipline. (3) Verified: abstract quote above. (4) Licence: code/dataset for "non-commercial researchers" per abstract; exact licence NOT CHECKED. (5) Stability: published (Queen's LJ 2024); method is 2023-era. (6) Adds: a worked Canadian example of LLM extraction at scale with shared artefacts.
- **Verdict: toolbox.** Confidence: medium-high. Borrow the extraction/validation pattern; do not import the dataset for family-law use.
- **Complements/competes:** Complements A2AJ data (item 7/9) as an analysis method; competes with hand-coded extraction.

## 9. A2AJ Projects page
- **Link / date read:** https://a2aj.ca/projects/ — 2026-12-12.
- **What it is:** Three strands: $10,000 grants for Canadian law/graduate students (applications currently closed); benchmarks for AI on Canadian law — legal reasoning, citation accuracy ("Does the model cite real cases correctly?"), Canadian-vs-US context, A2AJBench-Ontario to come; prototype tools with clinics/journals — IRB documentation search, privacy-preserving redaction, citation verification, tenant-advocacy analytics.
- **Six criteria:** (1) Real job: citation-accuracy/legal-reasoning benchmarks plug straight into step 7 and tier certification; citation verification and redaction are direct feature ideas for steps 5–7 and document intake. (2) Runs/copyable: benchmark *ideas* and any public datasets are copyable on Actions/free server; the grants are students-only and closed — flag, free path is using the public benchmarks/tools, not the grant. (3) Verified: page quotes above. (4) Licence: NOT CHECKED on this page for datasets/tools; check per artefact before reuse. (5) Stability: live project page, benchmarks partly forthcoming ("to come") — flag. (6) Adds: Canadian-specific evaluation we do not have; generic LLM benchmarks do not test CanLII-style citation reality.
- **Verdict: win.** Confidence: high. Plug citation-accuracy checks into step 7/tier certification first.
- **Complements/competes:** Complements item 7 (same programme, data + evaluation) and the different-company critic; competes with generic benchmark suites for tier decisions — prefer the Canadian one.

## 10. SFU Primo catalogue record (alma991030342159603611)
- **Link / date read:** https://sfu.primo.exlibrisgroup.com/nde/fulldisplay?vid=01SFUL_INST:SFUL_NDE&context=L&tab=Everything&lang=en&docid=alma991030342159603611&searchScope=default_scope — attempted 2026-12-12.
- **Could not open (403 access denied).** The item itself is unidentified; no facts guessed.
- **Six criteria:** all NOT CHECKED. Free path: Micah opens it in his browser and shares the title, or the title is searched in a public catalogue, then re-judge.
- **Verdict: loser (unidentified)** — not because of price/terms, but because no job, plug-in or added value can be shown for an unidentified record. Confidence: low; revisit immediately if identified.
- **Complements/competes:** Unknown.

## 11. SFU Library — criminology / Lexbox page
- **Link / date read:** https://www.lib.sfu.ca/help/research-assistance/subject/criminology/library-scene-investigation/lexbox — attempted 2026-12-12.
- **Could not open (Access Denied page).** Content NOT CHECKED; from the URL alone it sits under criminology research assistance and mentions "lexbox". No facts guessed.
- **Six criteria:** all NOT CHECKED. Free path: Micah opens it directly, or the Lexbox concept is identified from a public page, then re-judge. Criminology framing suggests weak fit for BC family law, but that is theme-level only.
- **Verdict: loser (unidentified).** Confidence: low.
- **Complements/competes:** Unknown.

## 12. SFU Library database record — HeinOnline
- **Link / date read:** https://databases.lib.sfu.ca/record/61245133040003610 — 2026-12-12.
- **What it is:** SFU's record for the HeinOnline database; the fetched page shows only library terms: access restricted to "Authorized Users", and systematic downloading/distributing substantial portions may cost the whole SFU community access. Quote: "restrict access to Authorized Users".
- **Six criteria:** (1) Real job: manual legal-journal research only; no pipeline step can use it as a feed. (2) Runs/copyable: not runnable by us; free path is A2AJ/CanLII public sources for pipeline data and HeinOnline only for human reading if Micah has authorised access (NOT CHECKED whether he does). (3) Verified: terms quote above. (4) Licence/terms: restrictive for bulk use — flagged, not a rejection reason; the manual-use path remains. (5) Stability: established library database; record details beyond terms NOT CHECKED. (6) Adds: law-journal depth A2AJ may not carry.
- **Verdict: toolbox** (manual research only). Confidence: medium.
- **Complements/competes:** Complements A2AJ for commentary/journals; competes with CanLII commentary (item 5) as a reading source.

---

## Bottom line for G3
Wins: **Blawx** (executable, explainable rules for steps 6/7 + APCCS gates), **A2AJ paper + projects** (step 3 source strategy and step 7/tier citation benchmarks). Toolbox concepts to keep: LegalRuleML norm-record fields, LKIF term list, BC paragraph-numbering conventions, LLM-extraction pattern from Luck of the Draw III, own-words case-brief template. Unidentified/blocked and needing Micah's browser or a title: CanLII docs830, SFU Primo record, SFU Lexbox page.
