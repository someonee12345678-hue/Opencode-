#!/usr/bin/env bash
# Hermes autopilot: the playbook, the scheduled jobs and the backup loop that make Hermes
# run Micah's bots on its own. Run from a checkout of this branch, after
# install_hermes_link.sh (phone/hermes_autopilot_setup.sh runs both). Safe to run again.
set -uo pipefail

LINK_DIR="$(cd "$(dirname "$0")/.." && pwd)"
HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
DB="$HOME/.local/state/opencode-jobs/jobs.sqlite3"
PY="$(command -v python || command -v python3)"
BIN="${PREFIX:-$HOME/.local}/bin"
SCRIPTS="$HERMES_HOME/scripts"
BOOT="$HOME/.termux/boot/hermes-autopilot"
TZ_NAME="America/Vancouver"
FAILS=0
pass() { echo "PASS $*"; }
fail() { echo "FAIL $*"; FAILS=$((FAILS + 1)); }

if ! command -v hermes >/dev/null 2>&1; then
    echo "FAIL Hermes isn't installed on this phone. Install the hermes-brain package first."
    exit 1
fi
mkdir -p "$SCRIPTS" "$BIN" "$HOME/.termux/boot" "$HERMES_HOME/skills/micah-autopilot" \
         "$HERMES_HOME/logs" "$HOME/hermes-jobs" "$(dirname "$DB")"
chmod 700 "$HOME/hermes-jobs" "$(dirname "$DB")"
ENVLINE="export PYTHONPATH='$LINK_DIR' OPENCODE_JOBS_DB='$DB' PATH='$BIN':\"\$PATH\""

# 1. The playbook (a skill the worker preloads) and the SOUL.md section that points to it.
cp "$LINK_DIR/panel/hermes_link/skill/autopilot/SKILL.md" "$HERMES_HOME/skills/micah-autopilot/SKILL.md" \
    && pass "Hermes has its playbook (micah-autopilot skill)." || fail "Couldn't copy the playbook."
(cd "$LINK_DIR" && PYTHONPATH="$LINK_DIR" "$PY" -m panel.hermes_link.rules_sync --autopilot >/dev/null) \
    && pass "SOUL.md has your rules and the autopilot section." || fail "Couldn't update SOUL.md."

# 2. Lane health: lanes you said are out right now are paused on this phone (pauses only; this
#    file can never switch a lane on). Copilot's pause ends by itself on 1 January.
PYTHONPATH="$LINK_DIR" OPENCODE_JOBS_DB="$DB" "$PY" - <<'PY' && pass "Paused lanes you said are out: Codex (full), Copilot (until January), Folder Agent (not working)." || fail "Couldn't write the lane-health file."
import json
from panel.register import lane_overrides_path
from panel.hermes_link import common
path = lane_overrides_path()
try:
    data = json.loads(path.read_text(encoding="utf-8"))
except (OSError, ValueError):
    data = {}
paused = data.setdefault("paused", {})
seed = {
    "codex": {"why": "Codex is full (Micah, 21 Dec 2026)", "source": "micah"},
    "copilot-agent": {"why": "Copilot is out of credits until January (Micah, 24 Dec 2026)",
                      "source": "micah", "until": "2027-01-01"},
    "folder-agent": {"why": "the chatbot folder watch isn't working (Micah, 24 Dec 2026)", "source": "micah"},
}
for name, entry in seed.items():
    paused.setdefault(name, entry)
common.write_private(path, json.dumps(data, indent=1, sort_keys=True))
PY

# 2b. Working memory: load only what a task needs and drop it when the task is done.
#     These are Hermes's own settings (compression cap, old tool-output trimming, idle
#     compaction, small delegation fan-out), plus the micah-guard plugin and job cards.
mkdir -p "$HOME/hermes-jobs/cards/done"
chmod 700 "$HOME/hermes-jobs/cards" "$HOME/hermes-jobs/cards/done"
MEM_OK=1
for kv in "compression.threshold_tokens 64000" "compression.proactive_prune_tokens 32000" \
          "compression.proactive_prune_min_result_chars 4000" "compression.idle_compact_after_seconds 1800" \
          "compression.protect_first_n 1" "compression.protect_last_n 12" \
          "delegation.max_concurrent_children 3" "delegation.max_iterations 60" "delegation.max_spawn_depth 1"; do
    hermes config set $kv >>"$HERMES_HOME/logs/autopilot-install.log" 2>&1 || MEM_OK=0
