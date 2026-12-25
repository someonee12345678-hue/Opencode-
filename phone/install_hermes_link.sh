#!/usr/bin/env bash
# Connects Hermes Agent on this phone to the panel's shared job record, both ways.
# Run from a checkout of this repository (the paste in panel/hermes_link/README.md does that).
set -uo pipefail

LINK_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DB_DIR="$HOME/.local/state/opencode-jobs"
DB="$DB_DIR/jobs.sqlite3"
BOOT="$HOME/.termux/boot/hermes-link"
PY="$(command -v python || command -v python3)"

if ! command -v hermes >/dev/null 2>&1; then
    echo "FAIL Hermes isn't installed on this phone yet. Install the hermes-brain package first."
    exit 1
fi
mkdir -p "$DB_DIR" "$HOME/.termux/boot" "$HOME/.hermes/skills/shared-jobs" "$HOME/.hermes/logs"
chmod 700 "$DB_DIR"

# 1. Hermes gets the shared job tools (MCP), the A2A door, and the shared-jobs skill.
hermes config set mcp_servers.panel_jobs "{command: '$PY', args: ['-m', 'panel.hermes_link.mcp_server'], env: {PYTHONPATH: '$LINK_DIR', OPENCODE_JOBS_DB: '$DB'}, timeout: 60}" >/dev/null \
    && echo "Hermes has the shared job tools." || echo "WARN Couldn't add the job tools to Hermes's settings."
hermes config set gateway.platforms.a2a.enabled true >/dev/null 2>&1
hermes config set gateway.platforms.a2a.extra.port 9900 >/dev/null 2>&1
hermes tools enable a2a --platform cli >/dev/null 2>&1
"$PY" - <<'PY'
import os, secrets
p = os.path.expanduser("~/.hermes/.env")
text = open(p).read() if os.path.exists(p) else ""
if "A2A_PEER_TOKENS=" not in text:
    fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    os.write(fd, (("\n" if text and not text.endswith("\n") else "") +
                  "A2A_PEER_TOKENS=local:%s\n" % secrets.token_urlsafe(32)).encode())
    os.close(fd)
os.chmod(p, 0o600)
print("Other agents on this phone can send Hermes work (A2A, password in ~/.hermes/.env).")
PY
cp "$LINK_DIR/panel/hermes_link/skill/SKILL.md" "$HOME/.hermes/skills/shared-jobs/SKILL.md"

# 2. One rules file: copy rules/HARD_RULES.md into Hermes's SOUL.md.
(cd "$LINK_DIR" && "$PY" -m panel.hermes_link.rules_sync)

# 3. Start-up script: the job worker and the GitHub relay start with the phone and restart if they stop.
cat > "$BOOT" <<BOOTEOF
#!/data/data/com.termux/files/usr/bin/bash
exec 9>"\$HOME/.hermes/link-boot.lock"
command -v flock >/dev/null 2>&1 && ! flock -n 9 && exit 0
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock
cd "$LINK_DIR" || exit 1
export OPENCODE_JOBS_DB="$DB" PYTHONPATH="$LINK_DIR"
"$PY" -m panel.hermes_link.rules_sync >> "\$HOME/.hermes/logs/link.log" 2>&1
( while true; do "$PY" -m panel.hermes_link.github_relay >> "\$HOME/.hermes/logs/link-relay.log" 2>&1; sleep 30; done ) &
while true; do "$PY" -m panel.hermes_link.worker >> "\$HOME/.hermes/logs/link-worker.log" 2>&1; sleep 15; done
BOOTEOF
chmod 700 "$BOOT"
pkill -f "panel.hermes_link.worker" 2>/dev/null; pkill -f "panel.hermes_link.github_relay" 2>/dev/null
pkill -f "termux/boot/hermes-link" 2>/dev/null; sleep 1
nohup bash "$BOOT" >/dev/null 2>&1 </dev/null &
echo "The job worker and GitHub relay are running and start with the phone."

# 4. Restart the gateway so the A2A door and job tools load (the brain start-up script brings it back).
pkill -f "hermes gateway run" 2>/dev/null
if ! pgrep -f "termux/boot/hermes-brain" >/dev/null 2>&1 && [ -x "$HOME/.termux/boot/hermes-brain" ]; then
    nohup bash "$HOME/.termux/boot/hermes-brain" >/dev/null 2>&1 </dev/null &
fi
sleep 20

# 5. Prove it: one job goes Hermes -> backup brain -> factory checks -> Hermes.
cd "$LINK_DIR" && OPENCODE_JOBS_DB="$DB" PYTHONPATH="$LINK_DIR" "$PY" -m panel.hermes_link.check
