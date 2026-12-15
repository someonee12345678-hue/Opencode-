# Taxonomy-Augmented Synthetic Training Improves Dense Candidate-Job Retrieval

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.17026) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.17026). Measurements and release claims come from the authors.

### Setup

The study fine-tunes EmbeddingGemma-300M with ESCO-derived examples and compares ranked candidates against source and base encoders using five model judges.

### Key numbers

ESCO won 1,121 jobs (48.4%) by three-of-five vote. Page 18 reports a mean@20 advantage of 0.06–0.12 over Source. A higher mean can coexist with fewer than half of outright wins.

### What is released

The training recipe is described. Proprietary Portuguese job texts, candidate index and applicant-tracking pairs cannot be distributed.

### Limitations the authors admit

Section 4.7 reports no human labels. Arm identifiers resolve 5–43 ties per judge and systematically favor some arms.

### Exact parts we can copy

Randomize anonymous arm order, preserve ties and publish per-query score differences. Validate a stratified sample with human relevance judgments.
