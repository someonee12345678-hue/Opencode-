# Retaining Truth while Correcting Errors: Pareto-Frontier Communication Topologies for LLM-Based Multi-Agent Systems

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16188) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16188). Results and release details are author-reported.

### Setup

The authors search for directed communication graphs that preserve initially correct answers and repair wrong ones. Across 12 datasets they compare choosing a graph before execution with ranking completed reasoning traces.

### Key numbers

On Qwen-2B, query selection scores 57.6% and trajectory ranking 66.0% (p. 7). The more useful comparison fixes the budget at 28 calls. Four ranked graphs score 63.5% against 48.4% for DMAD.

### What is released

The paper links <https://github.com/qingquan63/ReCo-MAS> and supplies the comparison schedules on p. 15.

### Limitations the authors admit

Table 2 accounts for the cost of running multiple graphs. A selector using only the question needs seven calls, so the headline accuracy gain comes with a different inference budget.

### Exact parts we can copy

In APCCS, save each initial vote and its revision. Count correct-to-wrong and wrong-to-correct transitions separately, then compare review schedules at equal call counts.
