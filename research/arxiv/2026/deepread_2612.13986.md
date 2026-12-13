# MaxSim Is Not One Function: LIRK-Bench, a Benchmark of CPU Late-Interaction Kernels for ColBERT-Style Reranking

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13986) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13986). Results and release details are author-reported.

### Setup

LIRK-Bench replays captured token-level reranking calls on five CPUs. The authors separate exact float32 scoring from other numerical contracts and distinguish repeated warm calls from other operating conditions.

### Key numbers

For warm calls, the fastest exact float32 competitor takes 1.4–3.3 times the authors’ kernel time on Agent and 1.6–4.3 times on CodeSearchNet. The lead holds on only four of five CPUs on fresh BEIR calls (Table 5).

### What is released

Page 23 describes capture commands, split manifests and checksums. Page 30 locates per-machine speed, memory and concurrency tables in the analysis release.

### Limitations the authors admit

Section 7 confines the measurements to CPU reranking. Storage, network and query planning are outside the timed operation, and residual-coded inputs require another interface.

### Exact parts we can copy

Capture token lengths and candidate counts from local search. Replay the same calls under each precision contract and time the complete request separately.
