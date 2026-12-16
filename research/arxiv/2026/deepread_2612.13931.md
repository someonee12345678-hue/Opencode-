# A Text-Attentive GCN for Scholarly Paper Recommendation on the AMiner Citation Network

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13931) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13931). Results and release details are author-reported.

### Setup

The recommender combines citation-graph convolution with attention to paper text on an AMiner sample. It learns pseudo-labels and ranks candidates by embedding similarity, counting membership in the query’s cluster as relevance.

### Key numbers

Page 7 reports 92.2% pseudo-label validation accuracy, MRR 0.902, NDCG 0.927 and AUC 0.882. All four scores reward recovery of the clustering structure, so they give little independent evidence of usefulness to a reader.

### What is released

Section 4 identifies the first AMiner network release. The results include learning curves and a hyperparameter importance analysis.

### Limitations the authors admit

The conclusion leaves evaluation against held-out citations and user judgments to future work. A useful cross-topic reference can count as irrelevant under the cluster rule.

### Exact parts we can copy

For the paper library, hold out citation edges before training. Compare same-cluster retrieval with recovery of those references and inspect cross-topic misses.
