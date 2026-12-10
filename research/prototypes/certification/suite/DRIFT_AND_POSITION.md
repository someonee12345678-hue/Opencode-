# Drift and position

`tools/drift.py` watches known-answer canaries for a real drop in accuracy. It
uses a Bernoulli CUSUM per model, plus one CUSUM per tag. A daily p-chart
backstop also catches a single bad day.

`tools/position.py` measures whether a key fact's position in a long prompt
changes accuracy. It reports five position buckets, the worst bucket, the
middle gap, and the start-versus-end pull.

## Settings

- CUSUM: p0 = 0.10, p1 = 0.30, watch = 3, alarm = 5.
- This catches a 90% to 70% drop in about 30 answers, or about 1.5 days at 20
  canaries a day.
- Expected false alarms: about one per model per 2,100 answers, or about a
  quarter of one at 20 answers a day.
- Daily backstop: with p0 = 0.10 and 20 answers, 7 or more failures is a bad
  day.
- EWMA is only for the dashboard chart. It is never an alarm.
- Before claiming "within 5%", pool at least 7 days and 100 answers.
- Re-baseline drift and position together whenever the template, the question
  order, or the context length changes.

Keep the canary set private and rotate it. Tag canaries by difficulty and by
step so the per-tag CUSUMs are useful.

Certify the worst position, never the average. If any position bucket was not
measured, do not certify the result at all.

Sources: Steiner, Cook and Farewell, and Reynolds and Stoumbos on the Bernoulli
CUSUM; Liu et al., "Lost in the Middle" (TACL 2024).

An alarm stays on until the model is recertified (`reset()`); a few good answers afterwards don't clear it.
