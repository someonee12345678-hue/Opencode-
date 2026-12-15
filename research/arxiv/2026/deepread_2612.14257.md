# X-PEC

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14257) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14257). Measurements and release claims come from the authors.

### Setup

The authors compare nearest-neighbor graphs for paired embeddings. Leading directions of the difference between normalized Laplacians help locate which pairs contribute to a mismatch.

### Key numbers

The distributed corruption experiment varies affected clusters through 1, 2, 4, 8 and 16. The separate alignment evaluation on p. 9 finds near-zero instance retrieval for unseen language pairs even after spectral regularization.

### What is released

The paper describes six perturbations including translation swaps and local rewiring. I could not verify a code package.

### Limitations the authors admit

Page 9 says target-language anchors remain necessary for fine-grained retrieval. Improved subspace agreement alone leaves individual translations unresolved.

### Exact parts we can copy

Corrupt known pairs across increasingly many clusters and score localization against the injected IDs. Evaluate translation retrieval independently on untouched pairs.
