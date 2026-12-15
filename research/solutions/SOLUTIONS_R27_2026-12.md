# R27 — Preserve the master, replace the workers

**Keep the authoritative copy outside every agent’s reach.** The working account holds replaceable derivatives. One private change record connects each derivative to its source and to the decision that allowed the work. The same record lets R26 resume a job without trusting chat history.

Research only · 15 December 2026 · [R0 §E](R0_inputs_2026-12.md). Each row is one repository decision. The design below specifies its acceptance conditions. Direct project and protocol checks only, no topic, organization, list or model collection sampled. Push dates and stars come from the linked prior [ledger](REPO_LEDGER_2026-12.csv) snapshots. Last commit means newest indexed GitHub commit by committer date across branches. Stable means an established usable core in this assessment, with integrations treated as alpha until tested. Allow MIT, Apache, BSD, MPL or ISC reuse subject to notices. Flag GPL family for ideas only, likewise unknown or missing licences. No outside code imported. Use existing hardware and free local execution only. No paid endpoints, subscriptions or automated use of chat websites.

## Six criteria and decisions

| Pick and decision | Real job | Runs or copyable / devices | Verified evidence | Licence | Stability / last commit / push / stars | Adds |
|---|---|---|---|---|---|---|
| Ollama · toolbox | Local inference | Laptop or owned server, phone client only | [Local-only mode](https://docs.ollama.com/faq) and [chat counters](https://docs.ollama.com/api/chat) | MIT, check weights separately | Stable core · [2026-12-15](https://github.com/ollama/ollama/commit/2f3f4b4dd77ea6a5f694e655442aa12a6d078db5) · Dec 13 2026 · 190034 | Replaceable local chat with measured prompt use |

| Pick | Baseline | Expected gain | Possible harm | Test to prove it | Status |
|---|---|---|---|---|---|
| Ollama local verifier | Author checks own draft | Independent challenge without uploading text | Shared model errors or exhausted RAM | Run distinct approved models sequentially on 20 synthetic pages with planted omissions, altered quotes and clean controls. Require every changed quote blocked and report missed omissions, false alarms, time and peak RAM | UNTESTED |

## Trust and recovery before inference

**K27 K28 K29 — two drives.** On the phone keep the master in owner-only storage outside the runner’s accessible profile, with a separate cloud account never signed into an AI client or worker environment. No shared links, inherited grants, sync folders or recovery credentials available to workers. The owner exports selected sanitized copies one way into the designated second working account. Pin that destination by verified account and folder identifiers in private configuration. Reject the old Drive, unknown destinations and account switches before any save. [Drive file scope](https://developers.google.com/workspace/drive/api/guides/api-specific-auth) narrows file access but cannot establish account separation. Test with synthetic files from the worker identity. Require master read, list and write denial, wrong-account rejection and a successful owner restore. If the runner can access both profiles, keep the master on a disconnected device until separated.

**K30 K31 K32 — one offline history.** Before each working edit append intent, then outcome, UTC time, sequence, job and parent IDs, agent alias, rule version, before/after digest and a private diff reference. Highlight changed spans on demand. Collapse repeated progress messages into counts. Reconcile unexpected cloud revisions against the manifest and quarantine gaps. Owner-side master edits need a separate owner-maintained receipt, with only opaque revision IDs crossing over. Give each agent the same compact event codes and project-specific pseudonyms. Keep the mapping private and count prompt tokens separately. Store pre-answered questions as versioned project JSON with scope, answer, evidence, reviewer and expiry. Read offline before asking, invalidate conflicting or expired answers and retain the previous revision. Replay two agents editing one revision and require one accepted edit, one conflict and a reconstructable timeline.

## Independence over time

**K11 K12 K13.** Put storage, search, inference and notifications behind small adapters with versioned [JSON](https://www.rfc-editor.org/rfc/rfc8259) messages over standard streams or HTTPS. Document each field, timeout, error and example. Require a second implementation or file-based fallback for each capability. Ship every release with an empty profile, sample project, pinned manifest and reversible migration. Test clean install, export, import and downgrade on a second machine without developer settings. Block release if an adapter swap changes the expected record.

**K14 K15 K16 K17 K18.** Archive upstream URL, licence, checksums, build instructions, test fixtures and the reason for every workaround. At years two and five rebuild from that archive and compare replacements on identical tasks. Every six months rerun the failure cases against eligible free alternatives. Retire a workaround only after independent review finds equal accuracy, privacy and recovery within the same resource cap. Use owned server first, laptop restore second and offline phone queue third. Test server loss mid-save, external editor rename, browser restart and a phone reconnect after an offline change. Compare restored hashes and require no duplicate operations. Keep online services optional and disable a route on quota exhaustion.

**K43.** [Phone runner](../../phone/phone_runner.py#L3058) checks Vancouver hours and last night. Replace admission with a work-arrival or completion event and a durable cursor per source. Change date-based search and same-night reconciliation together. Lease one batch, deduplicate by source revision, advance only after durable results and retry with bounded backoff. Preserve stop, review and merge controls. Defer on heat, low battery or rate limits and resume on recovery. Replay noon, midnight, duplicate notifications and a crash before acknowledgement. Require exactly one result per revision without waiting overnight.

## Document workflow

**K51 K52 K53.** Give the burner a disposable workspace with no preparation history, tools or write access to the project. Preview a plain-text export, remove metadata, verify the approved hash, destroy scratch and load only that export into a fresh permitted chat. Check for a synthetic marker from the previous session. Exclude deadlines, reminders and calendar actions. Generate search terms locally from abstract issues only. A person performs ordinary searches and selects permitted excerpts. No scraping, bulk retrieval or unattended site access.

**K54.** Keep the original private. Render the exact extracted text beside page and offsets, mark unreadable regions and log each extraction, transformation, claim and challenge. Compare quotations mechanically against the versioned extraction. Have a different local model read the source and claim independently before seeing the first verdict. Challenge omissions, negation and contrary passages. Hold disagreement, missing pages or uncertain OCR for source review. Two agreeing models can still share an error. Use local-only mode, block network egress and unload the first model before loading the second. If either model lacks suitable rights or exceeds half the device budget, keep the draft unverified. Never route legal work to DeepSeek or confidential material to Gemini.

**K55 K56.** Ship a blank source registry with official access instructions, permitted uses, free signup route where available and a manual import fallback. Credentials stay on the owner’s device. Disable sources requiring payment or prohibited automation. Before every step automatically load scoped answers, active restrictions and source revisions, record the memory version and commit verified updates after success. On missing memory rebuild from the private journal or pause. Restart with a stale answer and a different project selected, require no cross-project recall.

## Standing checks only

Snapshot at efb8a9f from [rules](../../AGENTS.md), [runner](../../phone/phone_runner.py), [workflows](../../.github/workflows/) and [kid helper](../../kid/llm/qwen4/README.md). Gray means satisfaction is unverified.

- K19 Red — protected merges still require the owner.
- K20 Gray — immediate chaining across every batch is unverified.
- K21 Partial — automated PR creation exists on selected paths.
- K22 Partial — only eligible changes merge automatically.
- K23 Gray — universal approved-bot enforcement is unverified.
- K24 Gray — uninterrupted operation through Claude limits is unverified.
- K25 Gray — consistent blocker handling across bots is unverified.
- K26 Partial — repository replies require next steps.
- K44 Gray — universal three-colour request tracking is unverified.
- K45 Partial — protected changes require review but some changes auto-merge.
- K46 Gray — end-to-end free lightweight legal execution is unverified.
- K47 Gray — simultaneous operation under one panel is unverified.
- K48 Gray — a universal half-capacity limit is unverified.
- K57 Partial — a helper exists but remote machine compatibility is unknown.
- K58 Gray — two isolated guided profiles are unverified.
- K59 Gray — frontier-assisted tuning with measured error reduction is unverified.
- K60 Gray — coverage of all three creative tasks is unverified.
- K61 Gray — monthly allowance and automatic merges together are unverified.
- K62 Gray — owner progress updates are unverified.

[Batch API ledger](REPO_LEDGER_R27_2026-12.csv)
