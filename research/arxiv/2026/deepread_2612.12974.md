# GRAM-RR: Generative Rationale Alignment for Multi-Intent Retrieval and Ranking in E-commerce Search

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.12974) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.12974). Results and release details are author-reported.

### Setup

GRAM-RR uses rationale supervision to learn several continuous intent representations shared between candidate retrieval and ranking. The offline comparison matches the number of outputs so extra branches alone cannot explain the result.

### Key numbers

At four outputs, the gains over OneSearch are 0.0509 in recall@50, 0.0276 in recall@100 and 0.0262 in grouped AUC (p. 7). Against the replayed production stack the respective gains are 0.0455, 0.0211 and 0.0218. The larger gain at 50 matters for short candidate lists.

### What is released

Table 2 gives offline comparisons. The paper specifies the rationale training procedure, including a 0.9 probability of replacing the reasoning block with an empty one.

### Limitations the authors admit

Section 5 leaves hierarchical and open-vocabulary intents and adaptation to evolving catalogs open. Category anchors depend on the catalog used for training.

### Exact parts we can copy

For paper search, compare topic-specific query vectors with one vector at the same total candidate count. Track coverage at 50 and 100 and separately judge the final ranking.
