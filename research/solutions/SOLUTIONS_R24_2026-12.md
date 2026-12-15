# R24 — Instant answers on a weak phone + compact screens
## UCLRCDE (BC family-law research engine) — product / interface only
- Bundle: Opencode- issue #462, bundle B3, item 3 (old #421)
- Requirement: R24
- Date checked: 2026-12-12
- Scope: interface and product behaviour only. No case content.
- Hard rule carried through: legal content is never sent to DeepSeek-served models. Nothing below changes that routing rule.
- Method: every cited link below was opened firsthand on 2026-12-12 via browser.search + browser.open.
- Where a fact could not be opened or verified, it is marked NOT CHECKED with the reason. Nothing is invented.
- Paid / licence flags are stated where they apply. Price is flagged, never used alone as a rejection reason.
- Verdicts are win / toolbox / loser against a plain chatbot (a single chat box that waits, then dumps a long answer), with a confidence level.


## 0. Answer in one page
A plain chatbot loses on a weak phone for three separate reasons, and each has a separate fix. Do not merge them into "make it fast".

1. **Nothing happens, then everything happens.** Fix: sources first, then a short answer streamed in pieces, with a Stop button. The user reads within about a second instead of staring at a spinner, and can stop a wrong answer.
2. **The phone and the network are weak.** Fix: offline-first PWA shell + cached sources and past answers on the device, text before rich media, queued questions when offline. Repeat visits should not need the network at all to show
something useful.
3. **The answer does not fit the screen or the reader.** Fix: short plain-language answer first, citations as large tappable chips that open one source at a time, detail behind "Show more", one question at a time when facts are needed.
Compact must never mean small tap targets or tiny text.

The access-to-justice evidence points the same way: people abandon long pathways, cannot find information, and do not know what they will get at the end. A fast first screen that shows sources, a short answer, and what happens next beats a
complete answer that arrives late and reads like a judgment.

### The three picks (detail in §5)
- **Pick 1 — Sources-first streaming answer (D13).** Win.
- **Pick 2 — Offline-first PWA shell + on-device cache (D13).** Win.
- **Pick 3 — Compact citation cards + one-question-at-a-time guided mode (D17).** Win, borrowing the Docassemble / MyLawBC pathway pattern without adopting either wholesale.

Map note: the brief ties these picks to map items D13 and D17. The definitions of D13 / D17 were not in the brief given to this worker, so their exact wording is NOT CHECKED here; the tie is recorded as instructed and should be confirmed
against the map before the picks are entered as closing those items.


## 1. Fast-feeling AI apps on low-end Android
### 1.1 Measure the wait the user feels, not total time
Two numbers govern the feel of an AI answer:

- **Time to first token (TTFT):** send → first piece of answer. This is what the user feels as "is anything happening?".
- **Output speed:** tokens per second after that. Total time ≈ TTFT + output tokens ÷ output speed.

Source, opened 2026-12-12: https://kadhar.dev/blog/streaming-latency-ux (published 2026-12-07 on that page).

Consequences that page states, and that hold for UCLRCDE:

- A long answer from a slow model is slow mostly because it is long. Halving output length often saves more time than any infrastructure change.
- Classic response-time limits: about 0.1 s feels instant, about 1 s keeps a train of thought, past about 10 s people lose focus. A four-second blank wait sits in the worst zone.
- Illustrative example on that page: first token at 0.9 s, 60 tokens/s, about 109 tokens — streamed, the user reads at
0.9 s and finishes at 2.7 s; unstreamed, nothing shows for the full 2.7 s. Same total, very different feel. Those speeds are labelled illustrative on the page, not a promise for any provider. Treat them as a shape, not a spec.

**Budget to adopt (our proposal, not a quoted standard):** first visible source or first words within 1 s at p95 on a low-end Android over a throttled connection; log TTFT, total time, and output tokens per request, and judge p95, not the
average. The page above recommends exactly that measurement habit: log TTFT / total / output tokens, look at p95, measure in the browser where text actually appears, set a budget such as first words within a second for chat.

Verdict vs plain chatbot: **win, high confidence.** Streaming is the single biggest perceived-speed change and costs no model quality. A plain chatbot that buffers the whole answer cannot match it at any model speed.

Blocker: a proxy, compression layer, or serverless setting that buffers chunks quietly turns streaming back into waiting (same source). Solution: test end-to-end with timestamps in the browser, not only on the server; fail the build if the
first chunk is held. Also give a Stop button that aborts the upstream call — the user stops a wrong answer early and the system stops paying for tokens.

