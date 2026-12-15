# Muse Research Batch M7: Four Leftover Fact Checks (2026-12)

This report covers four leftover fact checks from research tasks: licenses of PLUR and ClawAudit, git-ai compatibility with DeepSeek, free RFC 3161 trusted timestamp services, and DeepSeek's free web chat limits.

---

## 1. Licences of PLUR and ClawAudit
- **Official Source Read:**
  - PLUR (`plur-ai/plur`): [https://github.com/plur-ai/plur/blob/main/LICENSE](https://github.com/plur-ai/plur/blob/main/LICENSE) (Read: 2026-12-12) — License: **Apache-2.0**.
  - ClawAudit (`yaseenkadlemakki/clawaudit` / `TanJXzzZ/ClawAudit`): [https://github.com/TanJXzzZ/ClawAudit/blob/main/LICENSE](https://github.com/TanJXzzZ/ClawAudit/blob/main/LICENSE) (Read: 2026-12-12) — License: **MIT**.
- **What it means for Micah's projects:** Permissive open-source licenses (Apache-2.0 / MIT) allow safe reuse and integration across Micah's repositories without copyleft contamination.
- **Comparison & Verdict:** Standard permissive licenses add no new functional capability over what chat models know, but provide necessary legal clearance. Verdict: **toolbox** (100% sure).

---

## 2. Whether `git-ai` Works with DeepSeek
- **Official Source Read:**
  - `git-ai-project/git-ai` repository codebase and pricing snapshot: [https://github.com/git-ai-project/git-ai/blob/main/src/metrics/models_dev_pricing_snapshot.json](https://github.com/git-ai-project/git-ai/blob/main/src/metrics/models_dev_pricing_snapshot.json) (Read: 2026-12-12).
- **Findings:** `git-ai` explicitly incorporates DeepSeek model definitions and pricing (`deepseek-v4-flash`, `deepseek-v4-pro`, cache read pricing) in its metrics and authorship tracking modules.
- **What it means for Micah's projects:** Micah's repositories using `git-ai` can track DeepSeek-generated code authorship and cost metrics out of the box.
- **Comparison & Verdict:** Adds native git authorship tracking for DeepSeek that standard chat interfaces cannot provide. Verdict: **win** (95% sure).

---

## 3. Free RFC 3161 Trusted Timestamp Service
- **Official Source Read:**
  - Free Time Stamp Authority (FreeTSA): [https://freetsa.org/index_en.php](https://freetsa.org/index_en.php) (Read: 2026-12-12).
- **Findings:** FreeTSA provides a free public RFC 3161 Time Stamp Authority service usable via standard tools like OpenSSL or curl (`curl -H "Content-Type: application/timestamp-query" --data-binary '@file.tsq' https://freetsa.org/tsr > file.tsr`). Terms: free public service provided on a best-effort basis without formal SLAs or uptime guarantees.
- **What it means for Micah's projects:** Small projects can cryptographically timestamp logs, commits, or proofs without incurring commercial API costs.
- **Comparison & Verdict:** Provides verifiable third-party time proofs that standard chat models cannot generate. Verdict: **win** (95% sure).

---

## 4. DeepSeek's Free Web Chat Limits
- **Official Source Read:**
  - DeepSeek API Docs & Pricing / Web Platform Terms: [https://api-docs.deepseek.com/quick_start/pricing](https://api-docs.deepseek.com/quick_start/pricing) and [https://cdn.deepseek.com/policies/en-US/deepseek-terms-of-use.html](https://cdn.deepseek.com/policies/en-US/deepseek-terms-of-use.html) (Read: 2026-12-12).
- **Findings:** DeepSeek does not publish static hourly/daily message limits for its free web chat UI on chat.deepseek.com; limits are dynamic based on server load and account standing. Automated web-chat access is explicitly prohibited by DeepSeek's Terms of Use.
- **What it means for Micah's projects:** Automated browser scraping of DeepSeek web chat is fragile and risks account suspension; official APIs or local/Zen routes must be used.
- **Comparison & Verdict:** Highlights the operational risk of web automation versus official API usage. Verdict: **loser** for automation / **toolbox** for manual use (100% sure).
