# Check the number, the quotation and the claim separately

**Use [Research Gate](https://github.com/17-of-12/research-gate) for numbers backed by registered data.** Pair it with the exact-span and supplied-source checks selected in [C5](../muse/C5_CHECK_T5_STRONG_2026-12.md). A real citation can still support a different claim. A correct quotation can still sit beside an incorrect percentage.

[119 additional candidates](T5_TOOLTEST_VERIFY_2026-12.csv) · [Scope #494](https://github.com/someonee12345678-hue/Opencode-/issues/494) · 13 December 2026

## What should block publication

1. Store the source version, stable identifier, page or offsets and original text before drafting. Give each claim its own link to that evidence.
2. Compare quotes against the pinned span. For a calculated number, record units, numerator, denominator and rounding. Recompute from the stored inputs and compare with the displayed value.
3. Check the bibliography separately. Borrow [bibverify's](https://github.com/Hylouis233/bibverify) identifier-first lookup and flag title conflicts. Keep the original reference visible. A missing lookup stays unresolved.
4. For meaning, borrow [citefid's](https://github.com/amurlaniakea/citefid) distinction between support, contradiction and neutral evidence. Escalate ambiguous passages to a reader. Never let a model vote override a failed arithmetic or quotation check.

Return the claim, evidence span, expected value, observed value and reason through the same adapter to the app, agent or workflow. Block release on a mismatch. Show unchecked items separately. Rerun affected checks when the source changes. This gives a reviewer a repeatable comparison after a model switch, something a standalone chat answer does not preserve automatically.

## Why these two offline checks

Research Gate can fail a build on a wrong cell. [citation-verifier](https://github.com/tvquynh/citation-verifier) complements it with reference parsing. Choose it for an offline smoke test before adding a service such as [citeguard-mcp](https://github.com/Lukecele/citeguard-mcp) for interactive lookups. For a later accuracy comparison use [HALLMARK](https://github.com/rpatrik96/hallmark) and report false alarms separately from missed errors. No live database or model was queried here.

**Research Gate 0.3.0** installed in 2.904 seconds using `python3 -m pip install --no-index --no-build-isolation --target local -e .` from staged upstream source. Ran `PYTHONPATH=. local/bin/research-gate check sample` on the README minimum example. Used the three JSON blocks, an empty receipts list and empty release object, and a LaTeX table labelled tab:main with a header and an accuracy row. The first fixture lacked a header, so the parser treated the data row as the header. Adding the header fixed it.

| Printed third cell for 25 hits in 100 trials | Checks verified | Exit | Time |
| --- | --- | --- | --- |
| 0.25 | 5 of 5 | 0 | 0.050 s |
| 0.35 | 4 of 5 | 1 | 0.046 s |

The failure identified the row and column and expected 0.25. One mutation tests transcription detection only. The inputs themselves still need source verification.

**citation-verifier** ran directly from the upstream script with `python3 verify_citations.py --selftest` in 0.060 seconds. Parser, similarity and triangulation checks passed. This does not establish retrieval accuracy or retraction coverage. Both tests used Linux and Python 3.14.4. One package installed, two programs ran, 117 received desk checks. The 32 C5 tools were excluded.

The README and issue searches for [lvzheng-evidence-workbench](https://github.com/sh1ro676/lvzheng-evidence-workbench) were unavailable. Its row uses the dated inventory and leaves issue totals unknown. No separate ChatGPT M14 file was present. The shared [M14](../muse/M14_BRAIN_COPILOT_WINDOWS_LOCAL_2026-12.md) supplies the routing context.

## Reading the evidence

Checked 13 December 2026 UTC. Each CSV URL identifies the upstream repository. The root README supplies interface signals. The root LICENSE or LICENSE.md supplies licence text where accessible. Treat absent or mixed terms as a reason to review before reuse. Paid-service mentions are screening flags. No billing or sign-in was tested.

The [dated GitHub snapshot](../facts/REPO_FACTS_2026-12.csv) supplies last commit, latest release date, archive status and additional compatibility signals. No listed repository was marked archived. A release of “none” means none recorded. GitHub issue searches used each repository with `is:issue is:open` and `is:issue is:closed`, excluding pull requests. **30+** is the retrieval limit, a lower bound. The [idea inventory](../facts/TOOL_IDEAS_2026-12.csv) supplies the per-tool design ideas and evidence labels. “None” means no evidence recorded there.

Interface lists are automated README mentions, including examples, dependencies and CI. They do not establish direction or working integration. Windows and OpenAI compatibility are documentation signals only. A proposed wrapper is a design suggestion. No Windows, Copilot or Ollama session was available. No measured token saving is inferred from test counts.
