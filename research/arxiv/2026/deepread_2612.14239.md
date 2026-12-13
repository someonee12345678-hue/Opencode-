# Knack

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14239) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14239). Measurements and release claims come from the authors.

### Setup

A small model reuses pretrained features for fixed option sets. For ranking, a shallow head fetches candidates before later layers score cached option states together.

### Key numbers

The ranking design on p. 44 fetches at layer 7 and scores 50 options through layers 8–23 in one pass. Across the classification, tagging and reranking comparison, the reported score rises from .491 to .683 with teacher labels and .769 with gold labels.

### What is released

Appendix H describes a planned open-code release. Licensed BioDEX terminology is excluded (p. 24).

### Limitations the authors admit

Throughput depends on hardware and quantization. The load test on p. 20 uses fractions of each system’s own saturation rate.

### Exact parts we can copy

Measure candidate recall before reranking and final accuracy after it. Replay the same arrival trace at a common absolute request rate to compare latency.
