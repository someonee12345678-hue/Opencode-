"""Service docs for the 0.9.11 Service screen: a tree of MD-style text.

Every service gets three levels Micah asked for on 28 Dec:
  level 1  general  - what it is, what it does, why it is there
  level 2  detail   - its settings and how it connects
  level 3  granular - the files, ports and memory rules underneath

Each node: {"title", "level", "body", "children": [...]}.  Everything is
plain text/Markdown, so the app can render it as a tree and open any node.
"""

_SERVICES = {
    "panel": {
        "title": "Control panel",
        "general": "The control panel is the screen and the brain behind it. It shows "
                   "your bots, services, sandboxes, health and tray, and it stores the "
                   "small settings files they need. It answers on 127.0.0.1:8765.",
        "detail": [
            ("Settings", "Writes state under ~/.local/state/opencode-panel: settings.json "
                         "(master switch, internet URL), api-clients.json, share-clients.json, "
                         "alerts.json, tray/, sandboxes/, connections.json, secrets.json."),
            ("Endpoints", "/v1/state, /v1/bots, /v1/services, /v1/api/clients, /v1/share/clients, "
                          "/v1/alerts, /v1/tray, /v1/sandboxes, /v1/health-stats, /v1/scorecard."),
        ],
        "granular": [
            ("Code", "panel/control_api.py (0.9.10 routes) + panel/control_api_v11.py "
                     "(0.9.11 routes) + panel/service_docs.py (this text)."),
            ("State files", "All state is 0600 JSON, written atomically, never logged."),
        ],
    },
    "door": {
        "title": "Orchestra door",
        "general": "The door is how Termux talks to the Folder Agent app. A client with "
                   "the token can read pages, click, type and ask for the app's state.",
        "detail": [
            ("Port", "127.0.0.1:8766, served by the app itself."),
            ("Clients", "Approved clients live in door-clients.json (published from the shared "
                        "folder's bot-access.json). Unapproved clients see request_pending."),
        ],
        "granular": [
            ("Token", "bridge-token.json in the shared folder (~/storage/shared/code_requests)."),
            ("Endpoints", "/status, /sites, /takeover, /release, /refresh, /page/text, "
                          "/page/snapshot, /page/click, /page/type, /page/go, /approve."),
        ],
    },
    "orchestrator": {
        "title": "Orchestrator",
        "general": "The traffic director. A job comes in, the orchestrator decides which "
                   "bot or lane runs it, keeps one job per bot, passes work between bots "
                   "and returns the replies. It answers on 127.0.0.1:8770.",
        "detail": [
            ("Rest API", "/v1/bots, /v1/chat, /v1/bots/{bot}/mode, /v1/replies/{bot}, "
                         "/v1/quiet, /v1/health."),
            ("Routing", "Built on the lane register (panel/register.json). Unknown targets "
                        "are refused, never guessed; Qwen is qwen4 forever."),
        ],
        "granular": [
            ("Code", "~/phone-bridge-v049/bridge.py + panel router in Opencode-."),
            ("Job record", "Jobs and replies are stored in the panel job store (SQLite) and "
                           "mirrored under ~/hermes-jobs/."),
        ],
    },
    "factory": {
        "title": "Software factory",
        "general": "The factory takes a job text, plans it, builds and tests it in a "
                   "sandbox, and only publishes when the proof is green. It also keeps "
                   "the ledger and failure fingerprints the health screen reads.",
        "detail": [
            ("Server", "127.0.0.1:8085; inbox ~/factory/data/inbox/; ledger "
                       "~/factory/data/ledger.jsonl; heartbeat watchdog_heartbeat.json."),
            ("Fingerprints", "Every failure is fingerprinted so a retry never repeats a "
                             "fix that already failed."),
        ],
        "granular": [
            ("Adopted code", "Backup source: ~/.hermes/cache/scratch/drive-backup/factory-src "
                             "(drive: Autonomous builder bot backup files)."),
            ("Modules", "core/pipeline.py, core/gates.py, core/publish.py, core/best_of_n.py, "
                        "core/self_audit.py, server/mail_listener.py, adapters/email_report.py."),
        ],
    },
    "bothub": {
        "title": "Bothub",
        "general": "The bot selector: one place where the bots and sites are listed so a "
                   "client can choose which one takes a request.",
        "detail": [("Port", "127.0.0.1:9131 (streaming port also 9131).")],
        "granular": [("Spec", "Spec step 10 in ~/hermes-jobs/cards/orchestra-web-protocol.md.")],
    },
    "bridge": {
        "title": "Phone bridge",
        "general": "The runner inside Termux that talks to GitHub issues, the factory "
                   "inbox and the chatbot lanes. It is the hands for jobs that come "
                   "from outside the phone.",
        "detail": [("Folder", "~/phone-bridge-v049; shared folder ~/storage/shared/code_requests.")],
        "granular": [("Code", "bridge.py, mcp_server.py, adapters/.")],
    },
    "gateway": {
        "title": "Hermes gateway",
        "general": "Hermes's own scheduler: the scheduled jobs (morning check, lane "
                   "watch, usage snapshot) run through it.",
        "detail": [("Port", "Dashboard 9119, app 9120, both localhost only.")],
        "granular": [("Logs", "~/.hermes/logs/gateway.log")],
    },
    "gmail-watcher": {
        "title": "Gmail login watcher",
        "general": "Reads the alert mailbox every 15 minutes and warns you when a site "
                   "sends a new-device login alert; that is the 'email bot detect' "
                   "trigger the Alerts screen listens to.",
        "detail": [("Log", "~/hermes-jobs/login-alerts.log; cron gmail-login-watcher (15m).")],
        "granular": [("Code", "~/.hermes/scripts/gmail-login-watcher.sh — read-only IMAP.")],
    },
}


def service_tree(name):
    """Return the doc tree for one service, or None when unknown."""
    entry = _SERVICES.get(str(name or "").strip().lower())
    if entry is None:
        return None
    detail = [{"title": t, "level": 2, "body": b, "children": []} for t, b in entry.get("detail", [])]
    granular = [{"title": t, "level": 3, "body": b, "children": []} for t, b in entry.get("granular", [])]
    if detail:
        detail[-1]["children"] = granular
    return [{
        "title": entry["title"], "level": 1, "body": entry["general"],
        "children": detail,
    }]


def service_names():
    return sorted(_SERVICES)
