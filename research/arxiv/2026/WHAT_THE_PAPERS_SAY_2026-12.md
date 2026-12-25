# What the papers say — December 2026

One page, plain English. From the 300 best papers of 2026 for our 30
questions (56,696 new papers downloaded, ranked with keywords v2), plus
the five older papers the new ones lean on. Detail, with the numbers and
where each one is in its paper: `research/arxiv/2026/questions/Q01.md`
to `Q30.md`.

## 10 findings that change something we planned

1. **Compaction deletes rules silently.** After ordinary context
   compaction, rule violations rose from 0% to 30% — 38% when the rule
   was dropped from the summary. Rules must be pinned outside the
   summary, never inside it. (Q05)
2. **Saved state can be proven fresh, cheaply — in one narrow form.**
   A note carrying a premise certificate, re-checked at read time,
   rejected 537 of 537 stale certificates with 0 stale acceptances and
   cost 25.7% less than re-solving. That is H1, buildable — for listed
   premises only, not the whole world. (Q03)
3. **Shared memory is a poisoning channel by default.** Malicious
   memory persisted in 84.2% of test cases and drove a full
   write-then-execute attack chain in 50.3%. Provenance, per-claim source
   support and real revocation come before any shared memory. (Q06)
4. **Summary handoffs drop the governing rules.** A 25-word handoff
   budget cut rule survival to about 0.57 while the facts survived;
   vague markers leaked in 73% of cases. Rules travel verbatim or not
   at all. (Q20)
5. **Long instruction files cost more than they earn.** AGENTS.md-style
   context files gave no general success gain at +20% cost, and
   machine-generated ones cut resolution by 0.5–2%. Short, specific,
   self-checkable instructions win. (Q18)
6. **Passing the tests is not passing.** Of 644 repairs that passed
   functional tests, 221 failed review constraints. Every merge path
   needs a second gate: tests plus a check against the spec. (Q21)
7. **A consistent judge is not an accurate judge.** One local judge was
   97.3% self-consistent and correlated 0.275 with human scores;
   labels, order and formatting flip verdicts. Judge blinded,
   label-free, fixed-format, with human spot checks. (Q11)
8. **Routers break their contracts on new data.** A cheapest-feasible
   router violated its held-out contract in 32% of deployments, and
   confidence routing on reasoning tasks scored at chance (AUC 0.510).
   Route on per-task-type evidence; re-audit on live data. (Q08)
9. **Cache reuse across contexts is an attack surface.** Poisoning a
   shared KV cache succeeded in 94% of single attempts, and unrepaired
   reuse silently changed answers. Reuse needs repair, recompute, or
   isolation — never blind trust. (Q04)
10. **Benchmarks lie until audited.** One agent benchmark fell from
    94.3% to 65.5% success once its scoring bug was fixed, and the top
    agent changed. Audit the scorer before believing any comparison,
    including ours. (Q26)

## 10 findings that confirm what we planned

1. Multi-turn drift is real and large: about a 39% average drop when
   instructions arrive over turns (2025 baseline, reconfirmed 2026).
   (Q01)
2. Usable context is far below the advertised length; scattered,
   multi-step and code work fails by 20k–30k tokens. Measure per model,
   on our own tasks. (Q02)
3. Cite-or-abstain works: a separate critic with a calibrated threshold
   cut accepted-query error from 22.6% to 9.1%. (Q13)
4. Rules in plain code buy repeatability and an audit trail; the best
   systems let the model supply narrow facts and let code decide.
   (Q17)
5. Prompt caching pays when the prefix is stable — about 98% hit rates
   are achievable with visibility control. (Q04)
6. Retrieve wide, then rerank — and show the reranker the task,
   structure and table captions, not raw snippets (F1 0.254 → 0.546).
   (Q14)
7. One good agent matches many at equal budget; most multi-agent wins
   are just more compute. (Q20)
8. Small on-device models work for narrow jobs with a deterministic
   fallback underneath. (Q23)
9. Teaching a small model works best as adapters on a frozen base,
   with old skills protected on purpose. (Q24)
10. Thinking longer helps a little, with fast diminishing returns;
    matching effort to difficulty saves about 40–50% of tokens at the
    same accuracy. (Q30)

## The biggest open questions

- **H1 in full is still unmeasured.** Nobody has published tool calls
  per answer for a digest-trust scheme end to end; only the narrow
  certificate form is proven. (Q03, and bundle B17)
- **Almost all of this is other people's benchmarks.** Which results
  survive on our tasks, our models and our data is untested.
- **Legal evidence is from clean benchmarks.** Messy, self-represented
  questions — our actual case — are barely measured, and confident use
  of out-of-date rules is the proven failure. (Q15)
- **Privacy is not solved.** Removing identifiers still leaves enough
  for a model to infer who someone is (country recovered at 0.86 F1
  after full redaction). (Q27)
- **Nobody is building the novelty check.** Research agents search
  faster and verify better, but "was this already done?" has no working
  tool in these papers — and a searching agent can find the answer key
  and inflate its own score by up to 4%. (Q29)

## The 5 tests to run first

1. **Compaction rule-loss test.** Plant rules in a long session, run
   our compaction, count violations before and after — then again with
   the rules pinned outside the summary. (Q05)
2. **Certificate prototype.** Premise certificates on saved job state;
   measure stale acceptances and re-reads saved on our own records.
   (Q03)
3. **Handoff rule-survival test.** Send the governing rules through our
   real handoff format and count how many arrive verbatim. (Q20)
4. **Judge audit.** Re-judge a sample of past verdicts blinded and
   label-free; count how many flip. (Q11)
5. **Router contract test.** Hold out this month's jobs and measure
   how often the router breaks its cost and quality contract on live
   data. (Q08)

Every technique named in the question files is marked UNTESTED for us.
Nothing here has been run on our systems yet.