### 1.2 Sources first, answer second
For a legal research engine, the first thing on screen should not be model prose. It should be the retrieved sources: title, court / legislature, date, and a one-line "why this matches". Retrieval results are known before generation
finishes, so they can render while the answer streams.

Why this wins on a weak phone:

- It fills the TTFT gap with useful, checkable content instead of a spinner or skeleton shimmer.
- It lets the user judge relevance and stop / rephrase early.
- It makes the citation promise visible before any claim is made, which a plain chatbot does not do.
- Text is small and compresses well, so sources-first is also the cheapest thing to send first (see §1.4).

Design rule: stream in three labelled stages — "Searching…", "Found N sources", then the short answer. The streaming source above makes the same point for agents: show steps ("Searching…", "Reading 3 documents…") instead of a spinner,
announce politely to screen readers in sentences rather than per token, do not fight the user's scroll, render partial markdown safely, and keep a partial answer with Continue / Retry if the stream fails halfway.

Verdict: **win, high confidence** for trust and perceived speed. Risk: showing sources that the final answer does not use. Solution: only show sources passed to the answer step, and mark any source not cited in the final answer as "found,
not used" rather than silently dropping it.

### 1.3 Page-level budgets: Core Web Vitals
web.dev, opened 2026-12-12: https://web.dev/articles/vitals?hl=en&%3Bauthuser=4&authuser=4 (published 2020-05-04, last updated 2024-10-31 on that page).

Good thresholds, at the 75th percentile of page loads, segmented mobile vs desktop:

- Largest Contentful Paint (LCP) ≤ 2.5 s — loading.
- Interaction to Next Paint (INP) ≤ 200 ms — interactivity.
- Cumulative Layout Shift (CLS) ≤ 0.1 — visual stability.

For UCLRCDE these translate directly:

- LCP element should be the question box + first source card, not a hero image or logo. No image should be the largest element on the answer screen.
- INP ≤ 200 ms means tapping Stop, a citation chip, or "Show more" must paint a response immediately, even while streaming. Long main-thread work (parsing a huge answer, re-rendering the whole list per token) breaks this. Solution: append
text in batches, keep the answer list virtualised or short, and never re-render sources per token.
- CLS ≤ 0.1 means streamed text and late source cards must not shove what the user is reading. Reserve space, append below the fold line where possible, and do not auto-scroll a user who has scrolled up.

Verdict: **win as a measurement frame, high confidence.** These are field metrics; lab scores alone do not prove a weak phone in BC will feel fast. NOT CHECKED: any current UCLRCDE field data — none was in the brief, so no claim is made
about present performance.

### 1.4 Offline-first PWA: shell, cache, queue
Android "Connectivity for billions", opened 2026-12-12: https://developer.android.com/docs/quality-guidelines/build-for-billions/connectivity?authuser=7 (last updated 2023-05-09 UTC on that page).

Guidance taken from that page:

