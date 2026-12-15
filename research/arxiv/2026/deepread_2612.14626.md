# Multi-Granular Tree Memory

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14626) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14626). Measurements and release claims come from the authors.

### Setup

The writer groups adjacent conversation turns before building a hierarchy. Shuffling membership tests whether chronology helps independently of the writing budget.

### Key numbers

On p. 7 Judge-J accuracy fell from 79.55 to 74.59 after shuffling. Both builds used 299 calls and 398,511 input tokens, making extra writer work an unlikely explanation for the gap.

### What is released

[CreaMem2](https://github.com/Jacob0618/CreaMem2) contains code and prompts.

### Limitations the authors admit

The authors leave adaptive boundaries open. The shuffle test cannot select a boundary for a sudden topic change.

### Exact parts we can copy

Keep turn IDs in each node. Compare contiguous groups with a seeded shuffle at fixed cost and score questions whose evidence crosses a boundary.
