# B6 · What to fix after the merges

**Week ending 12 December 2026.** Fresh review on **13 December 2026 UTC**. That is the access date for every link, diff, run and issue here. [Assignment](https://github.com/someonee12345678-hue/Opencode-/issues/543) · [scope](https://github.com/someonee12345678-hue/Opencode-/issues/537). All recommendations are for review. No live changes.

**Fix the entry points first.** The scheduled Conductor can finish successfully without running its new checks. Its other job imports the module, but the legacy gate checks out too little of it. Test the actual scheduled command and sparse checkout before spending time on another reviewer model.

| Scope | Result | Read first |
|---|---|---|
| 22 merged changes | 8 PASS, 12 FAIL, 2 UNSURE | A1 for dispatch and review permissions, A2 for privacy, [A3](#audit-a3) for recovery, A4 for installation and handover |
| 16 builder jobs | 3 PASS, 8 FAIL, 5 UNSURE | S1 and S2 give replacement text for all 16. Keep the three jobs on hold. |
| [Four repositories](#failed-runs) | 274 of 2,656 runs qualified | C1 separates 33 groups and identifies where the cause remains unknown. |
| Nine pull requests | Two already merged. Of the other seven, merge two, fix two first and close three. | V1 and V2 give an advisory verdict for each head. |

## How to read the audit

* The A and S numbers refer to [apccs](https://github.com/someonee12345678-hue/apccs). V numbers refer to [Opencode-](https://github.com/someonee12345678-hue/Opencode-). Compared against apccs `067223f` and Opencode- `6f4b5b1`. Source lines refer to the linked historical revision unless marked current. Bare Python module names are under `code/`.
* Compared the merged changes, original requests, tests and GitHub checks. PASS means the implementation and relevant checks support the requested behavior. FAIL means a concrete mismatch, even if fixed later. UNSURE means a live dependency, authority or integration still needs proof. CI is the historical head check. No deployments, real credentials or live repairs were tested.
* **Separate delivery check.** Every PR titled “Codex CI” in A1–A4 has only a generic implementation link and draft note in its description. Where the task required a particular title, test summary, replacement list or per-instruction record, that paperwork **fails** even on a functional PASS. A green check cannot prove who authorized a protected edit. See the [builder rules](https://github.com/someonee12345678-hue/apccs/blob/067223f/AGENTS.md) and [review rules](https://github.com/someonee12345678-hue/Opencode-/blob/6f4b5b1/AGENTS.md).
* Across the diffs I found no clear live credential or real case record to report. A manual screen can miss sensitive material. Keep local-only material off remote workers, keep children off Gemini and owner-only models, exclude DeepSeek from legal work and provide an eligible backup or a visible safe hold. Legacy OpenCode routes are historical only. The 12 December update supersedes the older Gemini fallback in the wording jobs. See the [research map updates](https://github.com/someonee12345678-hue/Opencode-/issues/411) and the repository rules. No reactivation is proposed.

## A1 · [#432](https://github.com/someonee12345678-hue/apccs/issues/432)

| PR and merge | Request | Result | CI | Main finding |
|---|---|---|---|---|
| [#431](https://github.com/someonee12345678-hue/apccs/pull/431) [`3153d14`](https://github.com/someonee12345678-hue/apccs/commit/3153d14bf44aa7265d14c8a97e2ed759692bb8b0) | [#415](https://github.com/someonee12345678-hue/apccs/issues/415) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48996059486/job/150701414250) | A long unbounded read can slip through. Private input needs a positive check. |
| [#414](https://github.com/someonee12345678-hue/apccs/pull/414) [`58432e5`](https://github.com/someonee12345678-hue/apccs/commit/58432e52bc4212bd63d66d1cf80d4735f47457eb) | [#402](https://github.com/someonee12345678-hue/apccs/issues/402) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48919965612/job/150456425056) | The default reviewer can cross the legal routing boundary. |
| [#413](https://github.com/someonee12345678-hue/apccs/pull/413) [`6d32ed7`](https://github.com/someonee12345678-hue/apccs/commit/6d32ed7b009b034b91fda09aaecaa732c091785d) | [#399](https://github.com/someonee12345678-hue/apccs/issues/399) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48879305016/job/150316310087) | The scheduled path exits before the scan. |
| [#407](https://github.com/someonee12345678-hue/apccs/pull/407) [`268dbd8`](https://github.com/someonee12345678-hue/apccs/commit/268dbd882fa6e9b3ad7e49d4d00c504509225f88) | PR scope | UNSURE | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48879045115/job/150315499106) | Factory mechanics exist. Adoption across repositories is unproved. |
| [#412](https://github.com/someonee12345678-hue/apccs/pull/412) [`27f48a2`](https://github.com/someonee12345678-hue/apccs/commit/27f48a2c7e61010ad20143f59860d978f375cfe5) | [#391](https://github.com/someonee12345678-hue/apccs/issues/391) | PASS | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48877881470/job/150311321904) | The follow-up fixes cap handling and the support subtotal. |
| [#404](https://github.com/someonee12345678-hue/apccs/pull/404) [`4348280`](https://github.com/someonee12345678-hue/apccs/commit/4348280b52671a7fcc99454ea374971348ca6995) | [#391](https://github.com/someonee12345678-hue/apccs/issues/391) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48872023672/job/150290774981) | Two accounting and retry defects were subsequently fixed by #412. |

### [#431](https://github.com/someonee12345678-hue/apccs/pull/431) · FAIL

- **1.** Both pre-use hooks invoke the script in `.claude/settings.json:3–5`.
- **2.** The size, media, short ranges, simple shell commands and off switches are covered. In `apccs2_shunt.py:63–65`, offset alone defaults to a permitted limit. Test offset 1 without a limit on a 1,000-line file and require a bounded range.
- **3.** Numbered input, structured response, local outline, cache and usage events exist. `apccs2_bulk_reader.py:182–201` infers privacy from names and patterns. A neutral filename containing a child profile can still qualify for the remote chain. Require affirmative public classification and free eligibility, else local only.
- **4.** The skill distinguishes bulk questions from exact edits.
- **5.** No writer mode added.
- **6.** Fake worker, mixed private input, cache and hook tests exist. Add the two cases above. The savings target has no live measurement.

### [#414](https://github.com/someonee12345678-hue/apccs/pull/414) · FAIL

- **PB-1-01.** Route records fix capabilities and validate provider, repository and date.
- **PB-1-02.** Marker parsing preserves order and skips unrelated text.
- **PB-1-03.** Status derives from ordered evidence and the PR link.
- **PB-1-04.** Failure categories and visible detail are separate.
- **PB-1-05.** Request building checks target, paths and sensitive strings. It sends nothing.
- **PB-2-01.** Defaults and overrides are separate.
- **PB-2-02.** Provider aliases prevent a same-provider review.
- **PB-2-03.** Confirmed reviewers precede unknowns, with pending as fallback. `apccs2_review_router.py:53–80` lacks a content classification input. An OpenAI build can select DeepSeek before merge on legal work.
- **PB-2-04.** Request previews support four channels. Guard both selection and rendering at lines 90–107 with a legal fixture and a permitted independent fallback.
- **PB-2-05.** Bound SQLite inserts and an oldest-first pending list are present. The four new files match the scope. No bridge was exercised.

### [#413](https://github.com/someonee12345678-hue/apccs/pull/413) · FAIL

- **1.** Needs, lane supply and four verdicts exist at `apccs2_job_fit.py:75,135,157`. Rules cover unavailable routes, owner-only models and legal restrictions.
- **2.** Tool discovery and reported phone tools are separate. Unknown availability is distinct from a confirmed gap.
- **3.** Both preflights, comments, labels and scoring are wrapped, but `apccs2_conductor.py:730–731` exits before lines 1112–1176. Current `.github/workflows/conductor.yml:41` and staged `runner/conductor.yml:45` still call the script directly. #443 added a test and notes. Exercise the actual workflow command with a fake scan and expect exactly one call (#416).
- **4.** `apccs2_fit_scan.py:40–113` looks for existing research and limits new work. Replace retired dispatch with the active queue.
- **5.** Gap logging is in lines 226–245. Verify a repeat against the live entry point.
- **6.** Fake coverage and a CLI exist. Import-only tests miss the exit above. **Current reproduction** at apccs `067223f` on 13 December. Run `python3 test_apccs2_job_fit.py` under `code/`. In an isolated export of code, plan and AGENTS.md all 16 pass. Beside Opencode- `6f4b5b1`, 11 of 16 error with `KeyError` in [lane_supply](https://github.com/someonee12345678-hue/apccs/blob/067223f/code/apccs2_job_fit.py#L146-L152). The [relative lookup](https://github.com/someonee12345678-hue/apccs/blob/067223f/code/apccs2_kid_models.py#L10-L11) finds a [different inventory shape](https://github.com/someonee12345678-hue/Opencode-/blob/6f4b5b1/phone/llm/qwen4/models.json). Test both layouts and block unverified restricted routes without crashing the whole scan.
- **7.** Label reconciliation depends on the unreachable tick.
- **8.** The handoff describes the verdicts. Treat rollout as pending.

### [#407](https://github.com/someonee12345678-hue/apccs/pull/407) · UNSURE

- Scope comes from the PR, with #398 and #399 related. The Dockerfile pins its base, and the factory uses isolated steps, retries and classifies failures.
- The bounded repair loop tracks signatures, switches lanes and checks history at `apccs2_factory.py:517–599`. Test repeated signatures across separate jobs with persisted history.
- The template still has a floating factory reference at `factory/templates/factory.yml:23`. Pin the reviewed revision in each consumer and prove history survives a clean runner. A template and APCCS CI alone cannot establish deployment everywhere.

### [#412](https://github.com/someonee12345678-hue/apccs/pull/412) · PASS

- **1.** `apccs2_gemini_harness.py:1398–1412` distinguishes a model maximum from budget clipping before increasing a cap.
- **2.** Lines 1515–1552 include support calls in the total. Two new tests cover the regressions. Keep the retired provider out of dispatch.

### [#404](https://github.com/someonee12345678-hue/apccs/pull/404) · FAIL

- **1.** The standard-library transport, configurable limits, schema checks, injectable fetch, free-tier private-data block and safety stop exist. At merge, `apccs2_gemini_harness.py:1401–1404` treated an omitted limit as zero. Line 1541 omitted support costs.
- **2.** The harness test module has 24 test methods including request and response fixtures. The two gaps above needed follow-up coverage.
- **3.** CLI modes and external output locations are present in `scripts/gemini_harness_run.py`.
- **4.** The handoff includes source notes. Exact parity with every historical reference setting remains unverified. No duplicate fix for #412.

## A2 · [#433](https://github.com/someonee12345678-hue/apccs/issues/433)

| PR and merge | Request | Result | CI | Main finding |
|---|---|---|---|---|
| [#390](https://github.com/someonee12345678-hue/apccs/pull/390) [`50ca588`](https://github.com/someonee12345678-hue/apccs/commit/50ca5881f9a7e8e40907a67459ef1f4e51fffe37) | [#387](https://github.com/someonee12345678-hue/apccs/issues/387) | PASS | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48832150675/job/150149131978) | The sibling directory fixes the regression from #385. |
| [#385](https://github.com/someonee12345678-hue/apccs/pull/385) [`4d59498`](https://github.com/someonee12345678-hue/apccs/commit/4d59498ca934f8a0644ec99b81d42500b8b6029e) | [#382](https://github.com/someonee12345678-hue/apccs/issues/382) | FAIL | [Frozen failure](https://github.com/someonee12345678-hue/apccs/actions/runs/48751282814/job/149867385302) | Merged red. The new folder violated a fixed file list. |
| [#389](https://github.com/someonee12345678-hue/apccs/pull/389) [`a162652`](https://github.com/someonee12345678-hue/apccs/commit/a162652e215147322b36219d308a8f0a8dbb6132) | [#386](https://github.com/someonee12345678-hue/apccs/issues/386) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48816833907/job/150094688102) | A failed job can publish raw diagnostic text. |
| [#379](https://github.com/someonee12345678-hue/apccs/pull/379) [`a420a33`](https://github.com/someonee12345678-hue/apccs/commit/a420a333f21e84b69350cce31892a95e815b5989) | [#376](https://github.com/someonee12345678-hue/apccs/issues/376) | PASS | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48724468054/job/149778516817) | The combined intake change clears the reported suite failures. |
| [#380](https://github.com/someonee12345678-hue/apccs/pull/380) [`aa694c2`](https://github.com/someonee12345678-hue/apccs/commit/aa694c2f19e13bc4e34e579819e5abf7c61f33dd) | [#377](https://github.com/someonee12345678-hue/apccs/issues/377) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48725705441/job/149782568345) | The child guard accepts incomplete lane metadata. |
| [#373](https://github.com/someonee12345678-hue/apccs/pull/373) [`e2e9d46`](https://github.com/someonee12345678-hue/apccs/commit/e2e9d46c6a60eed9a511960db2b15077986c2d08) | [#372](https://github.com/someonee12345678-hue/apccs/issues/372) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48721825188/job/149769817360) | A displayed drift count does not put a failing lane in cooldown. |

### [#390](https://github.com/someonee12345678-hue/apccs/pull/390) · PASS

- **1.** Moved the sample to `web/mission_panels/`. `apccs_mission_server.py:2460` resolves the sibling while retaining the panel URL.
- **2.** Updated the guidance and added a sibling-path regression at `test_apccs2_mission_panels.py:116`. The client URL stays valid.
- **3.** The discovery and failure isolation tests remain. Both this and #385 touch protected AGENTS.md. Owner authorization is a separate check.

### [#385](https://github.com/someonee12345678-hue/apccs/pull/385) · FAIL

- **1.** Package discovery, ordered data, action checks and broken-panel handling have fixtures.
- **2.** Dynamic registration and sorted rendering exist, but `web/mission/panels/about-this-build.js:1` adds a directory the web test rejects. See the failed check and #387.
- **3.** Existing panels stayed in place.
- **4.** Guidance was added in a protected file. Require an owner-reviewed path for such edits.
- **5.** The build sample exists. Test the real directory and a broken sample together. #390 already corrected the path.

### [#389](https://github.com/someonee12345678-hue/apccs/pull/389) · FAIL

- **1.** The standalone CLI detects commands, requires the suite marker, retries a clean checkout, resumes or starts fresh, bounds repair rounds and emits JSON. `tools/ci/codex_fix_loop.py:117–123,149–152` writes or returns raw tails. Protect these before publishing any blocked report. Lines 127–128 also report skipped tests as green.
- **2.** `tools/ci/README.md:24–32` maps results to PR labels. Keep unsanitized output out of descriptions and use a protected-file review for tools.
- **3.** The fake runner covers detection, resume, retry, cap, blocked and JSON paths. Add a synthetic sensitive diagnostic and no-test fixture. No live credential leak observed.

### [#379](https://github.com/someonee12345678-hue/apccs/pull/379) · PASS

- **1.** The combined head carries intake, project, capability and harness modules. The original annotation exception does not recur in the linked suite. Do not infer a specific shadowed symbol from the earlier error alone.
- **2.** The Roblox helpers at `apccs2_roblox_harness.py:33,47` and the readability checks pass.
- **3.** Owner-only entries are excluded at `apccs2_kid_models.py:38`, covered by `test_apccs2_self_building.py:220`. Keep a separate deny for prohibited providers even with a stale allowlist.

### [#380](https://github.com/someonee12345678-hue/apccs/pull/380) · FAIL

- **1.** Legal filters, lock date, restricted work, cooldowns, cheapest capable rank and escalation exist. `apccs2_router.py:41–54` checks two boolean flags but misses the inventory representation `access=owner-only` and has no independent child/Gemini veto. Test both on an accidentally allowlisted lane and require no route if no safe choice remains.
- **2.** The decision log uses time, digest, length and bounded preview (lines 118–130). Suppress the preview for sensitive input.
- **3.** Filter and cost tests pass but do not prove these combinations. Retire the old lane defaults before reuse.

### [#373](https://github.com/someonee12345678-hue/apccs/pull/373) · FAIL

- **1.** Rule extraction, evidence checks and a lower-of-two verdict exist. The judge is optional. Check endpoint eligibility for legal material before enabling it at `apccs2_donecheck.py:380–382`.
- **2.** Merge checks invoke assessment. The repair issue is deduplicated at lines 412–431. Test that a consumer actually takes it and that a partial result with no named gap is handled.
- **3.** Child mode avoids the remote judge and provides digest wording.
- **4.** Lines 304–326 compute a summary from records. There is no durable write to the lane monitor from this path. Feed each reviewed head once and assert the next dispatch avoids an alarmed lane.
- **5.** The mission server reads comments for the dashboard at lines 2234–2251. Partial, failed and complete fixtures cannot establish the missing feedback path.

<a id="audit-a3"></a>

## A3 · [#434](https://github.com/someonee12345678-hue/apccs/issues/434)

| PR and merge | Request | Result | CI | Main finding |
|---|---|---|---|---|
| [#369](https://github.com/someonee12345678-hue/apccs/pull/369) [`4b4fe72`](https://github.com/someonee12345678-hue/apccs/commit/4b4fe729488a514bafa9a9a9bc82e0228aa8886b) | [#361](https://github.com/someonee12345678-hue/apccs/issues/361) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48686053613/job/149648985969) | Health probes need an actual monitored client and a complete checkout. |
| [#348](https://github.com/someonee12345678-hue/apccs/pull/348) [`dad2399`](https://github.com/someonee12345678-hue/apccs/commit/dad2399275535ae97860f6d67eccd4de117ad2f8) | [#340](https://github.com/someonee12345678-hue/apccs/issues/340) | PASS | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48683514484/job/149640238661) | The requested port and tests landed. The old routing is now stale. |
| [#360](https://github.com/someonee12345678-hue/apccs/pull/360) [`b5c64e8`](https://github.com/someonee12345678-hue/apccs/commit/b5c64e84db9ac3cb109c796d102d56bc86023e6a) | [#354](https://github.com/someonee12345678-hue/apccs/issues/354) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48682489588/job/149636667839) | The revert request failed against real GitHub. |
| [#351](https://github.com/someonee12345678-hue/apccs/pull/351) [`213b3d4`](https://github.com/someonee12345678-hue/apccs/commit/213b3d412a5c678582508c0cf260ef949ee054d1) | [#349](https://github.com/someonee12345678-hue/apccs/issues/349) | PASS | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48641208585/job/149490935846) | The pulled state uses commit ancestry. |
| [#344](https://github.com/someonee12345678-hue/apccs/pull/344) [`c96ed74`](https://github.com/someonee12345678-hue/apccs/commit/c96ed741dab661decac54287217b8656f818c9fe) | [#339](https://github.com/someonee12345678-hue/apccs/issues/339) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48636463045/job/149474058268) | The guard still depended on the failing event. |
| [#343](https://github.com/someonee12345678-hue/apccs/pull/343) [`c15f52a`](https://github.com/someonee12345678-hue/apccs/commit/c15f52a7236d8e3af1ce4e68c1a54a4c5dc5292f) | [#338](https://github.com/someonee12345678-hue/apccs/issues/338) | PASS | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48636458538/job/149474044861) | The original milestone and wait behavior is covered. Refresh the workers. |

### [#369](https://github.com/someonee12345678-hue/apccs/pull/369) · FAIL

- **1.** The scheduler and tiny probe types exist at `apccs2_canary.py:78–109`. In `apccs2_conductor.py:720,730–731,1015` the CLI constructs the ordinary client and exits early. Importing alone still leaves the monitored-client condition false.
- **2.** Drift and cooldown checks are implemented in the adapter, and the drift module credits the original. Test an alarm through the same client the scheduler uses.
- **3.** Session markers are created and checked at `apccs2_context.py:102–117`. Confirm loss survives a restart and triggers recovery.
- **4.** Preparation and splitting exist. The import at `apccs2_conductor.py:1006` breaks the legacy sparse gate (#396). Test both launch paths.
- **5.** Dashboard and fixtures exist. Require a fake live tick that leaves a health row and split history, even when all external models are unavailable.

### [#348](https://github.com/someonee12345678-hue/apccs/pull/348) · PASS

- **1.** Diagnosis, patch checks, protected tests and verification outcomes map to the vendored materials. Attribution and licences stay in the tree.
- **2.** `apccs2_fixit_ci.py:46–172` parses and filters jobs. Repository workflow fixtures cover the supported subset.
- **3.** Trimming and fallback are separate from the parser. No uncredited third-party block was apparent.
- **4.** The historical profile order is explicit at `apccs2_fixit_repair.py:24–32`. **Current gap** — both profiles still mention retired OpenCode there. Require a local child-safe fallback and alert if it cannot run.
- **5.** The attempt ledger and panel carry outcome and cost. Tests at `test_apccs2_fixit_loop.py:35–237` cover flakiness, changed tests, replay, profiles and cost. No end-to-end paid or remote run required.

### [#360](https://github.com/someonee12345678-hue/apccs/pull/360) · FAIL

- **1.** Staged guard and same-repository rules cover changed code, protected paths, removed tests and non-builder paths.
- **2.** The title, path summary and undo are in `apccs2_automerge_rules.py:576,688–689`.
- **3.** Time window, same-head guard, revert creation, retest and owner card exist. The real request at `apccs2_conductor.py:798–804` failed for #385. See #396. Keep main blocked, preserve a redacted error and prepare one reviewed revert if the mutation fails. Mock coverage at `test_apccs2_conductor.py:368–498` missed this.
- **4.** The Conductor path and legacy path both exist. The legacy file list at `runner/auto-merge-gate.yml:58–64` later fell behind imports. Test the deployed checkout after every new dependency.

### [#351](https://github.com/someonee12345678-hue/apccs/pull/351) · PASS

- **1.** The shared header and cached offline labels are implemented in `web/mission/versions.js:4–20`.
- **2.** Runner reports and the bridge heartbeat have separate readers at `apccs2_mission_versions.py:55–90`. A missing report cannot prove freshness.
- **3.** Lines 39–46 check whether the checkout contains the merge before showing pulled.
- **4.** Demo and server tests exercise current, behind and offline. Physical phone display was not independently tested.

### [#344](https://github.com/someonee12345678-hue/apccs/pull/344) · FAIL

- **1.** Branch, protected paths, checks, STOP, hold, child profile and daily count are checked before a conditional squash.
- **2.** Waiting reasons are recorded through `apccs2_automerge_rules.py:232,306`.
- **3.** Successful merges get an undo note.
- **4.** Replacement numbers are parsed and processed at lines 97–118.
- **5.** `runner/apccs-guard.yml:18` and `runner/auto-merge-gate.yml:20` retain the target event. Unit tests for the decisions cannot prove startup. Compare the zero-job receipts below and test a trusted-base alternative before enabling either path (#392).

### [#343](https://github.com/someonee12345678-hue/apccs/pull/343) · PASS

- **1.** `plan/MILESTONES.md:8–16` defines planned, active and stop-after rows.
- **2.** Route selection and tick at `apccs2_conductor.py:587,611` handle waits, STOP, completion, child filtering and duplicate claims.
- **3.** Ledger reuse is exercised at `test_apccs2_conductor.py:297`.
- **4.** The staged timer, merged-PR and completed-test events are present. Update the old OpenCode dispatch at `apccs2_conductor.py:446,521–550` before use.
- **5.** The panel and session-bound pause and resume have fixtures at `test_apccs2_conductor.py:339`. Later appended wrappers have a separate launch failure (#413).

## A4 · [#435](https://github.com/someonee12345678-hue/apccs/issues/435)

| PR and merge | Request | Result | CI | Main finding |
|---|---|---|---|---|
| [#342](https://github.com/someonee12345678-hue/apccs/pull/342) [`94a4889`](https://github.com/someonee12345678-hue/apccs/commit/94a4889cb320cd8bb7a1d4a801c848fd068252c8) | [#341](https://github.com/someonee12345678-hue/apccs/issues/341) | PASS | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48626304488/job/149437841244) | Missing timezone data no longer prevents startup. |
| [#336](https://github.com/someonee12345678-hue/apccs/pull/336) [`9f02952`](https://github.com/someonee12345678-hue/apccs/commit/9f0295296b1aaa16f5f752ff579baaf5af57ee50) | [#335](https://github.com/someonee12345678-hue/apccs/issues/335) | UNSURE | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48622827230/job/149425474061) | The module cap is fixed. The historical branch choice is unproved. |
| [#330](https://github.com/someonee12345678-hue/apccs/pull/330) [`b0ef771`](https://github.com/someonee12345678-hue/apccs/commit/b0ef7712ab830dbde478ce72e599b3bb0519f9c0) | [#327](https://github.com/someonee12345678-hue/apccs/issues/327) | FAIL | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48609972562/job/149379317465) | The combined tree is green, but the requested replacement record is absent. |
| [#319](https://github.com/someonee12345678-hue/apccs/pull/319) [`e868c72`](https://github.com/someonee12345678-hue/apccs/commit/e868c72ca515b6ec774593e641be5329d76a473d) | [#317](https://github.com/someonee12345678-hue/apccs/issues/317) | PASS | [Frozen success](https://github.com/someonee12345678-hue/apccs/actions/runs/48579946082/job/149270633380) | The local dashboard has a fallback when GitHub is unavailable. |

### [#342](https://github.com/someonee12345678-hue/apccs/pull/342) · PASS

- **1.** System zone, packaged data and warning plus fixed fallback are in `apccs2_timezone.py:22–49`.
- **2.** The events and MCP consumers use the helper. A real local HTTP startup test simulates missing data at `test_apccs2_timezone.py:52`.
- **3.** Installation guidance covers exact zone data. Keep the fixed-offset warning visible for historical timestamps.

### [#336](https://github.com/someonee12345678-hue/apccs/pull/336) · UNSURE

- **1.** The head includes the fix-it work. The final tree alone cannot establish which moving branch was newest at start.
- **2.** `apccs2_fixit.py` and its updated imports avoid the capped glob. The linked frozen suite passed.
- **3.** The rule is at `AGENTS.md:23`. This was a protected edit, so confirm owner authorization in the merge record.
- **4.** The title and requested pasted suite summary are missing from the PR. Use the linked CI receipt.

### [#330](https://github.com/someonee12345678-hue/apccs/pull/330) · FAIL

- **1.** Bot management, setup, prior art, help and welcome assets landed together. Verify branch ancestry before crediting every earlier batch.
- **2.** The suite passed with the extended web file list. No change to frozen core files was evident.
- **3.** The PR body, lines 1–3, has no required test summary.
- **4.** It lacks the requested title and replacement list for #325, #326, #323 and any batch 3 PR. Reconstruct the record from the merge parents before closing anything as replaced.

### [#319](https://github.com/someonee12345678-hue/apccs/pull/319) · PASS

- **1.** The dashboard reads multiple lanes and keeps a timestamped cache at `apccs_mission_server.py:894–922`.
- **2.** The web assets add lane, flow and waiting views with local times.
- **3.** Demo mode has a no-GitHub fixture at `test_apccs_mission_server.py:497`.
- **4.** The local server and static assets do not need a new build dependency. Stale and sign-in states are exercised at lines 442–480.
- **5.** The README and startup script cover setup. Live device usability remains unmeasured.

## S1 · [Wording check #436](https://github.com/someonee12345678-hue/apccs/issues/436)

**Header check passed on all 16 issues.** The target below is the repository actually named above the first divider. Keep that line first. These are replacement sentences for the risky or ambiguous steps. Preserve the other acceptance checks. Treat a retired lane in a historical log as data only. Use an approved, available, free fallback in the same data class. If none exists, save progress and alert immediately.

| Job | Target | Result and problem | Proposed wording |
|---|---|---|---|
| [#415](https://github.com/someonee12345678-hue/apccs/issues/415) | apccs | FAIL · already merged, remote privacy and unbounded ranges | “Patch #431. An offset with no limit counts as the remaining file. Only send positively classified public text to an enabled free reader. Use a local outline otherwise. Test a long offset-only read and a neutral filename with synthetic private text. Assert zero remote calls.” |
| [#416](https://github.com/someonee12345678-hue/apccs/issues/416) | apccs | FAIL · deployment still pending | “Stage the import-based scheduled command with its flag intact. Use a fake runner to execute that exact command. Assert one scan, one tick and no live write. Record the deployed workflow revision after owner review.” |
| [#417](https://github.com/someonee12345678-hue/apccs/issues/417) | apccs | UNSURE · closed, timing and concurrency | “Verify the deployed workflow against #444. Record event, eligibility and dispatch times. Recheck the job lease after the label delay. Two simultaneous events must start one eligible job. Simulate ten minutes idle and require one alert, its fallback and a recovery update.” |
| [#418](https://github.com/someonee12345678-hue/apccs/issues/418) | Opencode- | FAIL · retired workflow | “Drop the OpenCode trigger and token request. Apply priority and hold checks to the active queue. Claim each job once across phone and event workers. With two free slots and three jobs start two, then admit one on completion. A failed claim must produce no dispatch.” |
| [#420](https://github.com/someonee12345678-hue/apccs/issues/420) | apccs | UNSURE · counts can overlap | “Use seven complete UTC days. Deduplicate by repository and run ID, retain attempt separately, assign one primary cause and optional tags. Show cancellations, empty jobs and unreadable evidence separately. Replay the same week twice and expect unchanged counts.” |
| [#421](https://github.com/someonee12345678-hue/apccs/issues/421) | apccs | FAIL · uncertain reachability and credentials | “Treat missing evidence as unknown. Never dismiss a leak or an unanalysed dependency. Stop the affected route, switch to a clean eligible backup and notify the owner immediately. Test a revoked synthetic credential and assert that no value appears in logs or cards.” |
| [#422](https://github.com/someonee12345678-hue/apccs/issues/422) | apccs | FAIL · retired entries and conflicting rules | “Review #451 first. Disable all OpenCode entries, including fallbacks. A hard block wins over any grant. An ask without a reviewer pauses only that tool. Test a conflicting override, an unknown tool and a drifted runtime policy.” |
| [#423](https://github.com/someonee12345678-hue/apccs/issues/423) | apccs | FAIL · actor attribution | “Treat unverified markers and shared-account actions as unknown. Join actor, run, revision and merge event. Separate author, approver and merger. Test a forged trailer and an unavailable run. Store no raw log or message text.” |

## S2 · [Wording check #437](https://github.com/someonee12345678-hue/apccs/issues/437)

| Job | Target | Result and problem | Proposed wording |
|---|---|---|---|
| [#424](https://github.com/someonee12345678-hue/apccs/issues/424) | apccs | UNSURE · missing data and denominators | “Use all known input plus output tokens, including failed attempts, divided by passed jobs in the same measured cohort. Never double-count cached input. Report coverage and unknowns. Require five comparable measured jobs per lane and no ratio for zero passes. Historical OpenCode receipts are read-only.” |
| [#426](https://github.com/someonee12345678-hue/apccs/issues/426) | Opencode- | UNSURE · profile isolation and rollout | “Use synthetic profiles in every age band. Hold out gate prompts from training. Reject a safety regression or a cross-profile read in either direction. If local evaluation is unavailable, keep the last verified version and notify the parent. No child data goes to a cloud judge.” |
| [#428](https://github.com/someonee12345678-hue/apccs/issues/428) | Workflows | FAIL · diagnostics may disclose sensitive output | “Classify sign-in, push, PR, workflow-permission and phone connectivity failures separately. Show the operation, sanitized reason and run link only. Hold protected changes for the owner. Test fake credentials, missing permissions and a dry run with no remote writes.” |
| [#429](https://github.com/someonee12345678-hue/apccs/issues/429) | Workflows | UNSURE · protected changes and unknown features | “Record the installed CLI version and feature listing. Apply a supported setting to initial, resumed and repair runs. Require both explicit opt-in and a recorded six-pair gain for that task kind. Test absent feature, missing receipt and default-off behavior. Route changes through owner review.” |
| [#430](https://github.com/someonee12345678-hue/apccs/issues/430) | Opencode- | FAIL · Do list after first divider and obsolete fallback | “Move the divider below Checks. Reconcile the existing feeder first. Claim the oldest eligible batch once. On a stale claim, alert and hand off its checkpoint to the current authorized backup. Never dispatch Gemini or OpenCode. Replay two events and expect one claim and one usage receipt.” |
| [#419](https://github.com/someonee12345678-hue/apccs/issues/419) | Opencode- | PASS · existing hold is correct | “Keep on hold. Do not restart OpenCode. Transfer only the request-size, cooldown and zero-spend regression fixtures to active route tests. A simulated oversized request must never reach the provider.” |
| [#425](https://github.com/someonee12345678-hue/apccs/issues/425) | Opencode- | PASS · existing hold is correct | “Keep on hold. Extract the least-privilege tool matrix for #422 only. Verify that a review job cannot write or spawn workers. Generate no OpenCode configuration.” |
| [#427](https://github.com/someonee12345678-hue/apccs/issues/427) | Opencode- | PASS · existing hold is correct | “Keep on hold. Do not run the retired comparison. Any future replacement trial must use two authorized free harnesses, identical starting commits and redacted task fixtures, and publish missing runs separately.” |

<a id="failed-runs"></a>

## C1 · [Failed runs #438](https://github.com/someonee12345678-hue/apccs/issues/438)

**274 distinct runs qualified out of 2,656.** Queried the [runs API](https://docs.github.com/en/rest/actions/workflow-runs) by creation day, 6–12 December inclusive UTC, 100 per page. Checked the [jobs API](https://docs.github.com/en/rest/actions/workflow-jobs) for every run, including successful and skipped ones. Counted each run once with its latest observed result. Of the 274, **161 had no jobs**, including the 18 action-required runs. Those 161 overlap conclusion counts. The zero-job flag alone proves neither a test failure nor its cause.

| Repository | Inspected | Failure | Startup failure | Cancelled | Action required with no jobs | Included | Of which zero jobs |
|---|---:|---:|---:|---:|---:|---:|---:|
| apccs | 1149 | 38 | 65 | 18 | 0 | 121 | 76 |
| Opencode- | 1364 | 85 | 0 | 21 | 18 | 124 | 81 |
| Workflows | 138 | 21 | 0 | 7 | 0 | 28 | 4 |
| deepseek-phone-bridge | 5 | 1 | 0 | 0 | 0 | 1 | 0 |

Use the first matching category below. Failed steps and log signatures localize failures. Multiple messages may coexist. UNSURE identifies unresolved root causes. Coverage numbers link to open apccs work at review time. #420 covers counting only. Links to restricted repositories need access and contain no log extracts.

| Repository | Evidence and cause | Runs | Example | Fix coverage |
|---|---|---:|---|---|
| Opencode- | Ask the case-law engine · cancelled during a job · UNSURE why | 1 | [48410921151](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48410921151) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| Opencode- | Factory · failed before a job ran, UNSURE why | 5 | [48880458122](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48880458122) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| Opencode- | Factory · waiting for approval | 7 | [48900459333](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48900459333) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| Opencode- | Gemini inventory triage · cancelled during a job · UNSURE why | 1 | [48981123402](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48981123402) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| Opencode- | Gemini inventory triage · scoring step failed, UNSURE why | 2 | [48729202436](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48729202436) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| Opencode- | Muse feeder · cancelled before jobs · UNSURE why | 19 | [49042659973](https://github.com/someonee12345678-hue/Opencode-/actions/runs/49042659973) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| Opencode- | PR tests · failed before a job ran, UNSURE why | 39 | [48673060897](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48673060897) | [#397](https://github.com/someonee12345678-hue/apccs/issues/397) |
| Opencode- | PR tests · status reporting failed, UNSURE why | 1 | [49043149405](https://github.com/someonee12345678-hue/Opencode-/actions/runs/49043149405) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| Opencode- | PR tests · waiting for approval | 11 | [48649834253](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48649834253) | [#397](https://github.com/someonee12345678-hue/apccs/issues/397) |
| Opencode- | Retired worker · quota or throttling in log | 17 | [48607585276](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48607585276) | [#419](https://github.com/someonee12345678-hue/apccs/issues/419) · held |
| Opencode- | Retired worker · request too large in log | 9 | [47620930752](https://github.com/someonee12345678-hue/Opencode-/actions/runs/47620930752) | [#419](https://github.com/someonee12345678-hue/apccs/issues/419) · held |
| Opencode- | Retired worker · timeout or cancellation signal, UNSURE why | 12 | [48653281913](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48653281913) | [#419](https://github.com/someonee12345678-hue/apccs/issues/419) · held |
| Workflows | Build or publish step failed, UNSURE why | 2 | [49006183650](https://github.com/someonee12345678-hue/Workflows/actions/runs/49006183650) | [#428](https://github.com/someonee12345678-hue/apccs/issues/428) |
| Workflows | Codex CI · cancelled before jobs · UNSURE why | 4 | [48642876222](https://github.com/someonee12345678-hue/Workflows/actions/runs/48642876222) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| Workflows | Codex sign-in · cancelled during a job · UNSURE why | 3 | [48433404901](https://github.com/someonee12345678-hue/Workflows/actions/runs/48433404901) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| Workflows | Phone connectivity check did not confirm a change | 8 | [48598414941](https://github.com/someonee12345678-hue/Workflows/actions/runs/48598414941) | [#428](https://github.com/someonee12345678-hue/apccs/issues/428) |
| Workflows | Publish and sign-in refresh failed | 1 | [48599761688](https://github.com/someonee12345678-hue/Workflows/actions/runs/48599761688) | [#428](https://github.com/someonee12345678-hue/apccs/issues/428) |
| Workflows | Push failed, UNSURE which permission | 1 | [48875344036](https://github.com/someonee12345678-hue/Workflows/actions/runs/48875344036) | [#428](https://github.com/someonee12345678-hue/apccs/issues/428) |
| Workflows | Sign-in restore failed | 8 | [47719396078](https://github.com/someonee12345678-hue/Workflows/actions/runs/47719396078) | [#428](https://github.com/someonee12345678-hue/apccs/issues/428) |
| Workflows | Usage exhausted | 1 | [48861610707](https://github.com/someonee12345678-hue/Workflows/actions/runs/48861610707) | [#428](https://github.com/someonee12345678-hue/apccs/issues/428) |
| apccs | APCCS guard · startup rejection, no jobs · UNSURE why | 47 | [48650928353](https://github.com/someonee12345678-hue/apccs/actions/runs/48650928353) | [#392](https://github.com/someonee12345678-hue/apccs/issues/392) |
| apccs | APCCS tests · cancelled during a job · UNSURE why | 7 | [48636947206](https://github.com/someonee12345678-hue/apccs/actions/runs/48636947206) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| apccs | Auto-merge gate · cancelled before jobs · UNSURE why | 1 | [48729145139](https://github.com/someonee12345678-hue/apccs/actions/runs/48729145139) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| apccs | Auto-merge gate · startup rejection, no jobs · UNSURE why | 18 | [48638341419](https://github.com/someonee12345678-hue/apccs/actions/runs/48638341419) | [#392](https://github.com/someonee12345678-hue/apccs/issues/392) |
| apccs | Conductor · cancelled before jobs · UNSURE why | 4 | [48729145218](https://github.com/someonee12345678-hue/apccs/actions/runs/48729145218) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| apccs | Jules builder · cancelled before jobs · UNSURE why | 6 | [48616495588](https://github.com/someonee12345678-hue/apccs/actions/runs/48616495588) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| apccs | Missing context module during sparse import | 24 | [48879615949](https://github.com/someonee12345678-hue/apccs/actions/runs/48879615949) | [#396](https://github.com/someonee12345678-hue/apccs/issues/396) |
| apccs | Revert request failed | 2 | [48832603776](https://github.com/someonee12345678-hue/apccs/actions/runs/48832603776) | [#396](https://github.com/someonee12345678-hue/apccs/issues/396) |
| apccs | Suite · annotation error | 4 | [48648326764](https://github.com/someonee12345678-hue/apccs/actions/runs/48648326764) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| apccs | Suite · fixed web folder list | 3 | [48598971853](https://github.com/someonee12345678-hue/apccs/actions/runs/48598971853) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| apccs | Suite · module cap | 2 | [48619674969](https://github.com/someonee12345678-hue/apccs/actions/runs/48619674969) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| apccs | Suite · other assertions, UNSURE root cause | 3 | [48860020124](https://github.com/someonee12345678-hue/apccs/actions/runs/48860020124) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |
| deepseek-phone-bridge | Factory · factory step failed, UNSURE why | 1 | [48873702796](https://github.com/someonee12345678-hue/deepseek-phone-bridge/actions/runs/48873702796) | [#420](https://github.com/someonee12345678-hue/apccs/issues/420) · no specific open fix confirmed |

**Uncovered work for triage.** Record the cancellation initiator and superseding run where available. Preserve a redacted failure code for factory, scoring and status reporting. Compare the same SHA before retrying and prove an approval wait cannot be counted as a passing check. For the suite failures, verify the already merged fixes before filing duplicates.

<details>
<summary>Run IDs in the same groups, for reconciliation</summary>

- Opencode- · Ask the case-law engine · cancelled during a job · UNSURE why — 48410921151
- Opencode- · Factory · failed before a job ran, UNSURE why — 48880458122, 48920110452, 49000237136, 49001491276, 49003262372
- Opencode- · Factory · waiting for approval — 48890973582, 48894793397, 48900459333, 48904694472, 48914076914, 48955301194, 49004172783
- Opencode- · Gemini inventory triage · cancelled during a job · UNSURE why — 48981123402
- Opencode- · Gemini inventory triage · scoring step failed, UNSURE why — 48729202436, 48920040316
- Opencode- · Muse feeder · cancelled before jobs · UNSURE why — 49039654317, 49039654468, 49039792511, 49039793419, 49039797345, 49039963358, 49039964950, 49039965706, 49042649323, 49042650597, 49042651421, 49042652522, 49042653503, 49042654634, 49042655855, 49042656754, 49042657637, 49042658773, 49042659973
- Opencode- · PR tests · failed before a job ran, UNSURE why — 48176051131, 48187512243, 48196507019, 48206795553, 48215024310, 48223702286, 48243468156, 48243956856, 48321697977, 48370967810, 48387135171, 48397924269, 48432462569, 48452282557, 48476558711, 48488641867, 48496700952, 48529477762, 48606801175, 48630367690, 48648713285, 48673060897, 48683121061, 48692351766, 48701055612, 48725347517, 48729864201, 48730058337, 48730406377, 48730548980, 48731718517, 48736215557, 48737790022, 48783995093, 48880458162, 48920110427, 49000237276, 49001491269, 49003262300
- Opencode- · PR tests · status reporting failed, UNSURE why — 49043149405
- Opencode- · PR tests · waiting for approval — 48649834253, 48710253710, 48717036151, 48868156584, 48890973584, 48894793489, 48900459410, 48904694512, 48914076928, 48955301259, 49004172774
- Opencode- · Retired worker · quota or throttling in log — 48237989342, 48237996991, 48237997763, 48245112268, 48249591603, 48259078985, 48280516676, 48354542918, 48374314614, 48374361078, 48508643390, 48565612472, 48594966845, 48607585276, 48727051651, 48920207988, 48971290895
- Opencode- · Retired worker · request too large in log — 47620930752, 47749308084, 47861494644, 47874606704, 47921352243, 48224374822, 48237993628, 48291693709, 48334028603
- Opencode- · Retired worker · timeout or cancellation signal, UNSURE why — 48269383260, 48314467320, 48354606017, 48400588360, 48434930364, 48453915508, 48498623525, 48531198969, 48542169594, 48553480275, 48581607661, 48653281913
- Workflows · Build or publish step failed, UNSURE why — 48996064133, 49006183650
- Workflows · Codex CI · cancelled before jobs · UNSURE why — 48598030110, 48599592793, 48608986938, 48642876222
- Workflows · Codex sign-in · cancelled during a job · UNSURE why — 48430083068, 48431332713, 48433404901
- Workflows · Phone connectivity check did not confirm a change — 48434429573, 48434595901, 48459492351, 48459730914, 48469860689, 48470096857, 48597456347, 48598414941
- Workflows · Publish and sign-in refresh failed — 48599761688
- Workflows · Push failed, UNSURE which permission — 48875344036
- Workflows · Sign-in restore failed — 47617714150, 47680705376, 47719396078, 47775010693, 47935757682, 48037411895, 48184901584, 48279037041
- Workflows · Usage exhausted — 48861610707
- apccs · APCCS guard · startup rejection, no jobs · UNSURE why — 48459068147, 48579946143, 48598971126, 48600464085, 48605349592, 48607792147, 48609972672, 48619675167, 48622827217, 48626303319, 48631910577, 48634431221, 48636455315, 48636455979, 48637488850, 48638333059, 48641208473, 48643234544, 48645842651, 48648326574, 48650928353, 48682485623, 48683511495, 48686053410, 48687230168, 48708637793, 48721823705, 48724467918, 48725705313, 48751282351, 48816833714, 48817784423, 48832146602, 48860019886, 48872014651, 48873632859, 48874732858, 48876560151, 48877856560, 48877881158, 48878706322, 48879304600, 48919965394, 48996059414, 49029754098, 49031922709, 49036556945
- apccs · APCCS tests · cancelled during a job · UNSURE why — 48636947206, 48683839024, 48729123300, 48729132572, 48830094831, 48878709664, 49039324782
- apccs · Auto-merge gate · cancelled before jobs · UNSURE why — 48729145139
- apccs · Auto-merge gate · startup rejection, no jobs · UNSURE why — 48638341419, 48682484385, 48682487294, 48721418121, 48721825215, 48729118618, 48729126344, 48821216260, 48830080167, 48830116228, 48830147605, 48860588995, 48906944454, 48994453587, 48998595776, 49039300491, 49039318209, 49039336510
- apccs · Conductor · cancelled before jobs · UNSURE why — 48683839278, 48729133199, 48729145218, 49039343224
- apccs · Jules builder · cancelled before jobs · UNSURE why — 48616493354, 48616495588, 48728998445, 48728998577, 48728999646, 48814838106
- apccs · Missing context module during sparse import — 48722042876, 48724708720, 48725946562, 48751651315, 48810498863, 48817195813, 48818113717, 48832603763, 48860386214, 48872410168, 48873992832, 48875140807, 48876884961, 48878261117, 48878302094, 48879080562, 48879464964, 48879615949, 48920152202, 48958690203, 48996292564, 49029924542, 49032153797, 49036773421
- apccs · Revert request failed — 48830575908, 48832603776
- apccs · Suite · annotation error — 48643234856, 48645842603, 48648326764, 48687230505
- apccs · Suite · fixed web folder list — 48598971853, 48751282814, 48830126728
- apccs · Suite · module cap — 48605349993, 48619674969
- apccs · Suite · other assertions, UNSURE root cause — 48817784517, 48860020124, 49036556896
- deepseek-phone-bridge · Factory · factory step failed, UNSURE why — 48873702796

</details>

The verdict is advisory. Checked changed files against main using Git blob equality and a local merge simulation. Local test totals below are reruns from the listed heads with their fixtures. A check on a branch does not certify current main. No unexplained copied implementation stood out. The source and policy limits below still apply.

## V1 · [#430](https://github.com/someonee12345678-hue/Opencode-/issues/430)

| PR and head | Request | Result | Verdict | CI | Evidence and action |
|---|---|---|---|---|---|
| [#426](https://github.com/someonee12345678-hue/Opencode-/pull/426) [`4225a1a`](https://github.com/someonee12345678-hue/Opencode-/pull/426/files) | PR description | PASS | **merge · already merged** | [Tests success](https://github.com/someonee12345678-hue/Opencode-/actions/runs/49013488190/job/150758056796), [factory success](https://github.com/someonee12345678-hue/Opencode-/actions/runs/49013488144/job/150758056458) | Fast-lane recovery, retention of existing scores and continuation are backed by triage tests and workflow changes. All three files match main. No second merge. |
| [#395](https://github.com/someonee12345678-hue/Opencode-/pull/395) [`d404d62`](https://github.com/someonee12345678-hue/Opencode-/pull/395/files) | PR description | PASS | **merge · already merged** | [factory success](https://github.com/someonee12345678-hue/Opencode-/actions/runs/49003560293/job/150725729824), [Tests success](https://github.com/someonee12345678-hue/Opencode-/actions/runs/49003560250/job/150725729212) | The head contains 1,860 inventory rows plus header, 50 linked selections and resume data. Treat as an intermediate result. #488 superseded the scores. Do not restore this snapshot. |
| [#393](https://github.com/someonee12345678-hue/Opencode-/pull/393) [`2c67256`](https://github.com/someonee12345678-hue/Opencode-/pull/393/files) | [#391](https://github.com/someonee12345678-hue/Opencode-/issues/391) | FAIL | **fix first** | [Tests success](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48904696638/job/150404464468) | “Nothing needed” adds 25 abstract cards and changes status. The 43 library tests pass, but `research/library/cards/2612.04896.md:10` ends mid-word and lines 22–24 give generic relevance. Check each against its linked abstract, finish the claims and resolve the `research/library/status.csv` conflict without overwriting later work. Coordinate with #536. |
| [#390](https://github.com/someonee12345678-hue/Opencode-/pull/390) [`99c5bc3`](https://github.com/someonee12345678-hue/Opencode-/pull/390/files) | [#385](https://github.com/someonee12345678-hue/Opencode-/issues/385) | PASS | **merge** | [Tests success](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48955300038/job/150571792099) | Topics 8 and 9, phrase rotation, batch ordering and harvest coverage are present. Contrary to the old PR note, `phone/harvest/check_harvest.py:62` already permits nine. Library 45 and harvest 165 tests passed. Clean simulated merge. Refresh the note before review. |

## V2 · [#432](https://github.com/someonee12345678-hue/Opencode-/issues/432)

| PR and head | Request | Result | Verdict | CI | Evidence and action |
|---|---|---|---|---|---|
| [#353](https://github.com/someonee12345678-hue/Opencode-/pull/353) [`8ad8a96`](https://github.com/someonee12345678-hue/Opencode-/pull/353/files) | [#311](https://github.com/someonee12345678-hue/Opencode-/issues/311) | FAIL | **close** | [Tests success](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48717041487/job/149754017787) | The candidate override in `research/prototypes/caselaw_v0/models.py:38–45,108–124` invites DeepSeek on a legal task. NVIDIA hosting does not establish an approved exception to rule 8. All 112 tests passed. Retain only provider-neutral fallback ideas until the serving policy is explicit. |
| [#352](https://github.com/someonee12345678-hue/Opencode-/pull/352) [`f6c43d6`](https://github.com/someonee12345678-hue/Opencode-/pull/352/files) | [#225](https://github.com/someonee12345678-hue/Opencode-/issues/225) | PASS | **merge** | [Tests success](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48710282945/job/149731566095) | The dated provider tables distinguish storage from processing and give sources. The checker accepted 34 providers and 80 models. Nine entries have the depth field and 21 tests passed. Clean merge. Keep the dates and refresh terms before operational use. No authority to send legal data follows. |
| [#340](https://github.com/someonee12345678-hue/Opencode-/pull/340) [`0c57426`](https://github.com/someonee12345678-hue/Opencode-/pull/340/files) | [#278](https://github.com/someonee12345678-hue/Opencode-/issues/278) | PASS | **close** | [Tests success](https://github.com/someonee12345678-hue/Opencode-/actions/runs/48649837696/job/149521936956) | All 41 changed files, including `research/tools/inventory/SUMMARY.md` and inventory tests, are byte-identical on main. The historical directory count and the later deduplicated scoring set have different scopes. Nothing new to merge. |
| [#250](https://github.com/someonee12345678-hue/Opencode-/pull/250) [`88081ba`](https://github.com/someonee12345678-hue/Opencode-/pull/250/files) | [#248](https://github.com/someonee12345678-hue/Opencode-/issues/248) | PASS | **close** | No checks returned | All 25 linked abstract cards are already byte-identical on main. Only the status snapshot differs and conflicts. The reported 43 tests have no returned head check. Keep the newer status. |
| [#187](https://github.com/someonee12345678-hue/Opencode-/pull/187) [`e91d2c7`](https://github.com/someonee12345678-hue/Opencode-/pull/187/files) | [#184](https://github.com/someonee12345678-hue/Opencode-/issues/184) | FAIL | **fix first** | No checks returned | The offline example and 55 tests pass and the source-specific query builder remains distinct. `research/prototypes/query_builder/main.py:76–80` accepts an arbitrary AI endpoint and model for legal text. Restrict it to explicitly permitted local processing, test denial before networking, and keep manual links for restricted sources. Clean simulated merge. |

**First handoff.** Verify the actual launch paths for [apccs #416](https://github.com/someonee12345678-hue/apccs/issues/416) and [#396](https://github.com/someonee12345678-hue/apccs/issues/396), then test the routing restrictions in apccs PRs [#414](https://github.com/someonee12345678-hue/apccs/pull/414), [#380](https://github.com/someonee12345678-hue/apccs/pull/380) and [#431](https://github.com/someonee12345678-hue/apccs/pull/431). Keep the audit separate from approval. No issue, label, review or merge change is requested by this file.
