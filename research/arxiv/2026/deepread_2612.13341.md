# EvoSkillQA: Failure-Driven, Regression-Gated Evolution of Web Question Answering Skill Libraries

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13341) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13341). Results and release details are author-reported.

### Setup

EvoSkillQA converts recurring web-answering failures into edits to reusable skills. It checks proposed changes against earlier examples before promotion and compares the resulting library with static and ungated variants.

### Key numbers

Across 19,872 completed matched queries, machine-judged pass rises from 85.80% to 90.22% (p. 7). Against ungated updates the gain is 2.97 points on 19,855 pairs (p. 8). The different denominators matter when attributing gains to the gate.

### What is released

Page 13 restricts raw data access. The authors describe authorized examples, aggregates or a separately built public set as possible release material.

### Limitations the authors admit

The longitudinal work covers 40 high-coverage skills. The 20,000-query audit uses machine judgments, with human agreement measured on smaller samples.

### Exact parts we can copy

For the prompt optimizer, pair every proposed edit with a failing example and older cases it must preserve. Group paraphrases together for uncertainty estimates and log incomplete pairs.
