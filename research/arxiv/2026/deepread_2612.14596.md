# Geometric Signatures of Compounding Error in Sequential Recommendation

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14596) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14596). Measurements and release claims come from the authors.

### Setup

The author follows hidden representations after a counterfactual change to a recommendation sequence and compares local curvature across product domains.

### Key numbers

On p. 6 positive curvature occurs in 16.8% of Video Games context pairs, 26.6% of Movies & TV and 8.8% of Automotive. A single pooled threshold would hide that spread.

### What is released

Appendix E supplies supplementary analysis. I could not confirm a separate implementation.

### Limitations the authors admit

Section 6 warns that the tangent-space approximation can distort distance scales in the hyperbolic setting.

### Exact parts we can copy

Change one item in a fixed history, then log representation distance and rank loss at each later step. Calibrate alerts separately by domain.
