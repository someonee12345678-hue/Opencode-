# SOLUTIONS R7 — One plan for the ten input batches

Start with privacy and exact quotes. Then check worker health and resume interrupted work. Defer new interfaces until the same tasks pass offline. These are proposed trials, with no authority to deploy or merge.

## How the products fit together

**APCCS** routes an explicit build request through a health check, then a capability threshold, then a quota check. Keep one gateway. Borrow fallback logic from R1. R9 chooses a tier and R10 can veto an unhealthy route. R11 keeps a short pointer to R2 memory. R6 records the failed step for a limited retry.

**UCLRCDE** keeps the source local. Redact before export, retrieve dated passages, verify the exact text, then show the answer. R3 measures retrieval loss. R4 handles evidence. A match alone cannot establish current authority. Hold an uncertain answer for review.

**Phone and laptop** share a short saved task. Start offline on the laptop. Keep an on-device queue when it disconnects. For the child profile, separate storage and require an explicit build request before dispatch.

**Folder Agent** reads only a selected folder, proposes a change and waits for approval. Use the local inference route for offline work. No automated web-chat sign-in.

**Corolla OBD** stays separate from the build queue. Test the decoder with recorded synthetic responses. Hardware compatibility remains open.

## Fifteen trials in priority order

Impact comes first, then dependencies and estimated effort. Use invented data and existing hardware at no subscription cost. Recreate the idea if platform support, API terms or licence limits block use. No dataset rights assumed. See the commit table for official sources and stability.

Rank | Input and job | Pick | Added capability | Free trial | Effort
---|---|---|---|---|---
1 | R4 · P6 D15 F12 | Simpler-Systems/simpler-legal | keep invented names out of exported text | Compare redacted and original answers offline | medium
2 | R4 · P2 D9 F8 | igorsaevets/krokai-law | catch a one-word change in a quote | Compare exact spans before display | small
3 | R10 · N13 D5 | thebiltheory/canary-guard | identify a failing route without blocking a healthy one | Replay fixed probes before dispatch | small
4 | R1 · P7 D4 D12 F1 | decolua/9router | recover a capped job without billing | Model fallback locally inside the current gateway | medium
5 | R11 · P9 N12 N14 | big0lives/codex-task-pointer | resume at the next unfinished milestone | Read one saved task pointer before loading history | small
6 | R2 · D16 D11 | Gentleman-Programming/engram | recall the right decision after switching workers | Retrieve a scoped note via the pointer | medium
7 | R3 · P3 D1 D2 | NVIDIA/RULER | recover a fact buried in the middle of a long file | Vary position at fixed length on laptop | small
8 | R9 · D3 D14 | NVIDIA-NeMo/Switchyard | select the lowest tier that passes the rubric | Replay recorded scores locally after the canary | medium
9 | R8 · N11 | aurelio-labs/semantic-router | keep a casual chat out of the build queue | Run a local intent check before routing | medium
10 | R6 · P10 N1 | openlit/openlit | trace a failure to the right worker | Store step timings locally without prompt text | medium
11 | R5 · P1 P8 P11 D18 | ggml-org/llama.cpp | finish a short answer offline | Start on laptop then measure a small phone model | medium
12 | R4 · D8 D10 | bhubbard/opencite | flag a superseded authority | Test treatment edges on fictional dated decisions only | large
13 | R4 · F10 F11 D17 | jhpyle/docassemble | skip irrelevant questions without losing required fields | Prototype one interview on laptop | large
14 | R8 · P5 D7 | arifdhamani/storyforge-qa | catch a missing acceptance condition | Turn an invented story into a keyed local test | small
15 | R5 · OBD | eltonvs/kotlin-obd-api | decode a saved diagnostic response | Replay invented frames offline before considering hardware | medium

## What still needs building

