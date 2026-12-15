# TOOLS G7 (8 Dec list): Document reading, databases, data automation, agent tooling

Checked 2026-12-12. Every link opened firsthand that day unless marked otherwise.
Directory links are marked per the 9 Dec note in issue #257 and not judged from the page.
Price, terms and difficulty are flagged, never used as a rejection reason.
No repo code was run. The two SSMS links are one tool, covered once.

## Summary

| Link | What it is | Verdict | Where it plugs in |
|---|---|---|---|
| https://huggingface.co/PaddlePaddle/PaddleOCR-VL | 0.9B vision-language document parser (OCR/tables/formulas/charts) | **win** | UCLRCDE step 1 understand document + step 5 exact quotes from scans |
| https://learn.microsoft.com/en-us/ssms/ + https://learn.microsoft.com/en-us/ssms/install/install | SQL Server Management Studio (Windows GUI) | **loser** | No SQL Server job in UCLRCDE/APCCS; not phone/Actions |
| https://github.com/data-engineering-workshop/github-automation | Minimal GitHub Actions fetch-URL-and-save-data example | **toolbox** | Scheduled legal-source snapshots committed as data |
| https://github.com/topics/data-cleaning-automation | GitHub topic page (16 repos shown) | directory → inventory #278 | — |
| https://github.com/topics/automatic-data-entry | GitHub topic page (no repos in fetched text) | directory → inventory #278 | — |
| https://huggingface.co/blog/harness-adapters-for-all | LoRA "harness adapters" trained per agent harness (GRPO) | **toolbox** | Micah's local-server trainable model inside APCCS harnesses |
| https://www.langchain.com/langsmith-platform | LangSmith platform page — could not open (fetch rate-limited) | **toolbox, NOT CHECKED** | Unverified; possible APCCS tracing/eval if re-checked |
| https://x.com/NotionHQ/status/2130002384978141426 | X post — could not open (blocked/login) | **toolbox, NOT CHECKED** | Unverified; no facts claimed |

## 1. PaddleOCR-VL — win (confidence: high on fit, medium on licence)

- **What:** Document-parsing VLM. Quote (read 2026-12-12): "resource-efficient model
  tailored for document parsing" (6 words). Core model PaddleOCR-VL-0.9B, NaViT-style
  visual encoder + ERNIE-4.5-0.3B, 109 languages, text/tables/formulas/charts,
  handwritten and historical documents claimed. Outputs JSON and Markdown
  (`save_to_json`, `save_to_markdown` in the usage example).
- **Real job:** UCLRCDE step 1 (understand the document) and step 5 (pull exact
  quotes) for scanned court forms, affidavits, orders and table-heavy financial
  statements — the inputs plain text extraction mangles. Markdown-with-tables
  output feeds step 6 answering while keeping quotes traceable to the page.
- **Runs where:** Local inference via `transformers` (element-level; CPU fallback
  in the example code) or vLLM server (GPU) for full page parsing; PaddleOCR
  pipeline via pip. No paid API needed — free path is local weights on a free
  server/Actions for batches, local-server plan for volume. 0.9B is small enough
  to be realistic outside a datacentre; phone use NOT CHECKED.
- **Licence:** NOT CHECKED — no licence text appeared in the fetched model-card
  text on 2026-12-12. Flag: verify model licence before bundling weights in any
  shipped UCLRCDE build; using it locally for research is the interim path.
- **Stability:** Released 2025-10-16 per card news; vLLM support 2025-11-04,
  flash-attn 2025-11-07 — actively maintained. Benchmark claims (OmniDocBench
  v1.5 SOTA) are the vendor's, from the card, not rerun here.
- **Adds:** Table/formula/handwriting-aware parsing at small size; current pipeline
  has no named OCR stage.
- **Complements/competes:** Competes with Docling (flagged a win in the 2026-12-11
  research check) — run both on the same BC form/financial-statement samples and
  keep the better quote fidelity; complements step 5/6 either way. Next step is a
  small made-up-data bake-off, not adoption on the card's numbers.

## 2. SQL Server Management Studio (both links) — loser (confidence: high)

- **What:** Microsoft's GUI for SQL Server/Azure SQL. Quotes (2026-12-12):
  "connect to and query SQL Server" (6 words, overview page); "integrated
  environment for managing any SQL infrastructure" (7 words, install page).
  SSMS 22 installs via the Visual Studio Installer (`vs_SSMS.exe`, no standalone
  MSI), needs administrator permissions and current Windows updates.
- **Real job:** None named. Neither UCLRCDE nor APCCS has a SQL Server/Azure SQL
  component in the issue brief; a Windows desktop GUI does not run on the phone,
  a free server, or GitHub Actions.
- **Licence/terms (flagged, not the rejection reason):** Proprietary Microsoft
  software under Microsoft Software License Terms (install page). Free path for
  the underlying need (inspect a local database): use the database's own CLI/
  browser tooling already in the stack — copy-the-idea only.
- **Stability:** Current, vendor-maintained (SSMS 22, works with SQL Server 2014+).
  Stability is not the problem; fit is.
- **Adds:** Nothing the projects can use.
- **Complements/competes:** Competes with existing local DB tooling and loses on
  platform. Loser for no real job, not for price or terms.