done
[ "$MEM_OK" = 1 ] && pass "Working memory: chats compress at 64k tokens, old tool output is trimmed at 32k, idle chats compact after 30 min, at most 3 helpers at once." \
    || fail "Couldn't apply some working-memory settings (details in ~/.hermes/logs/autopilot-install.log)."
mkdir -p "$HERMES_HOME/plugins/micah-guard"
cp "$LINK_DIR/panel/hermes_link/plugin/micah_guard/plugin.yaml" "$LINK_DIR/panel/hermes_link/plugin/micah_guard/__init__.py" \
    "$HERMES_HOME/plugins/micah-guard/" \
    && hermes plugins enable micah-guard >>"$HERMES_HOME/logs/autopilot-install.log" 2>&1 \
    && pass "micah-guard is on: legal text never reaches a DeepSeek model, and an over-budget chat saves a job card first." \
    || fail "Couldn't turn on the micah-guard plugin (details in ~/.hermes/logs/autopilot-install.log)."

# 3. Scripts the scheduler runs (Hermes only runs scripts from ~/.hermes/scripts).
write_script() {  # name, module and arguments
    local name="$1"; shift
    cat > "$SCRIPTS/$name" <<EOF
#!/usr/bin/env bash
# Written by install_hermes_autopilot.sh. Prints nothing unless something needs Micah.
cd '$LINK_DIR' || { echo "Hermes autopilot: the code folder $LINK_DIR is missing. Run the setup line again."; exit 1; }
$ENVLINE
exec '$PY' -m $*
EOF
    chmod 700 "$SCRIPTS/$name"
}
write_script micah-watch.sh panel.hermes_link.watch
write_script micah-intake.sh panel.hermes_link.intake --quiet
write_script micah-usage.sh panel.hermes_link.usage_view --quiet
write_script micah-morning.sh panel.hermes_link.watch --digest
write_script micah-tidy.sh panel.hermes_link.tidy
pass "Scheduler scripts are in $SCRIPTS."

# 4. Scheduled jobs (no model calls, so they cost no tokens). Made once, by name.
have_job() {
    "$PY" - "$HERMES_HOME/cron/jobs.json" "$1" <<'PY'
import json, sys
try:
    data = json.load(open(sys.argv[1], encoding="utf-8-sig"))
except (OSError, ValueError):
    sys.exit(1)
jobs = data.get("jobs", []) if isinstance(data, dict) else data
sys.exit(0 if any(isinstance(j, dict) and j.get("name") == sys.argv[2] for j in jobs) else 1)
PY
}
add_job() {  # name schedule script
    if have_job "$1"; then pass "Scheduled job $1 is already set."; return; fi
    if hermes cron create "$2" --name "$1" --no-agent --script "$3" --deliver local \
           --timezone "$TZ_NAME" >>"$HERMES_HOME/logs/autopilot-install.log" 2>&1 && have_job "$1"; then
        pass "Scheduled job $1 ($2)."
    else
        fail "Couldn't add scheduled job $1 (details in ~/.hermes/logs/autopilot-install.log). The backup loop still runs it."
    fi
}
add_job micah-watch "every 30m" micah-watch.sh
add_job micah-intake "every 10m" micah-intake.sh
add_job micah-usage "0 6 * * *" micah-usage.sh
add_job micah-morning "30 7 * * *" micah-morning.sh
add_job micah-tidy "0 3 * * *" micah-tidy.sh

# 4b. GitHub labels Hermes reads (a title that starts "Hermes:" works too, which is easier on the phone).
if command -v gh >/dev/null 2>&1; then
    for repo in Opencode- uclrcde apccs; do
        for label in "hermes-job:5319e7:Hermes takes this job" "big:fbca04:Big job: goes to Muse as one batch" \
                     "night:0e2a47:Runs overnight while charging on Wi-Fi"; do
            IFS=: read -r name color text <<<"$label"
            gh api -X POST "repos/someonee12345678-hue/$repo/labels" -f name="$name" -f color="$color" \
                -f description="$text" >/dev/null 2>&1 || true
        done
    done
    pass "GitHub labels hermes-job, big and night are ready."