- Over half of users worldwide will experience an app over a 2G connection (page's claim, dated 2023; treat as direction, not a current BC statistic — BC-specific share NOT CHECKED).
- Make the app usable offline: store data locally, cache data, queue outbound requests for when connectivity returns.
- Display locally cached data before making subsequent requests, so the app works offline or on a slow network.
- Offline-first deduplication: fetch from local storage first, then network, then cache for future retrieval.
- Prioritise bandwidth: sequence requests so text is fetched before rich media; present visible, relevant information immediately rather than making users wait for the rest.
- Adapt to network quality and Data Saver; on slower connections download lower-resolution media or none, with placeholders where media is absent.

PWA service-worker performance, opened 2026-12-12: https://progressivewebapps.com/performance/

Points used here (that page attributes the worker start-up figures to web.dev):

- A service worker speeds repeat visits from Cache Storage and does nothing for a first visit. First visits still count in the 75th percentile, so the first load must be light.
- Starting a stopped worker costs about 50 ms on desktop, about 250 ms on mobile, over 500 ms in extreme cases; Chromium stops idle workers after about 30 s, so most launches start cold. Mitigations named there include navigation preload,
keeping top-level worker code minimal, registering after load, and precaching only what is needed.
- Cache-first navigations only help LCP if the cached HTML contains the content; an empty app shell gives fast paint but risky LCP.

**UCLRCDE shape that follows:**

1. Precache a tiny shell: question box, answer layout, citation card styles, offline message. Nothing else.
2. Cache-first for fingerprinted static assets.
3. Stale-while-revalidate for source metadata and past answers the user has already seen, with the date shown.
4. Network-first with a short timeout for a new question, falling back to cached sources and a queued question.
5. IndexedDB for past questions, sources, and answers on the device, so re-opening yesterday's research is instant and works in a courthouse basement with no signal.
6. Queue: a question asked offline is saved, labelled "waiting for connection", and sent when connectivity returns. Never silently drop it.
7. Freshness honesty: every cached answer shows when it was produced and which sources it used. Stale law presented as current is worse than no answer. Cached content must carry its date on screen, not in a tooltip.

Blocker: cache can serve stale code against a new API, and a bad precache makes a bad deploy stickier (Workbox analysis, §5). Solution: versioned caches, delete old caches on activate, show an "update ready — tap to reload" prompt instead
of force-reloading mid-answer, and test the update path, not only the install path.

Blocker: browser storage can be evicted under pressure. Solution: request persistent storage where available, keep the on-device set small (text only, no PDFs by default), and treat the cache as a speed layer, never the only copy of
anything the user needs. Export / save must remain easy.

Verdict vs plain chatbot: **win, high confidence** for repeat use and weak connectivity; **toolbox** for first-ever visit, where it adds install cost and must be kept tiny to not hurt.

### 1.5 Small on-device first answer — useful, with limits
Gemini Nano / AICore, opened 2026-12-12: https://developer.android.com/ai/gemini-nano

What that page establishes:

- Gemini Nano runs in Android's AICore system service, leverages device hardware for low inference latency, and needs no network connection or cloud send.
- On-device execution removes network latency, keeps data on the device, enables offline function, and reduces inference cost; inference speed still depends on device hardware.
- AICore manages model distribution and updates, so the app does not download or update a large model itself.
- Hybrid inference is the documented pattern when on-device limits bite: token limits, hardware limits, and capability boundaries mean falling back to a cloud model for complex queries or unsupported devices.

**Fit for UCLRCDE — narrow, and that is fine:**

- Good on-device jobs: rephrasing the user's question into search terms, classifying topic (parenting / support / property / procedure), summarising sources already on the device, plain-language rewrite of an answer already produced,
offline "what did I ask before" search.
- Bad on-device job: being the legal answerer of record on a weak phone. A small model on low-end hardware is exactly where capability boundaries and token limits bite, and a confident wrong first answer is worse than a slower sourced one.
Legal content routing rules still apply in full; on-device does not create an exception.
- Availability: NOT CHECKED which low-end devices in the target audience actually expose AICore / Gemini Nano. The page describes supported-device lists elsewhere; this worker did not open a device list, so no coverage claim is made. Design
must assume absence and degrade to cached sources + queued question.

Verdict: **toolbox, medium confidence.** Adopt as an optional accelerator behind a capability check, never as a dependency. Blocker: two answer paths can disagree. Solution: label on-device output plainly ("quick on-device summary — full
sourced answer below / when online") and never let it overwrite the sourced answer.

### 1.6 Caching beyond the device
- Prompt-prefix caching: a long stable system prompt or document set processed before the first token can be cached so repeat requests skip most of that work, lowering TTFT and cost (streaming source, §1.1). Keep the stable prefix stable;
put the user's question last.
- Answer caching: identical or near-identical public questions ("how is child support calculated in BC") can serve a dated, sourced cached answer instantly, then refresh in the background. Personal or case-specific questions must never be
shared-cache hits. That boundary is a product rule, not a performance tweak.
- Smaller model routing: route easy requests (classification, rephrasing) to the smallest model that is good enough and keep the large model for the hard answer (same source). Subject always to the legal-content routing rule above.

Verdict: **win, medium-high confidence**, provided the personal / public cache boundary is enforced and tested.


## 2. Compact patterns for long answers with citations
### 2.1 The hard floors: WCAG + Android
Mobile accessibility summary, opened 2026-12-12: https://www.fernandoux.com/en/wiki/techniques/mobile-accessibility/ That page states there is no separate mobile standard; WCAG 2.2 is the reference. Numbers used here:

- WCAG 2.5.8 Target Size (Minimum), AA: 24 × 24 CSS px, with spacing / inline-link and other exceptions.
- WCAG 2.5.5 Target Size (Enhanced), AAA: 44 × 44 CSS px.
- Android guidance: at least 48 × 48 dp, 8 dp or more between targets; touch area may extend past the drawn element via padding.
- WCAG 1.4.10 Reflow, AA: no loss of information or functionality and no two-dimensional scrolling at 320 CSS px wide (1280 px at 400% zoom). Single column.
- WCAG 1.4.4 Resize Text, AA: text enlarged to 200% without loss of content or functionality.
- WCAG 1.3.4 Orientation, AA: do not lock orientation unless essential.
- WCAG 2.5.7 Dragging Movements, AA and 2.5.1 Pointer Gestures, A: dragging / multipoint gestures need a single-pointer alternative.

Android accessibility, opened 2026-12-12: https://developer.android.com/guide/topics/ui/accessibility/apps.html

- Touch target at least 48dp × 48dp; larger is better.
- Contrast: at least 4.5:1 for text smaller than 18sp (or bold smaller than 14sp); at least 3:1 for other text.
- Every UI element needs a purpose description; repeated items in a list need unique descriptions (relevant to a list of citation cards — "Source 3" alone is not enough; include the case / statute name).

**What this forbids in a "compact" design:**

- Tiny superscript citation numbers as the only tap target. Inline [1] [2] links inside a sentence fall under an exception, but on a phone they are still hard to tap and easy to mis-tap. Compact must be achieved by layering content, not by
shrinking targets.
- Two-column answer + sources side by side on a phone. At 320 CSS px it must stack; design the stack first.
- Fixed bottom bars that hide focused content or eat the reading area at large text sizes. At small viewports, fixed bars should become static (mobile page, above).
- Swipe-only navigation between sources. Buttons required.
- Grey small-print citations. Contrast floors apply to citation text too; "secondary" does not mean unreadable.

### 2.2 The pattern that fits: answer card stack
Proposed compact structure, top to bottom, single column:

1. **Short answer first.** Two to four plain sentences. This is also the latency fix: ask for less output first, detail on demand (§1.1). Label it "Short answer".
2. **What this depends on.** One short list: the facts or choices that would change the answer. This is where a plain chatbot hides uncertainty in prose; here it is a visible, tappable list that can start guided mode (§2.4).
3. **Sources.** One card per source, full-width, at least 48dp tall tap area, showing: name, court / source, date, one-line relevance, and "used in answer" or "found, not used". Tap opens that one source in place (accordion) — quoted
passage, then link out. Never open five sources at once on a small screen.
4. **Detail.** "Show full reasoning" expands the long answer in place. Collapsed by default on phones; the user who wants depth is one tap away, the user who does not is not buried.
5. **Next steps.** Concrete actions with dates where known, plus where to get human help. Access-to-justice evidence (§3) says next steps and confidence are the outcome users actually report valuing.
6. **Limits line.** What was not checked, what date the law is stated as of, and "general information, not legal advice" in plain words — visible, not footer small print.

Citation mechanics:

- In the short answer, cite with a named chip, e.g. [Family Law Act s.37] as a pill with a real tap area, not a bare superscript. Chips wrap to the next line; they never shrink below the target floor.
- Tapping a chip scrolls to and opens that source card, with a clear "Back to answer" control. Losing your place in a long answer is a known mobile failure; the back control is part of the pattern, not polish.
- Screen readers: announce "Answer ready" and summarise, do not read every streamed token (§1.2). Each chip's accessible name includes the source name, not "link 3".
- Print / save view: expand all source cards, full citations, dates. Compact is a screen pattern; the saved record must be complete. This also serves users who read on paper or share with a helper.

Verdict vs plain chatbot: **win, high confidence.** A wall of prose with footnote numbers is the loser pattern on a compact screen; layering is how long, cited answers fit.

Blocker: layering can hide the caveat that matters. Solution: the short answer must carry its main caveat in the short answer itself, and "What this depends on" sits above the fold of the detail, never inside collapsed text.

### 2.3 Plain language for self-represented litigants
BC Provincial Court plain-language page (PDF print view), opened 2026-12-12: https://provincialcourt.bc.ca/print/pdf/node/1154 (first published 2017, updated and republished; page shows a 2025-10-29 eNews origin).

Evidence and guidance used here:

- Citing the Government of Canada's 2024 International Adult Literacy Survey: almost half of Canadians have difficulties with printed material or can only deal with material that is simple and clearly laid out.
- A 2013 National Self-Represented Litigants Project study found litigants found court forms too complex, even trained people had problems, and court guides used jargon and were hard to understand.
- BC's 2021 Provincial Court Family Rules changes used simpler language and shorter, clearer forms, built with a user-centred process; the Court's 2024 website uses plain language and clear headings.
- Writing tips on that page: sentences 15–25 words, actor first (who does what to whom, then when / where), cut extra words, avoid passive and double negatives, state the principle then the exceptions, use titles and lists to break up
information.
- Reading difficulty is situational: stress, fatigue, fear, vision, hearing, cognition, low English literacy, and not knowing legal concepts all count, and may be invisible.

**Product rules that follow:**

- Short answer at plain-language level, legal terms defined in place the first time ("parenting time — the time a child spends with each parent"), never defined only in a glossary three taps away.
- Headings as questions the user would ask ("What happens next?", "What could change this?"), not system labels.
- One idea per line in lists; dates and deadlines in full ("Friday, 9 January 2026"), never only relative ("in 14 days") — and weekday claims must be computed, not guessed.
- Numbers shown with their working in detail view, result first in short view. A support figure without its inputs is not checkable and will not be trusted.
- Tone: neutral, calm, no alarm styling for ordinary steps. Family-law readers are often under stress; the interface should lower, not raise, the temperature.

NOT CHECKED: a specific target reading-grade for UCLRCDE. No grade target was in the brief and none is invented here. Solution: pick one, then test short answers against it automatically and with real readers; report both.

Verdict: **win, high confidence.** Plain language is not dumbing down; on the evidence above it is the difference between information existing and information being usable.

### 2.4 One question at a time (guided mode)
When the answer depends on facts, a long form on a phone fails the same way a long answer does. The proven pattern is one question per screen, plain wording, progress shown, back always available, save and resume. Evidence in §3.2 and §3.3.
In UCLRCDE this is a mode entered from "What this depends on", not a gate in front of search: let people ask first, then offer "Answer 4 quick questions to narrow this down". Gating search behind an interview would repeat the MyLawBC
failure where the user's issue was not listed and they never started (§3.2).


## 3. Access-to-justice examples: what users found hard
### 3.1 Clicklaw (BC)
Clicklaw legal resources page, opened 2026-12-12: https://www.clicklaw.bc.ca/resources?f[0]=subtopics:64&topics=88&page=4

What the opened page shows: a curated directory of BC legal resources from named providers (e.g. National Self-Represented Litigants Project primers, Government of BC pages), each with a short description and a "Last reviewed" date (March
2024 on the items shown). Items include reading case reports, settlement, courtroom coping, disability accommodation, and filing documents.

What this teaches UCLRCDE:

- Curation + named provider + review date is a trust pattern worth copying on every source card.
- A directory answers "where is the reliable thing?" but not "what does it mean for my situation?". That gap is UCLRCDE's job; do not rebuild a directory and call it an answer engine.
- Review dates age. March 2024 items shown in December 2026 are a warning: show the date, and re-check or retire stale entries visibly.

NOT CHECKED: Clicklaw user-testing or satisfaction data. No evaluation of Clicklaw usability was opened in this pass, so no claim is made about what Clicklaw users found hard. That evidence gap should be filled before citing Clicklaw as a
usability model, as opposed to a curation model, which the opened page does support.

Verdict: **toolbox, medium confidence** — copy curation, provider naming, and review dates; do not copy directory-only navigation as the main experience.

### 3.2 MyLawBC guided pathways (BC) — the hard evidence
MyLawBC evaluation (Malatest for Legal Services Society, March 2019; evaluation period Sep 2017–Jan 2019), opened 2026-12-12: https://legalaid.bc.ca/sites/default/files/2019-06/MyLawBCevaluationReport2019_0.pdf

Methods on the opened pages: pop-up survey n=1,823; user feedback survey n=397; stakeholder interviews n=18; pathway-user interviews n=10; analytics Oct 2017–Jan 2019.

Findings used here, all from the executive summary:

- About 90% of visitors each month were new; 74% of those with a legal issue were at the beginning stages. Design for first-time, early-stage users, not power users.
- Most popular pathways: "Divorce, Separation, and Family Matters". Cumulative completion rates 21% to 50%. Even the best pathway lost at least half its starters.
- Common reasons for not completing: information hard to find, pathway not relevant to the user's issue, pathway taking too long.
- Common reasons for not starting: issue not listed (28% of pathway non-users said their issue was not listed), or choosing a publication instead. 23% of non-completers said pathway information was not relevant to their situation.
- Only 55% said information was easy to find; 66% said the site overall was easy to use. Over 80% found pathway questions easy to understand and answer, but only 72% found it easy to understand what they would get at the end of the pathway.
- Value reported: information useful 73%, action plan useful 70%, end materials useful 74%; 71% took at least some recommended next steps. Pathway users reported improved understanding more than non-users (75% vs 58%).
- Limits: stakeholders said tools fit limited, narrow circumstances; complex issues need more help. Site served almost exclusively English speakers (over 90% first-language English; 97% English-language browser). Half of respondents had
personal income $35,000 or less; nearly two-thirds had postsecondary education — so even a highly educated, low-income audience struggled with finding and finishing. Weak-phone, low-literacy users will struggle more, not less.
- Recommendations included: resources opening in new tabs, easy back buttons, translation into common BC languages, more / more complex pathways.

**Direct translations to UCLRCDE:**

1. Show the payoff before the effort. "You will get: short answer, sources, next steps" on the first screen. The 72% figure is the warning: unclear payoff kills completion even when questions are easy.
2. Never require the issue to be listed. Free-text question first; pathways / guided mode second. "Not listed" must be impossible as a dead end.
3. Budget length visibly. "4 questions, about 1 minute" and a progress indicator; allow skip and partial answers. "Taking too long" is a top abandonment reason.
4. Relevance check early. After 1–2 questions, show what the system thinks the issue is and let the user correct it, instead of discovering irrelevance at the end.
5. Back button everywhere, resources that do not lose the user's place (§2.2 chip → source card → back).
6. Language: English-only is a known reach failure in BC. Translation is a roadmap item with evidence behind it, not a nice-to-have. NOT CHECKED: current MyLawBC language coverage in 2026; the evaluation is 2019 and must not be quoted as
current state.
7. Complex cases: say so plainly and route to human help early, rather than forcing a narrow pathway to pretend it fits. Stakeholders trusted the site and still said this; honesty about limits builds referral trust.

Verdict: guided pathways **win** over a plain chatbot for fact-dependent questions, **high confidence** on the pattern, **medium** on current numbers (2019 evidence). A plain chatbot has no completion problem only because it never promises
a plan; MyLawBC shows users value the plan (70% useful, 71% acted) when they reach it.

### 3.3 Docassemble guided interviews
Comparison page (Gavel, a competitor — read with that interest in mind), opened 2026-12-12: https://www.gavel.io/alternatives/docassemble-vs-gavel-workflows (last updated 2026-11-12 on that page).

Facts used here, cross-checked against the repo data in §5:

- Docassemble: free, open-source, MIT licence; guided interviews + document assembly in Python / YAML / Markdown; end users complete mobile-friendly web interviews producing PDF / RTF / DOCX.
- Interviews are YAML text files with Python logic; the docs themselves say learning YAML is the harder part. Builder is a developer, not the legal-content owner.
- Self-hosted: Docker on a Linux VM, at least 4 GB memory (40 GB disk in the install guidance quoted there); hosting estimated on docassemble.org at $10–$40/month or more — **paid flag: hosting and builder time, no licence fee.** Upgrades
and security are the operator's.
- No template / court-form library ships with it; Suffolk LIT Lab's Document Assembly Line adds court-form tooling as a separate open-source project.
- Active: version 1.10.15 shipped 2026-10-29 per that page.

What to copy, what not to:

- Copy the interaction pattern: one question at a time, only relevant questions asked, plain wording, save and resume, a finished document / plan at the end. That pattern is the legal-aid-proven shape for phones.
- Do not adopt the whole platform by default. It is a server system needing hosting, patching, and YAML/Python builders. For UCLRCDE, guided mode is one mode inside a research engine, not the whole product. Adopting Docassemble wholesale is
a **loser** for this slot, medium-high confidence; borrowing its pattern is a win.
- If document assembly (filled forms) later becomes a requirement, re-evaluate: then Docassemble + Assembly Line becomes a serious toolbox candidate, with hosting cost and operator burden budgeted openly.

NOT CHECKED: Docassemble end-user usability studies. None was opened in this pass; claims here rest on the pattern's legal-aid use and the MyLawBC evidence, not on Docassemble-specific user data. Mark any stronger claim NOT CHECKED until a
study is opened firsthand.


## 4. Blockers and a solution for each
1. **Streaming buffered away by infrastructure.** Solution: browser-side TTFT logging + build test (§1.1).
2. **First visit slow; service worker helps only repeats.** Solution: tiny first load, shell precache after load, sources-first text, no hero media (§1.3, §1.4).
3. **Cached law goes stale.** Solution: date on every cached answer, stale-while- revalidate, visible refresh, retire or re-check (§1.4).
4. **On-device model absent on weak phones.** Solution: capability check, degrade to cache + queue; never depend on it (§1.5). Coverage NOT CHECKED.
5. **Compact design shrinks tap targets / text.** Solution: layer content, 48dp targets, 200% text, 320px single column as acceptance tests (§2.1).
6. **Short answer hides the caveat.** Solution: caveat inside short answer; "depends on" list above collapsed detail (§2.2).
7. **Users abandon long pathways / issue not listed.** Solution: free-text first, payoff shown upfront, length budget, skip, relevance check (§3.2).
8. **English-only reach failure in BC.** Solution: translation roadmap with MyLawBC evidence; plain language first, which also translates better. Current coverage of comparators NOT CHECKED.
9. **Personal questions leaking into shared caches.** Solution: public / personal cache boundary as a tested product rule (§1.6). No case content in this research; the rule is stated so the build cannot drift. 10. **Legal-content routing
drift under speed pressure.** Solution: routing rule (never DeepSeek-served models for legal content) enforced in the router, tested, and not bypassed by on-device or cache paths.


## 5. Three picks, tied to D13 / D17
### Pick 1 — Sources-first streaming answer — D13 — WIN
- What: labelled stages, source cards render before prose, short answer streams, Stop button, partial-answer keep, browser-measured TTFT budget (first useful content within about 1 s at p95 as our proposed budget).
- Why it beats a plain chatbot: reading starts in about a second instead of after the full wait; trust is shown, not asserted; wrong direction can be stopped early.
- Confidence: high. Evidence §1.1–§1.3.
- Cost / licence: plain web platform features; no licence fee identified. Model / hosting costs are outside this interface research — NOT CHECKED here.

### Pick 2 — Offline-first PWA shell + on-device cache — D13 — WIN
- What: tiny precached shell, cache-first static assets, stale-while-revalidate source metadata and past answers, IndexedDB on-device store, offline question queue, dated cached answers, versioned cache updates.
- Building blocks verified for the ledger:
- GoogleChrome/workbox — MIT, 13,067 stars, last push 2026-10-29 (GitHub data synced 2026-11-28 on the opened page). Precaching + runtime routing without hand-writing service-worker plumbing. Caveat from that page: needs a build step;
overkill for a single offline fallback page; bad precache makes bad deploys sticky. https://hysenlabs.com/projects/googlechrome-workbox
- dexie/Dexie.js — Apache-2.0 IndexedDB wrapper. Opened page header: 14,709 stars, last pushed about 34 hours before 2026-12-12; body text on the same page: 14,589 stars, last push 2026-09-10. The two figures conflict, so the ledger uses
the dated body figures and this note records the conflict rather than hiding it. Dexie Cloud sync is a separate commercial service — **paid flag** — and is not needed for on-device-only storage; do not adopt it by accident.
https://opensourcedex.com/tool/dexie-js
- Hand-written service worker remains a valid smaller alternative if caching policies stay uniform; Workbox earns its place when policies diverge by request type.
- Confidence: high for repeat / offline use, medium for first visit. Evidence §1.4.

### Pick 3 — Compact citation cards + guided mode — D17 — WIN
- What: short plain answer, "depends on" list, full-width source cards with 48dp targets and named citation chips, detail collapsed, next steps, limits line; guided one-question-at-a-time mode entered from the answer, never gating search.
- Pattern source verified for the ledger:
- jhpyle/docassemble — MIT, 1,025 stars, last commit 2026-12-07 (GitHub data refreshed 2026-12-12 on the opened page). Guided interviews + document assembly. **Decision: toolbox** — borrow the pattern; adopt the platform only if filled-form
assembly becomes a requirement, budgeting hosting ($10–$40/month or more per docassemble.org as quoted in §3.3) and operator / YAML-builder time. https://appsgit.com/best/open-source-software-for-law-firms
- Confidence: high on pattern (WCAG / Android floors + MyLawBC completion evidence), medium on platform choice. Evidence §2, §3.2, §3.3.

Loser, stated plainly: a plain chatbot wall of prose with superscript citations, no sources-first stage, no offline state, and no guided mode. It is simpler to build and worse on every measure in this report: perceived speed, weak-network
behaviour, compact-screen fit, plain-language fit, and completion to next steps.


## 6. Acceptance tests implied (so this can be checked)
- TTFT and first-source time logged in browser; p95 within budget on a throttled low-end Android profile.
- LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 at p75, mobile segment, field data once live (§1.3).
- Airplane-mode test: shell loads, past answers open with dates, new question queues and sends on reconnect.
- 320 CSS px, 200% text, landscape, one-hand tap test; every citation chip and card ≥ 48dp target (§2.1).
- TalkBack pass: answer-ready announcement, unique source names, no per-token reading.
- Guided mode: payoff + length shown before question 1; skip, back, resume all work; free-text search never gated.
- Cache-boundary test: personal question never served from shared cache; stale answer always shows its date.
- Routing test: legal content never reaches a DeepSeek-served model on any path, including fallback.

## 7. NOT CHECKED list (honest gaps)
- D13 / D17 map definitions: not in brief; tie recorded as instructed, wording NOT CHECKED.
- Current UCLRCDE performance / field data: none in brief.
- BC-specific weak-device / 2G share: not opened; the Android page's global claim is dated 2023.
- Gemini Nano / AICore coverage on target low-end devices: device list not opened.
- Clicklaw usability evaluation: not opened (§3.1).
- Docassemble end-user usability studies: not opened (§3.3).
- Current (2026) MyLawBC state and language coverage: evidence opened is the March 2019 evaluation.
- Model, hosting, and translation costs: outside scope, except Docassemble hosting and Dexie Cloud flags above.
- Target reading-grade for short answers: to be set and tested; none invented here.


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[dexie/Dexie.js](https://github.com/dexie/Dexie.js/commit/c293506814563ee55b5b2f5075370f271c7af87e) | last commit: 2026-12-08 | stable | Apache-2.0 | Independent local prototype
[GoogleChrome/workbox](https://github.com/GoogleChrome/workbox/commit/4ea3138a120fd2c87389b54130e25f47e0fd7089) | last commit: 2026-09-02 | stable | MIT | Independent local prototype
[jhpyle/docassemble](https://github.com/jhpyle/docassemble/commit/1313b8db4cb899a096768e7e9e36348fa91097be) | last commit: 2026-12-12 | stable | MIT | Independent local prototype

## 8. Sources opened firsthand, 2026-12-12
1. Streaming latency UX — https://kadhar.dev/blog/streaming-latency-ux
2. Web Vitals — https://web.dev/articles/vitals?hl=en&%3Bauthuser=4&authuser=4
3. Android connectivity for billions — https://developer.android.com/docs/quality-guidelines/build-for-billions/connectivity?authuser=7
4. PWA performance — https://progressivewebapps.com/performance/
5. Gemini Nano — https://developer.android.com/ai/gemini-nano
6. Mobile accessibility (WCAG 2.2) — https://www.fernandoux.com/en/wiki/techniques/mobile-accessibility/
7. Android accessibility — https://developer.android.com/guide/topics/ui/accessibility/apps.html
8. BC Provincial Court plain language — https://provincialcourt.bc.ca/print/pdf/node/1154
9. Clicklaw resources — https://www.clicklaw.bc.ca/resources?f[0]=subtopics:64&topics=88&page=4 10. MyLawBC evaluation 2019 — https://legalaid.bc.ca/sites/default/files/2019-06/MyLawBCevaluationReport2019_0.pdf 11. Docassemble vs Gavel —
https://www.gavel.io/alternatives/docassemble-vs-gavel-workflows 12. Workbox repo data — https://hysenlabs.com/projects/googlechrome-workbox 13. Docassemble repo data — https://appsgit.com/best/open-source-software-for-law-firms 14.
Dexie.js repo data — https://opensourcedex.com/tool/dexie-js

Ledger fragment: ledger_R24.csv (same folder), three verified repos only, no header, columns as briefed.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Show a sourced answer on a small offline screen

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
GoogleChrome/workbox | D13 | Chat can propose steps from pasted text but cannot render the phone interface. | More correct completions | Stale cached text | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
dexie/Dexie.js | D13 | Chat can propose steps from pasted text but cannot render the phone interface. | More correct completions | Stale cached text | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Finish a form without horizontal scrolling

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
jhpyle/docassemble | D17 | Chat can propose steps from pasted text but cannot render the phone interface. | More correct completions | Stale cached text | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED
