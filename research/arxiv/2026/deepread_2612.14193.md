# Optimizing Tutor LLMs for Pedagogy While Maintaining Student Engagement

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14193) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14193). Results and release details are author-reported.

### Setup

EngagementRL trains tutors against simulated students and varies the reward for staying in the conversation. UserLM and OSIM let the authors check whether the reward behaves consistently across student populations.

### Key numbers

In the UserLM sweep, moving the weight from zero to 0.25 cuts quitting from 24% to 5% and leakage from 8.6% to 1.1%. Learning rises from 0.106 to 0.142. With OSIM, judged learning peaks at zero engagement weight (p. 9).

### What is released

The authors link <https://github.com/xueyan-lii/EngagementRL2026> and identify two tutor checkpoints on p. 2.

### Limitations the authors admit

A student can copy a disclosed answer from the dialogue. The appendix explains why a change in solve rate is a poor proxy for learning. The substitute judge measures a rubric.

### Exact parts we can copy

For prompt evaluation, score abandonment and premature disclosure alongside success. Repeat the weight sweep with a less cooperative simulated user before choosing a default.
