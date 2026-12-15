# Harness/Model Co-Design at the Architectural Level via Programmable Latent Context

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15697) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15697). Results and release details are author-reported.

### Setup

The harness writes compressed context into model layers. Section 3.2 compares uniform and layer-specific key/value allocations at 10× compression on Qwen3-4B-Instruct-2507, starting from a fitted representation.

### Key numbers

Figure 4 shows why initialization matters. Nonuniform allocation starts at 75.8% against 55.8% for uniform allocation. With 0.5 million training tokens it matches the long-context score of 79.5%, rising to 81.5% at one million.

### What is released

Figure 4 supplies training curves and the text identifies which baseline was rerun and which scores came from earlier work.

### Limitations the authors admit

The authors call the fixed-corpus experiment less realistic than dynamic retrieval (p. 7). Its training cost recurs when the underlying context changes.

### Exact parts we can copy

For a local server experiment, log preprocessing and retraining time per corpus revision. Compare accuracy before training and after a fixed token budget for each allocation.
