# Mission Control in the panel

The panel uses its own local metadata only; it does not connect to Mission Control
or import its code. Missing feeds are shown as unknown or not fed, not as zero.

| Mission Control screen or section | One panel location | Not yet fed |
| --- | --- | --- |
| Waiting for you / Approvals | Approvals; Conductor → pending approvals | External reviews, merge and hold controls |
| Log viewer | Logs | External workflow and phone logs |
| Projects | Projects: queue jobs and ledger activity grouped by recorded target repository, with state counts | Unrecorded repository names, external PRs, merges, project intake and updates |
| Bots | Bots: nodes, lane switches, capabilities and limitations | External bot histories and metrics |
| Fix-it | Fix-it: stalled nodes and lanes, failed runs and failed queue jobs | External CI details, repair attempts and diagnosis |
| Conductor | Conductor: routing decisions, approvals and action outcomes | External conductor state and controls |
| Builder | Bots and Queue | Builder-specific external activity and done-checks |
| Research | Bots and Queue | Research-specific external activity |
| Phone | Nodes and Bots | External phone job history |
| Folder Agent | Nodes and Bots | Folder Agent diagnostics |
| Local models | Bots and Usage | External benchmarks |
| Flow / agent map | Flows: local flow editor and available run states; Conductor: routing decisions | External agent handoffs and flow graphs |
| Owner, architect and GitHub PRs | Approvals, Projects and Morning report | External merges, architect activity and PR history |
| Timeline | Logs and Morning report | External handoffs, milestones and full timeline |
| Jobs | Queue and Projects | Jobs not present in the panel queue |
| Health | Health; Nodes for heartbeat health | Worker probes, pass rates and cooldowns |
| Context | Context | Context usage, savings and task splits |
| Welcome / Help and prior-art lookup | Existing panel screens | Mission Control help and prior-art feed |

Lane switches and re-queues request approval; they do not run on request. After
approval an optional locally supplied callback may perform the action. Without
one, the approval says **not connected yet**. Approvals are held in the existing
in-memory inbox; audit events are written to the configured routing ledger, or
kept in the in-memory log when no ledger is configured.
