# Agentic-Grep: Grep-Centric Context Management with Feedback-Trained Reranking for Software Issue Localization

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13150) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13150). Results and release details are author-reported.

### Setup

Agentic-Grep reranks search matches using feedback, expands useful context and removes duplicates. The authors evaluate location ranking on LocBench and then run a separate repair experiment to see whether better locations yield accepted patches.

### Key numbers

Across 560 LocBench tasks, the method leads on NDCG at three levels for $0.118 per task, 40% of Grep Only’s cost. In the repair test it resolves 60.4% while using 10% fewer tokens than Grep Only (p. 6).

### What is released

Appendix A.6 limits the public release to code and configuration. Weights, training pairs, raw trajectories and execution logs are excluded.

### Limitations the authors admit

Page 9 limits the evidence mainly to public Python repositories, OpenHands and GPT-family models. Transfer to other languages and larger private trees remains uncertain.

### Exact parts we can copy

Replay repository searches with a fixed result cap. Compare raw matches, deduplication and reranking on both file rank and passing patches, charging for every follow-up call.
