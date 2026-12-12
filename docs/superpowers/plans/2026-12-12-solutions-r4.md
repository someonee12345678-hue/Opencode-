# R4 Legal Solutions Research Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce `research/solutions/SOLUTIONS_R4_2026-12.md` and append `research/solutions/REPO_LEDGER_2026-12.csv` with at least 25 real, API-verified public repositories covering the R4 legal-domain scope.

**Architecture:** GitHub REST search discovers candidates; `gh api repos/OWNER/REPO` supplies metadata and `gh api repos/OWNER/REPO/readme` supplies the README read before every fit decision. The Markdown report follows the R1–R11 house format (scope note, licence gate, summary table, one section per requirement with candidate tables, recommendations, Beyond what was asked, not-picked list, build order). The CSV is the shared memory across all batches and keeps one row per repository examined, with the exact API URL used.

**Tech Stack:** GitHub REST API via `gh api`; Markdown; CSV.

**Spec:** GitHub issue #331 (R4 scope) and shared issue #327 (rules 1–7).

## Global Constraints

- Repositories must show `pushed_at` on or after `2026-01-01` to be picks; older repos may be named only as background.
- MIT, Apache-2.0, BSD, MPL, ISC allow `reuse code`; GPL/AGPL are idea only unless isolated as a separate program; no licence / `NOASSERTION` / source-available are idea only.
- No new paid or subscription services; free tiers and self-hosting only.
- No terms-of-service breaking, no scraping of legal sites, no web-chat automation.
- Phone-first: record phone (Android/Termux), laptop (Windows), or server for every candidate.
- Never invent a repository: every name must come from a real API response in this run.
- Read every candidate README via `gh api repos/OWNER/REPO/readme` before judging fit.
- No case files, personal data, secrets, tokens, or IP addresses in the report or ledger.
- Legal content must never be routed to a DeepSeek-served model.
- One pull request; draft only.

## Review Focus

- A repository named in the Markdown but missing from the ledger, or vice versa — every named repo must have an API row.
- A pick whose API `pushed_at` is before `2026-01-01`, or whose licence does not permit the stated decision.
- A candidate described in the report whose README was never fetched in this run.
- Claims stronger than the README evidence, or paid/account-bound tools presented as free picks.
- Personal data, case-file content, secrets, or IP addresses appearing in either deliverable.

---

### Task 1: Discover candidates with the GitHub search API

**Files:**
- Create: none (working notes under `/tmp/opencode` only)

**Interfaces:**
- Consumes: scope IDs P2, P4, P6, D8, D9, D10, D11, D15 and UCLRCDE features 8–12 from issues #331 and #327.
- Produces: a deduplicated candidate list of real `owner/repo` names, each with API metadata.

- [x] **Step 1: Run scoped repository searches** with `gh api -X GET search/repositories -f q='<topic> pushed:>=2026-01-01'`, covering citators/overruled checks, point-in-time legislation, Canadian open legal data, Akoma Ntoso, legal NLP, quote verification, case knowledge graphs, PII anonymisation, Docassemble-style forms, document assembly, OCR, deadline calculators, procedure maps, legal workspace/binder, and legal RAG.
- [x] **Step 2: Verify each candidate metadata** with `gh api repos/OWNER/REPO`; record `full_name`, `license.spdx_id`, `pushed_at`, `stargazers_count`.
- [x] **Step 3: Keep at least 25 distinct repositories** that pass the push-date window for detailed README review.

### Task 2: Read every candidate README before judging fit

**Files:**
- Create: none (temporary README captures under `/tmp/opencode` only)

**Interfaces:**
- Consumes: the candidate list from Task 1.
- Produces: per-repo README evidence notes used in the report tables.

- [x] **Step 1: Fetch each README** with `gh api repos/OWNER/REPO/readme` and capture the decoded text.
- [x] **Step 2: Extract concrete evidence** for the requirement: what the project actually does, deployment target, licence statement, dependencies on paid services, and phone/laptop/server fit.
- [x] **Step 3: Drop or downgrade any candidate** whose README shows a paid-only dependency, ToS-breaking behaviour, or no relevant capability.

### Task 3: Write the R4 solutions report

**Files:**
- Create: `research/solutions/SOLUTIONS_R4_2026-12.md`

**Interfaces:**
- Consumes: verified metadata and README evidence from Tasks 1–2.
- Produces: one table row per in-scope requirement with 1–3 candidates, fit, runs-on, cost, risk, decision; plus the Beyond what was asked section.

- [x] **Step 1: Write the header and licence-gate preamble** matching the R1–R11 house format.
- [x] **Step 2: Write one section per scope item** (P2, P4, P6, D8, D9, D10, D11, D15, and features 8–12) with candidate tables and a recommendation.
- [x] **Step 3: Write "Beyond what was asked"** with complementary checked tools.
- [x] **Step 4: Write "Not picked, and why"** and a build order.
- [x] **Step 5: Confirm every repository URL in the report exists in the ledger.**

### Task 4: Append the shared repository ledger

**Files:**
- Modify: `research/solutions/REPO_LEDGER_2026-12.csv` (create with header if missing)

**Interfaces:**
- Consumes: the same verified metadata and decisions as Task 3.
- Produces: one CSV row per repository examined, with columns `batch,requirement_ids,full_name,url,license,pushed_at,stars,decision,reason,api_url`.

- [x] **Step 1: Append one row per repository examined** using the exact API `pushed_at`, licence, and star count.
- [x] **Step 2: Validate CSV shape** with a Python parse that checks the header, field count, and that every `full_name` matches `^[^/]+/[^/]+$`.

### Task 5: Verify the deliverables

**Files:**
- Verify: `research/solutions/SOLUTIONS_R4_2026-12.md`, `research/solutions/REPO_LEDGER_2026-12.csv`

**Interfaces:**
- Consumes: both deliverables from Tasks 3–4.
- Produces: verification evidence for the final claim.

- [x] **Step 1: Cross-check names** so every Markdown `owner/repo` has a ledger row and every R4 ledger row appears in the Markdown.
- [x] **Step 2: Check the R4 row count** is at least 25 and every `pushed_at` is on or after `2026-01-01` unless the row is explicitly background-only.
- [x] **Step 3: Run repository lint/typecheck commands** if the repository defines them, and the CSV/Markdown validation script.
- [x] **Step 4: Review `git diff` and `git status`** to confirm only the intended files changed and no secret, case file, or personal datum is present.
