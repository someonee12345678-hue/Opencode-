# FDABench2 and learning a data space

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16865) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16865). Measurements and release claims come from the authors.

### Setup

A sequence of analytical requests tests whether agents reuse procedures, learn domain facts and revise experience after a change. Unrelated prior queries provide a control for extra context.

### Key numbers

Table 2 reports cold-start pass rates of 0.63 and 0.69 across the two sets. On p. 34 two reviewers agree on 83% of 742 query release decisions (AC1 0.80). This second measure concerns benchmark construction.

### What is released

The reproducibility statement includes queries and data snapshots where licenses allow redistribution.

### Limitations the authors admit

The authors filter some tasks by whether oracle experience helps. Redistribution restrictions also limit exact reconstruction of some data spaces.

### Exact parts we can copy

Run each query cold, after an unrelated task and after a related task. Change one schema field and count stale references separately from execution failures.
