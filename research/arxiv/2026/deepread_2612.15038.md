# ROPE: Relational Orchestration of Parallel Evidence for Multi-Hop RAG

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15038v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15038v1). Results and release statements below are the authors’ reports.

### Setup

ROPE decomposes a question into related queries, retrieves sentence candidates in parallel and then assembles evidence using dependencies between queries. The study evaluates both answer containment and a model’s judgment of correctness.

### Key numbers

In Table 1 the mean containment score improves from 61.5% to 65.3% against the strongest baseline. Model-judged accuracy moves from 67.7% to 70.9%. Against dense retrieval alone, containment gains range from 5.6 points on HotpotQA to 24.3 on 2Wiki.

### What is released

The authors link the [ROPE code](https://github.com/syswonder/ROPE). The paper includes an analysis of supporting titles as the corpus grows.

### Limitations the authors admit

Only multi-hop questions were evaluated. Common entities can produce evidence groups large enough that compression removes a connecting sentence.

### Exact parts we can copy

For each linked claim in a synthetic packet, record both source sentences and the bridging entity. After compression, require that a reviewer can still follow the connection.
