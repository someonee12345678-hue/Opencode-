# B9 C1 — Control panel runs both (laptop brain + phone assistant)
Date checked: 2026-12-12. Research/spec only; no Copilot Pro account used.

## Verdict
- **Win** vs plain chatbots: one panel that sees, steers and audits two
  local brains is the builder-bot differentiator. Confidence: high on
  shape, medium on Copilot-as-main-lane economics (credits burn fast).
- Three parts stay separate: (1) panel + Copilot tiers = main lane,
  controls the other two; (2) laptop brain = kids, offline, private;
  (3) phone assistant = Micah only, night coding+scraper. Panel never
  merges their data; it routes jobs and shows status.
- Builds on B1 PR#467, B3 PR#469, R16 PR#392, free providers PR#466 —
  **NOT CHECKED** this run, not redone. Change now: panel gains two
  managed local nodes (laptop, phone) instead of assuming cloud brains.

## What the panel sees and steers (per node)
- **Status/heartbeat:** node sends signed heartbeat every 30 s when awake:
  node id, model id+quant, tier, queue depth, current job, battery/AC,
  disk/RAM, endpoint health, last error, credit state. Panel shows
  green/amber/grey with "last seen" — grey is honest, never fake-green.
- **Start/stop:** start, stop, restart model; pause queue; set quiet
  hours; cap context/threads; switch model slot. Destructive actions
  (delete profile/model) need Micah approval in panel, never from a node.
- **Job queue:** one queue, per-node lanes. Job = A1 task schema: id,
  target node or "any capable", priority, payload ref, idempotency key,
  deadline, approval needed?, privacy class (kid / Micah / public).
  Privacy class is routing law: kid jobs only to laptop, Micah night
  jobs only to phone/panel, public jobs anywhere incl. Copilot lane.
- **Logs:** nodes keep full logs locally; panel pulls tails on demand
  (LAN) or receives redacted summaries (remote). Kid log content never
  leaves laptop — panel sees counts/health only. Phone logs Micah-only.
- **Approvals:** panel inbox: model downloads, outbound-send previews,
  code-run outside sandbox, scraper targets, spending. Approve/deny with
  reason; timeout = deny for kid lane, queue for Micah lane.

## Offline behaviour
- Panel offline: nodes keep working (L1 takeover); queue and journal
  locally, sync on reconnect, conflicts resolved by job id + version.
- Node offline: panel marks stale, reroutes only jobs whose privacy
  class allows another node; kid jobs wait, never reroute to cloud.
- Internet offline, LAN up: full control works — panel is local-first,
  hosted copy is a mirror, not the master. This is the anti-chatbot win.

## Reporting routes (pick per deployment, all via A1 adapter)
1. **Local network (default):** mDNS discovery + paired token + TLS on
   LAN; heartbeat/queue/logs direct. Free, private, no account.
2. **GitHub issues (remote/audit):** panel files/updates an issue per
   batch or failure, nodes never hold GitHub tokens. Good audit trail;
   never put kid content in issues — health summaries only.
3. **Adapter layer (A1):** same task schema over MCP/webhook/API, so
   n8n/Hermes/other engines can report in without panel rewrites.

## Copilot tiers — verified firsthand, research only
Source: GitHub Docs, Plans for GitHub Copilot (2026-12-12):
https://docs.github.com/copilot/get-started/plans
- Free: limited features, 2,000 completions/month, auto model selection
  only, limited chat/agent. Student: free for verified students.
- Pro $10/mo: 1,500 AI credits/mo (1,000 base + 500 flex).
- Pro+ $39/mo: 7,000 credits (3,900 + 3,100).
- Max $100/mo: 20,000 credits (10,000 + 10,000).
- Business $19/seat/mo: 1,900 credits/user pooled; Enterprise
  $39/seat/mo: 3,900 pooled; overage $0.01/credit. Inline suggestions
  unlimited on paid plans, don't consume credits.
- Routing spec implication: Copilot is a **metered main lane**, not an
  unlimited brain. Panel must budget credits like money: estimate per
  job, reserve for interactive use, spill bulk/night work to phone,
  spill kid work to laptop (never Copilot), hard-stop at budget with
  L1-style takeover. Free tier is a trial lane only — auto-model and
  caps make it unfit as sole builder. No account created; prices are
  list prices, taxes/region NOT CHECKED.
- Paid flag: every tier above Free is paid; free path = local nodes +
  free providers (PR#466, NOT CHECKED) + Copilot Free for completions.

## Phone assistant under panel (Micah only)
Night window set in panel; jobs: coding tasks, scraper runs with target
allowlist + rate limits + robots respect; results as morning report
(diff summary, PR draft link, scrape dataset ref) — never auto-merge.
Qwen4-on-phone has the same size blocker as L1: only 35B-A3B open
weights verified, so phone slot is model-agnostic endpoint until a
small Qwen4 exists; label the actual model honestly.

## Failure modes and solutions
- Credit-out mid-job → node takeover + queue (L1), panel shows cause.
- Node lies/stale heartbeat → signed, timestamped; stale = grey.
- Panel compromised → nodes accept only signed commands, kid lane
  accepts no remote content jobs at all, only health/start-stop.
- Duplicate job after reconnect → idempotency keys, panel dedupes.

## NOT CHECKED
B1/B3/R16/PR#466 contents; Copilot model list per tier and credit burn
per real task (needs account — research only, per brief); GitHub issue
rate limits for reporting volume; phone background limits on Nothing OS.

## Panel screens (minimum)
Nodes (two cards, health, model, queue) · Queue (per lane, privacy badge)
· Approvals inbox · Credits/budget (Copilot lane + free providers) ·
Logs (tail, redacted by class) · Morning report (phone night results).
No kid content screen exists in panel by design — absence is the feature.
