# NovaRank: A Cross-Attention Model for Zero-Shot Disease-Gene Prioritization

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.06905v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.06905v1). Results and release statements below are the authors’ reports.

### Setup

NovaRank evaluates a ranking problem with incomplete labels. Each split reserves 17 of 47 diseases and uses 30 for training. Setting 2 holds out diseases while allowing familiar genes. Setting 4 holds out both. This distinction matters when interpreting a claim of generalization to new queries.

### Key numbers

In Setting 2, Table 15 gives recall at 50 of 0.080 against 0.053 for popularity, yet popularity wins on AUROC (0.753 against 0.711). Appendix D reports wins over popularity on only 27 of 47 diseases. Whole-list AUPRC of 0.098 trails two reference systems whose prior exposure could not be ruled out.

### What is released

Appendix B gives pseudocode and Table 18 provides per-disease results. I found no repository link in the paper.

### Limitations the authors admit

The ten splits reuse the same small corpus. The authors flag uneven results across diseases and the lack of interaction information in independent scores. Curated references have an information advantage that complicates comparison.

### Exact parts we can copy

For document search, report shortlist recall beside whole-list metrics. Break out unseen queries and unseen documents separately. Count query-level wins over a popularity ranking so a few large gains cannot hide regressions elsewhere.
