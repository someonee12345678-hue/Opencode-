# Skill-Routed Agentic Delegation for Tool-Integrated Visual Reasoning

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.11154v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.11154v1). Results and release statements below are the authors’ reports.

### Setup

SAGE gives an orchestrator up to five delegations. A worker gets its own 64K context and up to 15 reasoning and tool steps. A routed procedure guides local search and verification. The worker returns a compact report. Table 3 varies delegation and access to procedures separately with the same 9B model sizes.

### Key numbers

The four-benchmark AVG@8 macro score moves from 71.5 in A1 to 74.9 and 75.3 in the two single-component conditions and 77.7 in B2 with both. MVToolBench shifts from 36.0 to 48.5, compared with 84.8 to 86.8 on HR-4K. The average gain conceals substantial task variation.

### What is released

The paper links the [SAGE project](https://github.com/VoyageWang/SAGE). Appendix C provides prompts, skill descriptions and example trajectories. Appendix D discusses failures and recovery.

### Limitations the authors admit

The authors report weaker performance when a task requires complex program synthesis or global reasoning. A fixed model verifier gives binary agreement scores, leaving the quality of intermediate evidence outside that metric.

### Exact parts we can copy

Run a two-by-two APCCS test with shared or isolated context and with or without a written procedure. Keep the model and total tool budget fixed. Require a source locator in each report and score the report separately from final correctness.
