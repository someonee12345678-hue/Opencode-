# Cooperation Bench: Tools Are Easy, People Are Hard

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15271v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15271v1). Results and release statements below are the authors’ reports.

### Setup

Cooperation Bench places an agent in a fictional company with simulated colleagues and replicated office tools. Each task runs three times. Every criterion must pass in every run for the task to count toward the reliability score.

### Key numbers

The leading model, GPT-6.2 Astra, passes 57.3% of individual runs but solves only 38.7% of tasks on all three attempts. Failure categories can overlap within a run. An agent can both omit a notification and act before obtaining necessary information.

### What is released

The authors publish [25 tasks](https://huggingface.co/datasets/ScaleAI/cooperation-bench) and reserve 50 for private evaluation. Appendix E describes the public set.

### Limitations the authors admit

Section 6 notes that the colleagues follow scripted briefs and can reply unusually quickly. The alternative colleague model was tested with just one agent. The authority and disclosure rules reflect a single fictional organization.

### Exact parts we can copy

In simulated team tasks, score requesting missing input, notifying affected roles and waiting for required approval separately. Report the share of individual passes and the share of tasks passing every repeat.
