# GraphGit: A Robotic Manipulation System with Scene-Graph Memory and Checkable World Modeling

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.13192) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.13192). Results and release details are author-reported.

### Setup

GraphGit records changes to scene relationships and uses that history to check intermediate goals. The study compares seven simulated tasks and a physical BinFill setup, including variants that restrict what history reaches the planner.

### Key numbers

With simulator updates, mean success reaches 66.5% versus 23.0% for the baseline. Restricting the history prompt to observable information leaves 58.2% versus 33.0%. Removing the graph drops success to 10.3% (p. 4).

### What is released

The paper illustrates the event log and specifies the RoboMME executor and physical camera setup. It identifies GroundSG as an existing checkpoint.

### Limitations the authors admit

The simulation reads privileged state. Restricting the prompt still leaves that update source in place. Page 5 identifies persistent tracking during occlusion as unresolved.

### Exact parts we can copy

For APCCS, test event history with perfect state updates and again using only changes inferred from tool output. Measure errors in the stored state separately from planning errors.
