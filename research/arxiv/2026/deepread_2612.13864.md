# Do Re-ranking Weights Selected on Interaction Logs Respect an Accuracy Budget? Evidence from KuaiRec

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13864) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13864). Results and release details are author-reported.

### Setup

The KuaiRec study tunes a diversity weight under a 2% ranking-loss budget. It compares choices from interaction logs with choices from dense labels and evaluates them on a separate set of densely observed users.

### Key numbers

On p. 12, calibrated reranking exceeds the budget for six of seven positive-trained models, with a worst loss of 23.7%. Maximal marginal relevance exceeds it for two of seven, peaking at 3.4%. The training data change which rule looks safe.

### What is released

Figure 1 specifies the user split and selection rule. Table 4 expands the analysis to 364 nonzero settings across 28 model and reranker pairs.

### Limitations the authors admit

The reference covers 1,411 selected users and 3,327 selected videos on one platform. The dense panel therefore represents a particular audience and catalog.

### Exact parts we can copy

Tune library diversity on usage logs, then judge a separate query panel with a common candidate pool. Record budget violations per retriever before averaging.
