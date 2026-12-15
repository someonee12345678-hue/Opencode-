# SpreadRAG: Evidence Spread as a Difficulty Axis for Multi-Evidence Retrieval

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14861v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14861v1). Results and release statements below are the authors’ reports.

### Setup

SpreadRAG measures how far apart the passages needed for one answer lie in embedding space. The analysis compares retrieval across spread quintiles and repeats the comparison within a narrow band of query alignment error.

### Key numbers

Recall at 20 falls from 93.88% in the lowest spread quintile to 23.67% in the highest. Restricting excess query radius to 9.2–17.5 degrees still gives 99.6% versus 28.6%. A query can be close to its best possible center while missing distant evidence.

### What is released

The authors report releasing SpreadRAG with per-query spread annotations. The appendix documents prompts for checking candidate evidence.

### Limitations the authors admit

The authors note that existing datasets have few high-spread examples. Reranking produces mixed results and cannot guarantee complete evidence coverage.

### Exact parts we can copy

For a fixed retrieval budget, split questions by dispersion of their gold passages. Compare one query with several narrower queries and count how often all necessary citations survive.
