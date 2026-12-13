# Revision-Ready Memory

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16362) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16362). Measurements and release claims come from the authors.

### Setup

The study changes a premise after a note has been written and asks a reader to recompute the answer. Matched notes test whether retaining the operation and labeled inputs helps.

### Key numbers

Across 200 items in four domains, a 32-character summary retains 98% recall. In the p. 6 corruption test an update-only reviser flags just 9% of corrupted rules and 34% of malformed ones. Recall and error detection require separate tests.

### What is released

The authors publish [items, notes and harness](https://github.com/Dongwu259/revision-ready-memory).

### Limitations the authors admit

Page 4 bundles operator and operand labels in the rule condition. Their independent contributions remain unresolved.

### Exact parts we can copy

Save a formula and named inputs alongside the result. Change one input, then separately corrupt the formula and require a consistency check before writing back.
