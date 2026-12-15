# vMF-CLIP: Learning Hyperspherical Concentrations through Feature Norms

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15175v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15175v1). Results and release statements below are the authors’ reports.

### Setup

vMF-CLIP retains the direction of each image or text embedding and uses its norm to represent concentration. A probability product kernel scores pairs. The authors then vary concentration after training to test whether sharpening scores alone improves retrieval.

### Key numbers

Figure 3 shows recall at ten falling from 0.47 to 0.15 across bins as distributions flatten. Raising the density power from one to four reduces image-to-text entropy from 2.79 to 0.23 without improving recall. This intervention weakens a causal interpretation of the correlation.

### What is released

The authors link [vMF-CLIP code](https://github.com/ShotaSato01/vmf-clip). Appendix B describes the post-training intervention.

### Limitations the authors admit

Training uses 2.9 million CC3M pairs, mainly with ViT-B/32. The larger backbone and batch-1024 checks each use one seed.

### Exact parts we can copy

Before using retrieval entropy to trigger a fallback, plot recall by entropy bin on held-out queries. Rescale scores with the index frozen to see whether confidence can change independently of correctness.
