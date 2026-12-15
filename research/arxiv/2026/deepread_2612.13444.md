# DoZero: Tiny Portuguese Embedding Models Trained from Scratch

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13444) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13444). Results and release details are author-reported.

### Setup

DoZero trains compact Portuguese encoders from scratch and evaluates both a pooled vector and token-level MaxSim scoring. Table 2 separates seven task families on MTEB-BR.

### Key numbers

At 1.5M parameters, switching from a single vector to MaxSim lifts retrieval from 40.0 to 50.2 and reranking from 36.8 to 45.0. Increasing size from 7.5M to 37.5M changes the overall macro score from 50.0 to 51.1. Scoring choice deserves its own comparison.

### What is released

The authors link <https://github.com/tardellirs/dozero-embed> and list three DoZero-Embed-PT checkpoints with ONNX exports on Hugging Face.

### Limitations the authors admit

Section 9 reports one training run per configuration and bootstrap intervals several points wide. The small macro difference cannot establish reliable scaling.

### Exact parts we can copy

For Portuguese library queries, compare pooled candidate retrieval followed by MaxSim reranking against pooled retrieval alone. Record index bytes and tail latency at the same candidate depth.
