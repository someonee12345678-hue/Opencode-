# A novel Toulmin knowledge graph framework for addressing ill-posed problems in geology: controlled experimental evaluation

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16149) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16149). Results and release details are author-reported.

### Setup

The authors answer sedimentology questions with increasingly structured evidence. Adding graph context to retrieved passages and then adding claims with supporting spans isolates the value of each layer.

### Key numbers

On p. 6, passage retrieval lifts evidence quality from 1.95 to 2.58 while correctness stays at 2.27. Adding the graph raises correctness to 2.60. With claims it reaches 2.98 and the error rate falls from 60% for passages to 35%.

### What is released

The authors report releasing code, prompts and derived claim records (p. 2). The records connect 1,470 claims to 2,144 spans.

### Limitations the authors admit

One model judge scores 40 questions across 47 documents in a single domain. Eight questions per category give little precision for comparing categories (p. 7).

### Exact parts we can copy

For research cards, attach each claim to a passage and separately grade factual accuracy, evidence and coverage. Check whether extra citations hide omitted qualifications.
