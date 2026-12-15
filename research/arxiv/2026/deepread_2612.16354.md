# HeCo

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16354) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16354). Measurements and release claims come from the authors.

### Setup

A fast and a slow external memory update from feedback while the language model stays frozen. The study compares local averaging with an online gradient bank after rule changes.

### Key numbers

On p. 13 averaging with step size 1/8 recovered in 32 of 32 fixed-port streams. The gradient bank still achieved higher cumulative and steady-state accuracy. Reliable recovery can coexist with more mistakes along the way.

### What is released

The author plans an MIT release of [code, generators and configuration manifests](https://github.com/cluster1900/transformer-crosstrans) upon publication.

### Limitations the authors admit

Section 6.2 notes that the dense and mixture-of-experts pipelines change multiple factors together, including scale. The comparison cannot isolate architecture.

### Exact parts we can copy

Freeze the input representation and switch the correct mapping at known steps. Report recovery delay, cumulative errors and late accuracy for each memory update.
