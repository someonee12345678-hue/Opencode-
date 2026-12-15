# SafeDecontam: Risk-Controlled Benchmark Decontamination

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15610) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15610). Results and release details are author-reported.

### Setup

SafeDecontam separates answer-bearing derivatives from legitimate related text. It keeps source groups intact across partitions and checks the removal rule on adjudicated MMLU web results as well as constructed pairs.

### Key numbers

The MMLU audit finds 81.71% recall at 100% precision. Zero mistaken deletions among 71 clean items still permits a 4.13% one-sided upper bound at 95% confidence. On p. 4, relaxing the group budget to 10% raises group clean deletion to 3.30%.

### What is released

The study points to <https://github.com/xch3177-publicrepo/SafeDecontam> and describes the alignment checks and human audit.

### Limitations the authors admit

Configuration selection used calibration outcomes. The 4.67% multiple-choice calibration bound is descriptive (p. 3). Some math links also rely on approximate matching.

### Exact parts we can copy

Group benchmark variants by source before splitting. Freeze the filter and audit clean deletions on untouched groups, reporting an upper bound even when the observed count is zero.
