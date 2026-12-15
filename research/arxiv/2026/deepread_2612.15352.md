# Robot Daily Exam: Benchmarking Self-Improving Robot-Use Agents in Daily Work

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.15352v1) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.15352v1). Results and release statements below are the authors’ reports.

### Setup

Robot Daily Exam carries physical state across subtasks within a simulated workday. Notes and reusable code persist across days. The authors vary memory and whether workplace constraints are disclosed initially. They also compare a simulated user’s judgment with checks on physical state.

### Key numbers

The memory comparison reports gains of 2.7% for GPT-6.2 Astra and 13.2% for DeepSeek V4.1 Flash. Initial disclosure helps on day one, but the hidden-constraint condition overtakes it over days 6–10. The simulated user overcredits completion even though overall model rankings track physical checks.

### What is released

The paper links the [benchmark repository](https://github.com/tapeo-ai/robot-daily-exam). Table 8 documents the observation and interaction interface.

### Limitations the authors admit

The limitations section explains that the benchmark measures the model and its general-purpose coding harness together. Changing the organization of visual memory or packaging motor skills could alter rankings.

### Exact parts we can copy

Compare fresh and persistent workspaces across a fixed series of synthetic tasks. Keep early and late scores separate. Check final files against explicit requirements independently of the agent’s progress reports.
