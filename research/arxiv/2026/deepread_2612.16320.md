# What Gets Lost in a Handoff?

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16320) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16320). Measurements and release claims come from the authors.

### Setup

The study compares generic and question-focused summaries of QASPER papers across six word budgets. A later reader must use the handoff to answer questions without reopening the paper.

### Key numbers

Page 5 reports retention rising from 30% to 61% for generic summaries as the budget grows from 96 to 256 words. Focused summaries rise from 12% to 25%. Figure 2 also shows shorter actual summaries and lower held-out F1 by handoff five.

### What is released

The authors link [handoff evaluation code](https://github.com/FabioZheng/handoff-information-reuse).

### Limitations the authors admit

The authors leave changing questions across successive handoffs open. The source restriction also rules out recovery by looking up omitted facts.

### Exact parts we can copy

Reserve space for reusable evidence alongside the current answer. At each transfer measure actual word count and score a hidden second question.
