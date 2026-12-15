# A Deconfounded Memory Mechanism for Machine Learning Engineer Agent Systems

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14007) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14007). Results and release details are author-reported.

### Setup

DEC-MEM checks possible causes of failed ML experiments before lowering confidence in a hypothesis. It tests memory policies over repeated streams, then integrates the method with AIDE on four MLEBench-Lite tasks.

### Key numbers

Table 1 uses ten seeds and 30 episodes per stream. In the GPT-OSS-120B columns, false-negative lock-in falls from 0.375 without memory to 0.198 with DEC-MEM. The latter has a spread of ±0.090, so individual runs can vary substantially.

### What is released

The paper links <https://github.com/YinhanHe123/ICLR2027-Deconfounded-Memory-Mechanism>. Page 11 describes cached outcomes, prompts and evaluation scripts as planned release materials.

### Limitations the authors admit

Appendix B bounds the causal diagnosis to four categories. The sensitivity analysis on p. 22 shows that doubling the price of compute-scaling probes eliminates those checks.

### Exact parts we can copy

In APCCS, store an execution failure separately from a rejected hypothesis. Retry with a controlled budget and record which diagnostic changed the verdict.
