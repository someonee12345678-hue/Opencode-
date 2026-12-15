# NETSTOP: Network-Aware Test-Time Scaling for LLM Reasoning at the Edge

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.14117) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.14117). Results and release details are author-reported.

### Setup

NETSTOP monitors changes in decoding logits and step entropy on a Jetson gateway setup. It updates the decision to continue locally or escalate as link bandwidth changes.

### Key numbers

At 58% cloud use the policy trails cloud accuracy by about five points but gains 0.012–0.015 in the weighted utility (p. 6). Rechecking bandwidth gains 0.010–0.013 over a fixed threshold in the varying-link experiment (p. 8).

### What is released

The paper specifies the decision inputs, quantized local model, hardware and bandwidth comparison table (pp. 6–7).

### Limitations the authors admit

The utility calculation charges 0.003 per second and weights the cloud cost explicitly (p. 6). Its ordering depends on that pricing and on the measured device speeds.

### Exact parts we can copy

Replay local-server traces under several latency prices. Report raw accuracy, deadline misses and escalation share beside utility so a pricing change can be evaluated independently.
