# Dropped quotes, engine run 4 (#285) — misquote or checker too strict?

Checked 2026-12-12. Sources opened firsthand on bccourts.ca (below). Short excerpts only
(<15 words); full quotes are in the #285 report comment. No engine code changed.

## How the quotes were identified

Issue #285 comments were fetched 2026-12-12 via the GitHub connector
(`issue_read get_comments`). The report comment is dated 2026-12-09T22:48:58Z.
It lists 5 cases used, 12 quotes checked, 3 dropped, error `UC-Q1`:

1. J.L.S. v. K.L.H., 2012 BCSC 1451 — https://www.bccourts.ca/jdb-txt/SC/12/14/2012BCSC1451.htm
2. Achenbach v. Achenbach, 2006 BCSC 2072 — https://www.bccourts.ca/jdb-txt/sc/06/20/2006bcsc2072.htm
3. R.D.G. v. S.T.G., 2003 BCSC 846 — https://www.bccourts.ca/jdb-txt/sc/03/08/2003BCSC0846.html
4. Morrison v. Morrison, 2000 BCSC 1017 — https://www.bccourts.ca/jdb-txt/sc/00/10/s00-1017.htm
5. Hellberg v. Netherclift, 2018 BCCA 404 — https://www.bccourts.ca/jdb-txt/ca/18/04/2018BCCA0404.htm

Pages opened 2026-12-12: R.D.G., Hellberg, J.L.S., Achenbach (4 pages; Morrison not
needed — none of the 3 dropped quotes is from it). One repeat read of the J.L.S. page
failed with a rate-limit (429) error; the passage was instead located with in-page
find on the already-opened copy. That gap is noted where it matters below.

## Summary table

| # | Quote (incipit) | Found? | Exact difference | Verdict |
|---|---|---|---|---|
| 1 | "The parent applying for a change…" (R.D.G. para. 11) | Yes — R.D.G. [11], quoting Gordon v. Goertz para. 49 list | Source is a numbered list: items begin "1." and "2."; dropped quote joins the two items with the list numbers removed. Every word otherwise identical. | **Checker too strict** (list markers). Model faithful. |
| 2 | "In my view, such an approach re-inserts…" | **Not in Hellberg** (no match on that page). Yes in Achenbach [37], quoting Nunweiler 2000 BCCA 300 para. 30 | One word changed: dropped quote has "observations **in** this Court"; source has "observations **of** this Court". Rest identical (italics on case names aside). | **Model misquoted** (1 word). Checker correct to drop. Also an attribution risk: text is Nunweiler via Achenbach, not Hellberg. |
| 3 | "Of course that consideration of the life…" | Yes — J.L.S., quoting Judge Walters' reasons at nested para. [20] | Source anonymises with brackets: "best interests of **[the Child]** are…"; dropped quote writes "the Child" without brackets. All other checked fragments identical. | **Checker too strict** (anonymisation brackets). Model substantively faithful. |

Score: 2 checker-too-strict, 1 real misquote. The strict checker did its job on #2 —
any fix must keep dropping #2 while keeping #1 and #3.

## Quote-by-quote

### 1. R.D.G. v. S.T.G., 2003 BCSC 846, para. 11
Page: https://www.bccourts.ca/jdb-txt/sc/03/08/2003BCSC0846.html (read 2026-12-12)
- [11] introduces a summary "as follows, at para. 49:" then a numbered list 1–7.
- Item 1 and item 2 are exactly the two sentences of the dropped quote, in order,
  word for word (checked against the page text, including "child's needs").
- The only difference: the source has "1." before sentence 1 and "2." before
  sentence 2; the dropped quote omits both numbers and runs the sentences together.
- Corroboration inside the same report: the *kept* R.D.G. quote includes the full
  numbered list with "1." … "7." and passed — same words, markers present.
- **Verdict: checker too strict.** Removing list enumeration is normal quotation
  practice; no word was changed, added, or reordered.