Use a local counter and cache for P4. Build the Canadian authority and calendar fixtures before relying on D8 or F10. For D6, replay a misleading final message. For D13, measure time to the first useful line. For P12, prove the local runtime before training. N2–N7 need a clean offline runner test with current dependencies, time zones and a single worker lease. For N8–N10, separate external text from instructions and keep approval and credential entry with the Owner.

Beyond the original requests, combine one synthetic health probe with a restore drill. Compare the recovered task pointer to the last confirmed milestone before resuming.

## Verification scope

R1–R6 and R8–R11 contributed 621 ledger entries. On 15 December the GitHub metadata snapshot passed 525 entries through the repository, push date and exact SPDX checks. The 96 remaining entries stay in the evidence file for investigation. A matching licence alone does not prove fitness. [Row results](REPO_LEDGER_VERIFIED_2026-12.csv) retain the original decisions. Run `python research/solutions/verify_ledger.py` with GitHub CLI access to refresh.


## Paired quality checks by pick
Each row is a separate experiment. Use ten invented examples with an answer key, including two cases where the feature should do nothing. Keep model, prompt and device fixed. For a design reference, test a local prototype. Count a result only when the saved output matches the key and no private data leaves the device.

### Keep invented names out of exported text

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
Simpler-Systems/simpler-legal | P6;D15;F12 | Chat can propose steps from pasted text but cannot enforce local isolation. | More correct completions | Identity leakage | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Catch a one-word change in a quote

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
igorsaevets/krokai-law | P2;D9;F12 | Chat can propose steps from pasted text but cannot inspect the original file. | More correct completions | False assurance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Identify a failing route without blocking a healthy one

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
thebiltheory/canary-guard | N13 D6 | Chat can propose steps from pasted text but cannot probe a live route. | More correct completions | False alarms | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recover a capped job without billing

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
decolua/9router | N12,F1 | Chat can propose steps from pasted text but cannot dispatch or retry it. | More correct completions | Duplicate work | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Resume at the next unfinished milestone

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
big0lives/codex-task-pointer | R11-1 | Chat can propose steps from pasted text but cannot control context eviction. | More correct completions | Lost instructions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recall the right decision after switching workers

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
Gentleman-Programming/engram | R2-1 | Chat can propose steps from pasted text but cannot operate the phone or its storage. | More correct completions | Stale decisions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Recover a fact buried in the middle of a long file

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
NVIDIA/RULER | P3,D1,D2 | Chat can propose steps from pasted text but cannot verify unseen passages. | More correct completions | Missed qualifiers | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Select the lowest tier that passes the rubric

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
NVIDIA-NeMo/Switchyard | R9-1 | Chat can propose steps from pasted text but cannot benchmark the tiers. | More correct completions | Wrong escalation | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Keep a casual chat out of the build queue

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
aurelio-labs/semantic-router | R8-1 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Trace a failure to the right worker

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
openlit/openlit | R6-1 | Chat can propose steps from pasted text but cannot observe the test environment. | More correct completions | Extra maintenance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Finish a short answer offline

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
ggml-org/llama.cpp | P11-MoE | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Flag a superseded authority

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
bhubbard/opencite | D8;D10 | Chat can propose steps from pasted text but cannot inspect the original file. | More correct completions | False assurance | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Skip irrelevant questions without losing required fields

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
jhpyle/docassemble | F10 | Chat can propose steps from pasted text but cannot validate the calendar independently. | More correct completions | Missed exceptions | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Catch a missing acceptance condition

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
arifdhamani/storyforge-qa | R8-3 | Chat can propose steps from pasted text but cannot enforce the project boundary. | More correct completions | Unwanted prompts | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED

### Decode a saved diagnostic response

Pick | Requirement | Baseline | Expected gain | Possible harm | Test to prove it | Status
---|---|---|---|---|---|---
eltonvs/kotlin-obd-api | OBD | Chat can propose steps from pasted text but cannot measure device resources. | More correct completions | Battery drain | Run the same ten tasks with and without this pick. Pass at ≥9 correct and ≥1 more than chat. | UNTESTED


