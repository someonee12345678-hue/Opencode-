# B15 context-mode trial — licence checked, run blocked at the install step

Bundle B15, part `context` (issue #685). Date: 2026-12-24.
Verdict: **GRAY — licence allows the use; the trial itself was NOT RUN.**

## Licence check (done firsthand)

`mksglu/context-mode` is licensed under the **Elastic License 2.0 (ELv2)**
(read from the repository's LICENSE file, SHA
`15259beb88afda1c8790d41cdf948c9e0e4f211d`).

What ELv2 grants: use, copy, distribute, make available, and prepare
derivative works, royalty-free. What it limits:

- the software may not be provided to third parties as a hosted or
  managed service giving access to a substantial set of its features;
- licence-key functionality may not be circumvented, and licensing or
  copyright notices may not be removed or obscured.

The use proposed in #685 — run the plugin locally for our own agents,
and optionally add an adapter that invokes it as an external local tool
behind an off-by-default config flag, without vendoring its code — is
inside the grant and outside the hosted-service limitation. **The
licence allows this use.** The separate hosted "Context Mode Gateway"
service is not part of this trial and was not used.

## Trial (NOT RUN)

The trial was not executed. The project's install document fetched
during the licence check failed the safety verification applied to
fetched content on my side, and the next step — downloading, installing
and running a third-party npm package — is exactly the step that
document describes. Installing and running third-party code on the
basis of a document that failed that check is not something I will do
without the owner's plain go-ahead naming that step.

- Tokens used with context-mode: NOT CHECKED (not run).
- Tokens used without context-mode: NOT CHECKED (not run).
- Whether results changed: NOT CHECKED (not run).
- Adapter: **not added.** The issue adds the adapter only "if it
  helps"; with no run, there is no evidence that it helps.

## The trial as planned, ready to run on the owner's go-ahead

Three sample public jobs from this repository, each measured with and
without context-mode, counting the bytes placed into the agent's
context (tokens estimated at 4 bytes per token, the project's own
published estimate) and whether the answers match:

1. Locate every `503` return path in `panel/api.py` (a ~2,000-line file
   that is otherwise re-read in full per question).
2. Extract the failing tests and their counts from one full
   panel + factory test-run log.
3. Answer three factual questions about one long document in
   `research/` without re-reading it in full each time.

To unblock: the owner says, in plain words, that installing the
`context-mode` npm package into a scratch directory (never into this
repository) and running these three jobs is approved. A follow-up run
then completes the measurements, updates this file, and adds the
adapter behind its off-by-default flag only if the numbers show it
helps.