### 2. "In my view, such an approach re-inserts…"
Pages: Hellberg https://www.bccourts.ca/jdb-txt/ca/18/04/2018BCCA0404.htm and
Achenbach https://www.bccourts.ca/jdb-txt/sc/06/20/2006bcsc2072.htm (both read 2026-12-12)
- No match for the passage (or its distinctive fragments) anywhere in Hellberg.
  Issue #309's guess that it came from Hellberg is wrong.
- It is in Achenbach [37], introduced as Saunders J.A. in Nunweiler, para. 30.
  (Also in Nunweiler itself, 2000 BCCA 300, per search result read 2026-12-12:
  https://www.bccourts.ca/jdb-txt/ca/00/03/c00-0300.htm — page not opened; NOT CHECKED
  firsthand, and not needed: Achenbach is one of the 5 report cases.)
- Word-for-word diff: dropped "observations **in** this Court in Robinson v. Filyk"
  vs source "observations **of** this Court in Robinson v. Filyk". One preposition.
  Everything else matches, including "(1996), 84 B.C.A.C. 290".
- **Verdict: model misquoted.** Small, meaning-preserving, but a changed word inside
  quotation marks is exactly what `UC-Q1` exists to catch. No normalisation should
  forgive in/of. Secondary finding: had it passed, attribution to Hellberg would
  still have been wrong — quote verification should also check the quote is in the
  *claimed* case, which this checker does (it checks per-case text), and that is
  likely part of why it dropped.

### 3. "Of course that consideration of the life that the grandparents…"
Page: https://www.bccourts.ca/jdb-txt/SC/12/14/2012BCSC1451.htm (read 2026-12-12)
- Located in J.L.S. inside the quoted reasons of Judge Walters, at that judgment's
  own para. [20] (nested numbering — the outer J.L.S. paragraphs run past [25] there).
- Fragments checked and identical: opening clause, "merely what goes on under their
  roof", "upsetting fact of having to change schools", "children are resilient",
  "leaving her in the situation that she is in".
- Exact difference found: source reads "best interests of **[the Child]** are best
  advanced…"; dropped quote reads "best interests of **the Child** are best
  advanced…" — square brackets around the anonymised noun removed.
- Caveat: because the repeat page read hit a 429, the tail was verified by fragment
  find on the opened copy rather than a clean re-read of the whole paragraph.
  A character-level diff of the full paragraph is **NOT CHECKED**; if a second
  small difference exists, it would be in the fragments between those checked.
- **Verdict: checker too strict** on the evidence found. Bracketed anonymisation
  ("[the Child]", "[the Father]") is court markup, not spoken text; models routinely
  unbracket it. Note the nested-[20] point for `paragraph_for` below.

## What verify.py does now (read as plain text, not run)

`research/prototypes/caselaw_v0/verify.py` (copy read 2026-12-12):
- `_normalise`: folds curly single/double quotes to straight, Unicode NFKC,
  collapses all whitespace runs to one space, strips ends.
- `quote_in_text`: normalised quote must be a substring of normalised text.
- `paragraph_for`: last `[n]` marker before the match start.
- Nothing else is forgiven: list numbers, square brackets, paragraph markers inside
  a quote, hyphenation across line breaks, dash variants, and ellipses all break
  the substring match. That is deliberate ("deliberately dumb and strict"), and it
  correctly caught quote 2. The cost is false drops like quotes 1 and 3.

## Proposed normalisation rules (no code changed here)

Apply to **both** quote and text, in this order, after the existing fold/NFKC/whitespace:

1. **Strip paragraph markers** `[12]` when they stand alone as markers (regex
   `\[\d+\]`), in both strings. Fixes quotes spanning a paragraph break.
   Risk: low — but see rule 3 interaction: `[the Child]` is not `[12]`, keep distinct.
   `paragraph_for` must run on the *unstripped* text (as now) to still report the para.
