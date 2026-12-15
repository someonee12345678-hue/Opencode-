# What exact recall costs, and what it misses

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13325) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13325). Results and release details are author-reported.

### Setup

The authors measure how much of the benefit of distant context survives when a model retrieves exact repeats. An oracle with access to full attention scores estimates what a small set of distant keys could preserve.

### Key numbers

In Figure 1, the exact index recovers 12% of the prose gain and 38% of the code gain on Gemma-3-1B at 16K. The oracle with 128 far keys per head recovers 96% and 99%. This gap isolates selection quality from key count.

### What is released

The paper supplies model-by-model comparisons and document resampling details. Page 35 reports longer-context tests of approximate key selection against the oracle.

### Limitations the authors admit

Section 7 tests the exact index on five models and the square-root budget on four. The exact key-value probe uses just one context with 32 questions per cell.

### Exact parts we can copy

For local long-context tests, measure the gain over a short window separately for repeated strings, paraphrases and code. Use an offline oracle only to estimate headroom.