## Commit evidence and maturity
Default branch checked 2026-12-15. Maturity is a planning estimate. Stable means a commit in the past year plus either a year of history or a latest full release tagged v1 or higher. Alpha means limited history or uncertain continuity. Archived projects count as abandoned. These labels do not certify releases.

Pick and commit evidence | last commit | Maturity | Licence at check | Local path
---|---|---
[arifdhamani/storyforge-qa](https://github.com/arifdhamani/storyforge-qa/commit/5ff0b6c34c757e42eab9b23702bf7de17c86e79e) | last commit: 2026-12-04 | alpha | MIT | Independent local prototype
[aurelio-labs/semantic-router](https://github.com/aurelio-labs/semantic-router/commit/ec0bc63c5e295babf3bed6b627098b25fb6ef0d5) | last commit: 2026-12-08 | stable | MIT | Independent local prototype
[bhubbard/opencite](https://github.com/bhubbard/opencite/commit/cfa499577a5f29490ff9daa438206e39a92c3a6c) | last commit: 2026-11-09 | alpha | MIT | Independent local prototype
[big0lives/codex-task-pointer](https://github.com/big0lives/codex-task-pointer/commit/7d9ef12c81a789cd1cd52fcd311be6bc0c1eb0f5) | last commit: 2026-10-16 | alpha | MIT | Independent local prototype
[decolua/9router](https://github.com/decolua/9router/commit/44e0aa4ffabc1ea8665b12a5de2a5bfb127a9cfd) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[eltonvs/kotlin-obd-api](https://github.com/eltonvs/kotlin-obd-api/commit/eee761c0b70b3e4ae2689d66a9a9b80caf2ba37b) | last commit: 2026-11-03 | stable | Apache-2.0 | Independent local prototype
[Gentleman-Programming/engram](https://github.com/Gentleman-Programming/engram/commit/b5356a1b067972a932628d686f9b0f6cfd3b1294) | last commit: 2026-12-13 | stable | MIT | Independent local prototype
[ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp/commit/08c00f2becc85024ef5cb4d705e402bf9a65b0a0) | last commit: 2026-12-15 | stable | MIT | Independent local prototype
[igorsaevets/krokai-law](https://github.com/igorsaevets/krokai-law/commit/58af8500350a51f6bd0c3f5a2062d05c78bf870e) | last commit: 2026-12-15 | alpha | MIT | Independent local prototype
[jhpyle/docassemble](https://github.com/jhpyle/docassemble/commit/1313b8db4cb899a096768e7e9e36348fa91097be) | last commit: 2026-12-12 | stable | MIT | Independent local prototype
[NVIDIA-NeMo/Switchyard](https://github.com/NVIDIA-NeMo/Switchyard/commit/d8e4f54385c205a47426a0a40e72fd3c7f30007f) | last commit: 2026-12-15 | alpha | Apache-2.0 | Independent local prototype
[NVIDIA/RULER](https://github.com/NVIDIA/RULER/commit/db43f92ff634bbce1c33d1fb15858aec4bba509a) | last commit: 2026-11-03 | stable | Apache-2.0 | Independent local prototype
[openlit/openlit](https://github.com/openlit/openlit/commit/c5e46fec20e33741b143ff0399962fb752729bc2) | last commit: 2026-12-11 | stable | Apache-2.0 | Independent local prototype
[Simpler-Systems/simpler-legal](https://github.com/Simpler-Systems/simpler-legal/commit/24447bd2b9445cfe725698dd0a477b4ee45e42a8) | last commit: 2026-10-11 | alpha | Apache-2.0 | Independent local prototype
[thebiltheory/canary-guard](https://github.com/thebiltheory/canary-guard/commit/b2b0d7362ca86424e96e48fb44d95e6061f54365) | last commit: 2026-06-27 | alpha | MIT | Independent local prototype
