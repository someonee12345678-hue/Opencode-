# Hy-Embodied-Apexio-1.0: Always-On Perceptual Embodied X-agent for Interactive Operations

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13810) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13810). Results and release details are author-reported.

### Setup

The architecture lets a slower cognition tier cache goal tokens for a continuously running perception and action loop. The evaluation separates response speed from the ability to detect boundaries where the goal needs updating.

### Key numbers

Page 15 reports full loop times of 9.7, 20.6 and 34.9 ms for nano, small and medium. Goal-isolated forecasting detects 12/12 boundaries at a 0.10 standby margin, but those events span only two full trials.

### What is released

The report links <https://github.com/Tencent-Hunyuan/Hy-Embodied-Apexio-1.0> and details the controller interface and timing comparisons.

### Limitations the authors admit

The authors use an external low-level controller and a lightweight front end. Section 3 and the closing discussion distinguish that implementation from the proposed end-to-end cognition tier.

### Exact parts we can copy

For APCCS, cache a slow planner’s goal with a revision number. Measure how long a worker follows an outdated goal after a change, alongside ordinary loop latency.
