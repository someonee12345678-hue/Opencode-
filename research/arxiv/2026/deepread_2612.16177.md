# Retrieving Surgical Experience: Video Foundation Models for Similar-Case Robotic Surgical Assistance

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16177) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16177). Results and release details are author-reported.

### Setup

The study embeds surgical video windows with video encoders and searches an index for similar prior clips. The encoder and distance ablations separate representation quality from the choice of search algorithm.

### Key numbers

FlatIP and FlatL2 usually differ by at most 0.01 in the reported scores (p. 4). A GPU takes about 1.2 seconds to represent a 30-second window (p. 6). Feature extraction dominates the search itself.

### What is released

Table I gives the BernBypass70 encoder comparison. The paper also describes window preparation and FAISS timing.

### Limitations the authors admit

The datasets cover few procedures and domains (p. 6). PCA also requires fitting on data, which weakens the claim that the whole pipeline needs no training.

### Exact parts we can copy

For local retrieval, time encoding and index lookup separately. Change the distance metric with embeddings held fixed before paying for a new index.
