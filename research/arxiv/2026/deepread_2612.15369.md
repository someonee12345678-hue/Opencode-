# Learning to Share, Not to Reason: What Recursive Collective Intelligence Teaches LLM Agent Groups

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15369v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15369v1). Results and release statements below are the authors’ reports.

### Setup

Four agents hold different private facts and must select among three options. The study decomposes accuracy by how many facts reach a decision maker and how well that agent performs given that many facts. Two training lineages let the authors check whether the same pattern recurs.

### Key numbers

Figure 1 reports sharing rising from zero to 0.87 and 0.85. Conditional accuracy with all facts available stays between 0.84 and 0.89. The estimated ceiling from improving sharing alone is 0.86–0.87, below the 0.92 obtained by handing one agent all facts directly.

### What is released

The appendix describes how the authors extended the original training recipe beyond generation two. I found no separate release link for the extended lineages.

### Limitations the authors admit

The limitations appendix narrows the evidence to one model family and size, one protocol, groups of four and 31 held-out decisions from a 65-task benchmark.

### Exact parts we can copy

For each APCCS handoff, mark required facts in the sender’s input and record which reached the recipient. Compare recipient correctness at fixed fact counts with a control that receives the complete packet directly.
