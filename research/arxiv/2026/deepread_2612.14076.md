# Evaluating Vector Search at Fixed Retrieval Quality: A Cross-Architecture CPU Benchmark of ANN Libraries

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14076) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14076). Results and release details are author-reported.

### Setup

The benchmark selects the fastest CPU search configuration whose development bootstrap lower bound retains 99% of exact-search ranking quality. It freezes the choice before testing. Sweet-ANN retrieves binary candidates and rescores them.

### Key numbers

The replication covers two new collections and three CPUs. The reported speedup over the development-selected rival is 1.45–2.83× across six tests. On p. 11, changing just the FAISS top-k implementation accelerates flat scanning 1.77×, illustrating baseline sensitivity.

### What is released

The authors identify the harness, adapters and grids under eval/benchmarks/hnsw-rivals/paper in <https://github.com/mrsladoje/sweet-search>.

### Limitations the authors admit

Section 8.1 limits the result to tested configurations. Passing a development threshold cannot guarantee equal held-out quality. The preloaded replication is post hoc.

### Exact parts we can copy

For local retrieval, freeze a per-library configuration on development queries. Publish held-out ranking loss with latency, CPU type, binding overhead and page-fault policy.