2. **Strip list enumeration at item starts**: standalone `1.` `2.` `(a)` `(iv)` tokens
   that begin a sentence/item in the source list, and the same if the model kept them.
   Safer implementation: token-level — remove a token matching `^\(?[0-9]{1,2}[.)]$` or
   `^\([a-z]\)$` only when the previous token ends a sentence or it starts the string.
   Never strip numbers inside a sentence ("84 B.C.A.C. 290", dates, amounts, "s. 16(10)").
   Fixes quote 1.
3. **Unbracket anonymisation**: remove `[` and `]` characters (keep the words inside)
   in both strings, after rule 1. Fixes quote 3. Risk: a model could unbracket a
   genuine editorial insertion and pass — acceptable: words must still match exactly,
   and brackets in judgments are overwhelmingly anonymisation/alteration markup.
   Do **not** apply to citation brackets that carry meaning in the quote itself
   (e.g. "[1996] 2 S.C.R. 27") — if unbracketing both sides equally, it still matches
   only when the citation text is otherwise identical, so this is safe.
4. **Dash and hyphen variants**: fold en/em dash and non-breaking hyphen to `-`;
   join words split by line-break hyphenation (`circum-\nstances` → `circumstances`)
   in the source text only. No case in run 4 needed this; cheap insurance for
   PDF-derived text. Risk: low.
5. **Ellipsis = segment split, not wildcard**: if the quote contains `…` or `...`,
   split into segments; each segment (≥ some minimum length, e.g. 4 words) must
   appear in order in the text. Never let `...` bridge a changed word inside a segment.
6. **Never normalise content words.** No stemming, no stopword removal, no
   in/of-style preposition folding, no case-folding of defined terms ("Child" vs
   "child" can be a defined-term distinction). Quote 2 must still fail.
7. **Report the near-miss**: on failure, return the longest matching prefix/suffix
   or a word-level diff against the closest passage, so a human can tell
   "list numbers" from "changed word" in seconds. This is diagnostics, not leniency.

### Test cases (made-up examples; expected result under rules 1–6)

| # | Quote (model) | Source text | Expected |
|---|---|---|---|
| T1 | "The court must consider the child's views. It must also consider safety." | "1. The court must consider the child's views. 2. It must also consider safety." | **Keep** (rule 2) |
| T2 | "best interests of the Child are best advanced" | "best interests of [the Child] are best advanced" | **Keep** (rule 3) |
| T3 | "observations in this Court in Smith" | "observations of this Court in Smith" | **Drop** (rule 6) — quote 2 pattern |
| T4 | "The order is varied. The parties shall share holidays." | "[14] The order is varied. [15] The parties shall share holidays." | **Keep** (rule 1) |
| T5 | "support of $1,200 per month" | "support of $1,250 per month" | **Drop** (numbers in sentence untouched) |
| T6 | "the child shall live with the Mother" | "the child shall not live with the Mother" | **Drop** (negation is a content word) |
| T7 | "consider the views of the child … and the child's safety" | "consider the views of the child, where appropriate, and the child's safety" | **Keep** (rule 5, both segments verbatim, in order) |
| T8 | "consider the views … safety is paramount" | "consider the views of the child; safety is not paramount" | **Drop** (second segment not verbatim) |
| T9 | "a material change in circumstances" | "a material change in circum-\nstances" | **Keep** (rule 4) |
| T10 | "(a) the existing arrangement; (b) the views of the child" | "the existing arrangement; the views of the child" | **Keep** (rule 2, both directions) |
| T11 | "as held in [1996] 2 S.C.R. 27" | "as held in [1996] 2 S.C.R. 27" | **Keep** (identical; rule 3 harmless) |
| T12 | "the Child's best interests" | "the child's best interests" | **Drop** (rule 6, defined-term case kept) |

## Bottom line

Run 4's checker was right once and over-strict twice. Rules 1–3 fix both false
drops with no path for a changed content word to pass; rule 6 is the guardrail
that keeps quote 2 dropped. Implement with T1–T12 as unit tests, plus the three
real run-4 quotes as regression fixtures (keep, drop, keep).