## 3. data-engineering-workshop/github-automation — toolbox (confidence: high)

- **What:** Teaching example. Quote (2026-12-12): "Automate Fetching and Saving of
  Data from a URL" (9 words). Repo: a `.github/workflows` dir, `run.sh`, `data.csv`.
- **Real job:** The pattern — scheduled Actions job fetches a URL and commits the
  result as versioned data. Directly reusable for legal-source snapshots (BC Laws
  XML, court RSS) feeding UCLRCDE, and for APCCS audit/data drops, with git history
  as the change log.
- **Runs where:** GitHub Actions by construction — free tier, no server.
- **Licence:** CC0-1.0 (repo details, read 2026-12-12) — copy freely.
- **Stability:** 1 star, 6 forks, 113 commits, created 2024-09-08, no releases.
  A minimal example, not a product; judge the pattern, not the repo.
- **Adds:** Little new — APCCS already runs scheduled jobs — hence toolbox, not win.
  Value is the tiny, reviewable fetch→commit shape.
- **Complements/competes:** Complements existing cron/Actions standing jobs and the
  legal-source API watch; note Opencode- AGENTS.md puts workflow files under
  `runner/`, so adapt the pattern, don't copy paths blindly.

## 4. data-cleaning-automation topic — directory → inventory #278

Opened 2026-12-12. Topic page: "Here are 16 public repositories matching this
topic" (8 words). Not judged here per the directory note; entries inventoried/
scored in #278. Relevance to judge there: cleaning scraped legal/court data before
UCLRCDE step 4 keep/drop.

## 5. automatic-data-entry topic — directory → inventory #278

Opened 2026-12-12. Fetched text showed only the topic-association help ("Add this
topic to your repo", 6 words) and no repository list — NOT CHECKED beyond that.
Directory per the 9 Dec note; see inventory #278.

## 6. Harness Adapters for All (Hugging Face blog) — toolbox (confidence: medium)

- **What:** Training small LoRA adapters so an open-weight model works better in a
  specific agent harness. Quote (read 2026-12-12): "help it use a particular
  harness" (6 words). Method: harness runs tasks in a sandbox, proxy records tokens, verifier
  grades, TRL async GRPO updates only the LoRA. Adapters trained for six harnesses
  including OpenCode and Codex CLI; GGUF files for local running mentioned.
- **Real job:** Micah's local-server plan (his own trainable model) inside APCCS:
  instead of hoping a local model copes with the APCCS/OpenCode harness, train a
  per-harness adapter on verifiable tasks (tests pass = reward). Reported: Pi
  adapter 70.8% vs 56.2% base on Terminal-Bench 2.1 (≥1 of 3 attempts, 1-hour
  limit); at 4 hours base caught up on pass rate but adapter used 38% fewer output
  tokens and 22% fewer tool calls — i.e. mainly a cost/speed win, which is exactly
  the child-panel cost-cap problem. Vendor/blog numbers, not rerun here.
- **Runs where:** Training needs GPU/HF Jobs (cost flag — free path: train later on
  the local server, or use published community adapters, ~200 runs under the
  `harness-adapter` tag per the post); inference is local (GGUF).
- **Licence:** NOT CHECKED — no licence text in the fetched blog text 2026-12-12;
  check per-adapter/per-recipe before use.
- **Stability:** Blog post with recipes "available to try"; research-stage, alpha
  as a product, but the recipe is the deliverable.
- **Adds:** A concrete, verifier-driven training loop tied to APCCS's actual
  harnesses; post-transformer coverage (PR #226) is about architectures, not this.
- **Complements/competes:** Complements the local-server model plan and tier
  switching (PR #227) — a cheaper local tier that wastes fewer tokens; competes
  with prompt-only harness tuning.

## 7. LangSmith platform — toolbox, NOT CHECKED (confidence: low)

Could not open on 2026-12-12: the fetch was rate-limited (HTTP 429) and was not
retried. No facts about the page are claimed. Kept toolbox rather than loser only
because agent tracing/evaluation is a plausible APCCS need (second-bot review,
cost caps) — that is a hypothesis to verify by re-opening the page, not a finding.
Price/terms: NOT CHECKED; free path if it proves useful would be self-hosted/
open tracing equivalents, to be named only after a firsthand read.

## 8. NotionHQ X post — toolbox, NOT CHECKED (confidence: low)

Could not open (login/blocked): x.com fetch is blocked, 2026-12-12. The post's
content is unknown and no facts are guessed from the URL. Kept toolbox/NOT CHECKED
pending Micah pasting the text or a public mirror; if it announces a Notion agent/
API feature, judge it then against APCCS's one-main-channel rule (issues → PRs →
logs), which a second channel would have to beat, not merely match.

## Toolbox concepts from G7 (for the summary file)

- Small local document VLM (PaddleOCR-VL, win) for step 1/5, bake off vs Docling.
- Fetch→commit scheduled data snapshots (github-automation pattern, CC0).
- Per-harness LoRA adapters trained with verifier reward for the local model.
- Data-cleaning / data-entry entries deferred to inventory #278.
- LangSmith and the Notion X post: NOT CHECKED, re-open before any verdict upgrade.
