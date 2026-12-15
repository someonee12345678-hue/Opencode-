# Toward Self-Evolving AI Agents: Wireless Digital Twins as Training Grounds

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13520) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13520). Results and release details are author-reported.

### Setup

The paper uses a wireless digital twin to test two paths for improving agents. One fine-tunes a student on scheduling experience. The other changes the instructions available at first submission.

### Key numbers

On 35 tasks with unseen placements, success rises from 11% to 69%. Resampling the nine executed placements together gives a descriptive gain interval of 37.8–74.1 points (p. 4). The separate 20-test instruction comparison rises from 45% to 75%, counting the interruption as failure (p. 5).

### What is released

Figure 1 sketches the training loop. The paper reports matched tests and explains the placement-level resampling procedure.

### Limitations the authors admit

Developers guided both studies. Page 3 explicitly leaves repeated learning from the student’s own experience open.

### Exact parts we can copy

For APCCS, compare an instruction revision and a model update on matched simulated tasks. Resample whole scenarios so repeated runs of one case do not inflate precision.