fi

# 5. Commands for Micah: hermes-status and hermes-usage.
for pair in "hermes-status:panel.hermes_link.status" "hermes-usage:panel.hermes_link.usage_view"; do
    cmd="${pair%%:*}"; mod="${pair#*:}"
    printf '#!/usr/bin/env bash\ncd %q || exit 1\n%s\nexec %q -m %s "$@"\n' "$LINK_DIR" "$ENVLINE" "$PY" "$mod" > "$BIN/$cmd"
    chmod 755 "$BIN/$cmd"
done
pass "Commands: hermes-status (what needs attention) and hermes-usage (every meter)."

# 6. Backup for the scheduler: if Hermes's own scheduler stops, this loop runs the watch and
#    intake itself (every 10 minutes) until the scheduler is back.
cat > "$BOOT" <<BOOTEOF
#!/data/data/com.termux/files/usr/bin/bash
exec 9>"\$HOME/.hermes/autopilot-boot.lock"
command -v flock >/dev/null 2>&1 && ! flock -n 9 && exit 0
sleep 300
while true; do
    last=\$(cat "\$HOME/hermes-jobs/.watch-last" 2>/dev/null || echo 0)
    if [ \$(( \$(date +%s) - last )) -gt 4500 ]; then
        ( cd '$LINK_DIR' && $ENVLINE && '$PY' -m panel.hermes_link.watch --scheduler-down \
          && '$PY' -m panel.hermes_link.intake --quiet ) >> "\$HOME/.hermes/logs/autopilot-backup.log" 2>&1
    fi
    sleep 600
done
BOOTEOF
chmod 700 "$BOOT"
pkill -f "termux/boot/hermes-autopilot" 2>/dev/null; sleep 1
nohup bash "$BOOT" >/dev/null 2>&1 </dev/null &
pass "Backup loop for the scheduler is running and starts with the phone."

# 7. First run, so you see the result now.
echo
echo "Checking everything once now..."
WATCH_OUT=$(bash "$SCRIPTS/micah-watch.sh" 2>&1); WATCH_RC=$?
if [ $WATCH_RC -ne 0 ]; then
    fail "The health check didn't run: $(echo "$WATCH_OUT" | tail -1)"
elif [ -n "$WATCH_OUT" ]; then
    echo "The health check found these (they're also in hermes-status):"
    echo "$WATCH_OUT" | sed 's/^/  - /'
else
    pass "Health check ran: nothing needs you."
fi
INTAKE_OUT=$(bash "$SCRIPTS/micah-intake.sh" 2>&1) && [ -z "$INTAKE_OUT" ] \
    && pass "GitHub intake ran: start an issue title with \"Hermes:\" (or label it hermes-job) and Hermes takes it within 10 minutes." \
    || fail "GitHub intake: $(echo "$INTAKE_OUT" | tail -2 | tr '\n' ' ')"
bash "$SCRIPTS/micah-usage.sh" >/dev/null 2>&1 && [ -s "$HOME/hermes-jobs/USAGE.md" ] \
    && pass "Usage view ready: type hermes-usage." || fail "Usage view didn't run."

# 8. Restart Hermes's gateway so the new settings and the plugin load (its start-up script brings it back).
if pgrep -f "hermes gateway" >/dev/null 2>&1; then
    pkill -f "hermes gateway run" 2>/dev/null
    if ! pgrep -f "termux/boot/hermes-brain" >/dev/null 2>&1 && [ -x "$HOME/.termux/boot/hermes-brain" ]; then
        nohup bash "$HOME/.termux/boot/hermes-brain" >/dev/null 2>&1 </dev/null &
    fi
    pass "Hermes restarted with the new memory settings (start a new chat to use them)."
fi

echo
if [ "$FAILS" -eq 0 ] && [ -z "$WATCH_OUT" ]; then
    echo "ALL SET. Hermes now runs on its own and only tells you about problems."
elif [ "$FAILS" -eq 0 ]; then
    echo "SET UP. Hermes runs on its own now. The health check items above need a look; send a screenshot to Claude if they don't clear."
else
    echo "DONE WITH $FAILS PROBLEM(S) above. Send a screenshot of this screen to Claude."
fi
