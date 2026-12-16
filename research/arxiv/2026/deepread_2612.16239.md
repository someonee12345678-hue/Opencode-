# State-Grouped Task Memory and Repeated Reads

Codex reviewed the [full PDF](https://arxiv.org/pdf/2612.16239) on 2026-12-13. [arXiv record](https://arxiv.org/abs/2612.16239). Measurements and release claims come from the authors.

### Setup

After recent tool history clears, a batch agent can reread pages or recall archived observations at a cost. The study compares grouping records by state with retaining counts and tracks completion separately.

### Key numbers

Page 6 charges a failed run 160 calls. Under this convention grouping saves 37.4% in mean quality-adjusted calls against counts, with a reported interval of 13.2–51.7%. The failure charge affects the comparison.

### What is released

Ancillary code and data replay 366 trajectories, score matched decisions and regenerate the data for Figures 2 and 3.

### Limitations the authors admit

Page 4 limits the main test to one model and two synthetic workflow templates with 32 records. Other pagination instructions remain untested.

### Exact parts we can copy

Persist unread cursors, pending IDs and confirmed updates separately. Clear recent history mid-batch, inject a transient failure and count duplicate reads and premature stops.
