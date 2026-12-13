# Execution-Verified Multiagent Pipelines for Natural Language Visualization Code Generation

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13330) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13330). Results and release details are author-reported.

### Setup

The visualization pipeline isolates workers and checks chart programs through execution before delivery. The study compares the first program, eventual delivered output, semantic validity and cost against a baseline on VisEval.

### Key numbers

Table 5 shows the first program survives to delivery on 135/150 items versus 14/150. Mean executions fall from 3.06 to 1.16. With cached reads the framework costs $1.71 versus $0.50, but repricing at normal input rates reverses the order to $1.89 versus $2.14.

### What is released

The paper points to <https://github.com/arian47/execution-verified-multiagent-nl2vis> and reports delivery failures separately from execution counts.

### Limitations the authors admit

Page 8 reports 51.0 versus 9.3 seconds per item. Roughly two in five executed charts still violate chart requirements in both systems.

### Exact parts we can copy

For generated reports, run the chart and separately check its fields, aggregation and units against the request. Log cache hits alongside wall time and retries.
