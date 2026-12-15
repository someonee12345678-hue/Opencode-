# Encode Alone, Compose Together: Private Depth and the Composition Gap in Latent Multi-Agent Communication

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13022) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13022). Results and release details are author-reported.

### Setup

Three workers process separate evidence before a shared reader combines it. The authors vary how many decoder layers run independently and compare questions needing a dependent lookup with questions that compare independently available facts.

### Key numbers

On 730 HotpotQA bridge questions, sharing after eight of 36 Qwen3-4B layers recovers 84% of the loss from fully separate caches. In the paired test on p. 10, joint text wins 33 disagreements against eight at depth 12. The smaller depth-eight gap was exploratory.

### What is released

The paper documents the depth sweep, paired tests and a 544-item decoding consistency check on p. 17. Page 20 identifies model and dataset sources.

### Limitations the authors admit

Page 12 restricts the experiments to English, three workers and two decoder families. The authors distinguish the full sweep from narrower follow-up comparisons.

### Exact parts we can copy

In APCCS, label tasks by whether one source determines the next lookup. Compare independent summaries with a shared reading on each group, keeping the evidence budget fixed.
