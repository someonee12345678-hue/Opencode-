# B28 Calibration Report — 2026-12

## Plain statement first: there are not enough real records yet

Before this bundle there was no outcome log that pairs a checker's
confidence score with what later happened to that result (passed review,
merged with no fix rounds, needed fixes, or reverted). The lane score
store had merge and routing outcomes, but not scored-result outcomes.
So **no real before/after calibration error can be reported yet**: every
real lane + job type is `UNDECIDED` (0 records against the default
minimum of 50 per lane + job type), keeps today's default 0.8 cutoff,
and never passes on its own.

The code built in this bundle (`factory/core/factory/calibration.py`,
`panel/calibration.py`, the `lane_calibration_outcomes` table in
`panel/register.py`) records those outcomes from now on. The real fit
runs on its own once the log fills: fit on older records, check on newer
held-out records, per lane and job type.

## What was built

1. **Outcome log** — score, lane, job type, later outcome
   (`passed_review` / `merged_clean` / `needed_fixes` / `reverted`);
   `record_merge_outcome`'s clean-merge measure maps to `merged_clean`.
2. **Calibration per lane and job type** — reliability table (score bins
   vs real success rate) and expected calibration error (ECE). Fit on
   older records, checked on newer held-out ones. Temperature scaling
   where the lane gives log-probabilities; isotonic score bins where it
   doesn't. Standard library only.
3. **Cutoffs from data** — pass/escalate cutoffs derive from calibrated
   success (targets 0.9 / 0.5 on calibrated probability). Below 50
   records per lane + job type: default kept, lane marked `UNDECIDED`,
   never passes on its own.
4. **Router** — between eligible lanes (capability register unchanged,
   lanes off stay off), the higher calibrated success rate for the job
   type wins; UNDECIDED lanes keep the existing recorded-score order.
5. **Auto-merge gate (factory policy gate)** — a result passes on its
   own only above the calibrated cutoff AND with every existing gate
   check green; below it, escalate to the next stronger lane in the
   register, then to Micah. The gate's other rules are unchanged. (The
   GitHub-side gate in `runner/` is a control file and was not changed.)
6. **Panel Usage screen** — calibration error and sample count per lane
   (`calibration` in the usage readings, rendered in the Usage tab).

## Made-up records: before/after ECE on held-out records

The numbers below are from **clearly made-up records** generated for the
tests (120 records per lane, fit on the older 70%, ECE measured on the
newer held-out 30%). They prove the machinery, not any real lane.

| Lane (made-up) | Method | Temperature | Samples | ECE before | ECE after (held-out) | Pass cutoff | Escalate cutoff | Status |
|---|---|---|---|---|---|---|---|---|
| made-up-lane-a | temperature | 2.775558 | 120 | 0.2 | 0.0033 | 1.0 (never passes alone: calibrated success 0.75 < 0.9 target) | 0.95 | CALIBRATED |
| made-up-lane-b | isotonic | — | 120 | 0.079167 | 0.0 | 0.95 | 0.95 | CALIBRATED |

Made-up lane A is the overconfident case from the source post: raw score
0.95 (logit 3.0) but only 75% real success. Temperature scaling softens
it (T ≈ 2.78) and held-out ECE falls from 0.2 to 0.0033 — and because its
calibrated success never reaches the 0.9 target, the data-derived rule
says it must not pass on its own at any raw score. Made-up lane B was
already close to calibrated; isotonic bins take its held-out ECE to 0.

## Per real lane

| Lane | Samples | ECE before | ECE after | Status |
|---|---|---|---|---|
| every real lane | 0 | — | — | UNDECIDED — not enough real records yet |

This table fills itself in from the outcome log as scored results record
their later outcomes; no hand-run fit is needed.
