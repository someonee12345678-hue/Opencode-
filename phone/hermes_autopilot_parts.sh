# Parts of the Hermes autopilot that need more than one way in on a real phone. Sourced by
# install_hermes_autopilot.sh and hermes_autopilot_fix.sh; expects LINK_DIR, HERMES_HOME, PY,
# SCRIPTS, pass() and fail(). Safe to run again: every step checks first and only adds.
#
# Why these need fallbacks (found on Micah's phone, 25 Dec 2026):
# - `hermes plugins enable` rebuilds Hermes's Python packages first, and on Termux that rebuild
#   stops on pillow-heif or gets Termux killed for memory. The guard needs no packages, so it is
#   switched on in Hermes's settings instead.
# - Hermes's Python on Termux has no time-zone database, so `--timezone America/Vancouver` is
#   refused. Without it a job runs on the phone's own clock, which is already Vancouver time.

AP_LOG="${AP_LOG:-$HERMES_HOME/logs/autopilot-install.log}"
GUARD_DIR="$HERMES_HOME/plugins/micah-guard"
HOOK_DIR="$HERMES_HOME/agent-hooks"
HOOK_PY="$HOOK_DIR/micah-guard-hook.py"
TZ_NAME="${TZ_NAME:-America/Vancouver}"

ap_log() { echo "--- $(date '+%Y-%m-%d %H:%M:%S') $*" >>"$AP_LOG"; }

# The guard counts as on only when Hermes itself says so (plugin) or a test turn is stopped (hook).
guard_plugin_enabled() {
    hermes plugins show micah-guard 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' \
        | grep -qiE '^[[:space:]]*status:[[:space:]]*enabled[[:space:]]*$'
}

guard_enable_by_config() {  # add micah-guard to plugins.enabled without the package rebuild
    local current merged
    current=$(hermes config get plugins.enabled --json 2>/dev/null) || current="[]"
    merged=$(printf '%s' "$current" | "$PY" -c '
import json, sys
try:
    value = json.loads(sys.stdin.read() or "[]")
except ValueError:
    value = []
if isinstance(value, str):
    value = [value]
if not isinstance(value, list):
    value = []
names = [str(v) for v in value if str(v).strip()]
if "micah-guard" not in names:
    names.append("micah-guard")
print(json.dumps(names))') || return 1
    ap_log "plugins.enabled: $current -> $merged"
    hermes config set plugins.enabled "$merged" >>"$AP_LOG" 2>&1
}

GUARD_WHY=""
guard_hook_install() {  # second layer: the same legal checks as a Hermes shell hook
    GUARD_WHY="couldn't copy the hook file"
    mkdir -p "$HOOK_DIR" && chmod 700 "$HOOK_DIR" || return 1
    cp "$LINK_DIR/panel/hermes_link/plugin/micah_guard_hook.py" "$HOOK_PY" && chmod 700 "$HOOK_PY" || return 1
    local cmd_llm="$PY $HOOK_PY pre_llm_call" cmd_tool="$PY $HOOK_PY pre_tool_call" current merged
    current=$(hermes config get hooks --json 2>/dev/null) || current="{}"
    merged=$(printf '%s' "$current" | "$PY" -c '
import json, sys
llm, tool = sys.argv[1], sys.argv[2]
try:
    hooks = json.loads(sys.stdin.read() or "{}")
except ValueError:
    hooks = {}
if not isinstance(hooks, dict):
    hooks = {}
for event, command in (("pre_llm_call", llm), ("pre_tool_call", tool)):
    entries = [e for e in (hooks.get(event) or []) if not (isinstance(e, dict) and "micah-guard-hook" in str(e.get("command")))]
    entries.append({"command": command, "timeout": 20})
    hooks[event] = entries
print(json.dumps(hooks))' "$cmd_llm" "$cmd_tool") || { GUARD_WHY="couldn't read Hermes's hooks setting"; return 1; }
    ap_log "hooks: $current -> $merged"
    local set_out
    set_out=$(hermes config set hooks "$merged" 2>&1); echo "$set_out" >>"$AP_LOG"
    if ! hermes config get hooks --json 2>/dev/null | grep -q "micah-guard-hook"; then
        GUARD_WHY="Hermes didn't save the hook setting: $(echo "$set_out" | grep -v '^[[:space:]]*$' | tail -1)"
        return 1
    fi
    GUARD_WHY="couldn't write Hermes's hook approval file"
    # Consent for exactly these two commands (Hermes's own allowlist file; nothing else is approved).
    "$PY" - "$HERMES_HOME/shell-hooks-allowlist.json" "$cmd_llm" "$cmd_tool" <<'PY' || return 1
import json, os, sys
path, llm, tool = sys.argv[1], sys.argv[2], sys.argv[3]
try:
    data = json.load(open(path, encoding="utf-8-sig"))
except FileNotFoundError:
    data = {}
if not isinstance(data, dict):
    raise SystemExit("allowlist is not readable; left as it is")
approvals = data.get("approvals") if isinstance(data.get("approvals"), list) else []
for event, command in (("pre_llm_call", llm), ("pre_tool_call", tool)):
    if not any(isinstance(e, dict) and e.get("event") == event and e.get("command") == command for e in approvals):
        approvals.append({"event": event, "command": command})
data["approvals"] = approvals
tmp = path + ".tmp"
with open(tmp, "w", encoding="utf-8") as handle:
    json.dump(data, handle, indent=1)
os.chmod(tmp, 0o600)
os.replace(tmp, path)
PY
}

guard_hook_works() {  # a DeepSeek turn with legal words must be stopped; an ordinary one must not
    local legal plain out
    legal=$(mktemp) plain=$(mktemp)
    printf '{"model":"oathbreaker-deepseek","user_message":"Draft the affidavit for court","session_id":"micah-guard-test"}' >"$legal"
    printf '{"model":"oathbreaker-deepseek","user_message":"Sort my photos by date","session_id":"micah-guard-test"}' >"$plain"
    out=$(hermes hooks test pre_llm_call --payload-file "$legal" 2>&1)
    ap_log "hook test (legal): $out"
    if ! echo "$out" | grep -q '"action": *"block"'; then
        GUARD_WHY="the test legal message wasn't stopped. Hermes said: $(echo "$out" | grep -v '^[[:space:]]*$' | tail -3 | tr '\n' ' ')"
        rm -f "$legal" "$plain"; return 1
    fi
    out=$(hermes hooks test pre_llm_call --payload-file "$plain" 2>&1)
    ap_log "hook test (plain): $out"
    rm -f "$legal" "$plain"
    if echo "$out" | grep -q '"action": *"block"'; then
        GUARD_WHY="it also stopped an ordinary message"; return 1
    fi
    GUARD_WHY=""
}

guard_on() {
    local plugin_ok=0 hook_ok=0 out
    mkdir -p "$GUARD_DIR" "$HERMES_HOME/logs"
    cp "$LINK_DIR/panel/hermes_link/plugin/micah_guard/plugin.yaml" \
       "$LINK_DIR/panel/hermes_link/plugin/micah_guard/__init__.py" "$GUARD_DIR/" \
        || { fail "Couldn't copy the micah-guard files into $GUARD_DIR."; return; }
    # Never `hermes plugins enable` here: on Termux it rebuilds Hermes's packages, which fails on
    # pillow-heif and can use so much memory that Android kills Termux (Micah's 25 Dec run). The
    # guard needs no packages, so switching it on in Hermes's settings is all it takes.
    if guard_plugin_enabled; then
        plugin_ok=1
    elif guard_enable_by_config && guard_plugin_enabled; then
        plugin_ok=1
    fi
    if guard_hook_install && guard_hook_works; then hook_ok=1; fi
    if [ "$plugin_ok" = 1 ] && [ "$hook_ok" = 1 ]; then
        pass "DeepSeek legal guard is on twice over (plugin and backup hook): a test legal turn on DeepSeek was stopped."
    elif [ "$plugin_ok" = 1 ]; then
        pass "DeepSeek legal guard is on (plugin)."
        echo "NOTE The backup copy isn't on: $GUARD_WHY"
    elif [ "$hook_ok" = 1 ]; then
        pass "DeepSeek legal guard is on (backup hook): a test legal turn on DeepSeek was stopped."
        fail "The micah-guard plugin is still off, so long chats won't get the job-card nudge yet (details in ~/.hermes/logs/autopilot-install.log)."
    else
        fail "DeepSeek legal guard is NOT on. Don't use the DeepSeek model for anything legal until it is (details in ~/.hermes/logs/autopilot-install.log)."
    fi
}

# --- Scheduled jobs ------------------------------------------------------------------------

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

# A daily time is written in Vancouver time. If the phone's clock is on another zone, move the hour.
local_schedule() {  # schedule -> same schedule on the phone's clock
    local sched="$1" van loc
    case "$sched" in every*|*m|*h) echo "$sched"; return ;; esac
    van=$(TZ="$TZ_NAME" date +%z 2>/dev/null); loc=$(date +%z 2>/dev/null)
    if [ -z "$van" ] || [ "$van" = "$loc" ]; then echo "$sched"; return; fi
    "$PY" -c '
import sys
sched, van, loc = sys.argv[1], sys.argv[2], sys.argv[3]
def mins(z):
    sign = -1 if z[0] == "-" else 1
    return sign * (int(z[1:3]) * 60 + int(z[3:5]))
parts = sched.split()
total = int(parts[1]) * 60 + int(parts[0]) + mins(loc) - mins(van)
parts[0], parts[1] = str(total % 60), str((total // 60) % 24)
print(" ".join(parts))' "$sched" "$van" "$loc" 2>/dev/null || echo "$sched"
}

add_job() {  # name schedule script
    local name="$1" sched="$2" script="$3" out last="" phone_sched
    if have_job "$name"; then pass "Scheduled job $name is already set."; return; fi
    ap_log "cron create $name ($sched)"
    out=$(hermes cron create "$sched" --name "$name" --no-agent --script "$script" --deliver local \
              --timezone "$TZ_NAME" 2>&1); echo "$out" >>"$AP_LOG"
    if ! have_job "$name"; then
        last=$(echo "$out" | grep -i "failed\|error" | tail -1)
        phone_sched=$(local_schedule "$sched")
        out=$(hermes cron create "$phone_sched" --name "$name" --no-agent --script "$script" --deliver local 2>&1)
        echo "$out" >>"$AP_LOG"
    fi
    if ! have_job "$name"; then
        last=$(echo "$out" | grep -i "failed\|error" | tail -1)
        out=$(hermes cron create "$phone_sched" --name "$name" --no-agent --script "$script" 2>&1)
        echo "$out" >>"$AP_LOG"
    fi
    if have_job "$name"; then
        pass "Scheduled job $name ($sched)."
    else
        last=$(echo "$out" | grep -i "failed\|error" | tail -1)
        fail "Couldn't add scheduled job $name: ${last:-no reason given}. The backup loop still runs the watch and intake."
    fi
}

jobs_on() {
    add_job micah-watch "every 30m" micah-watch.sh
    add_job micah-intake "every 10m" micah-intake.sh
    add_job micah-usage "0 6 * * *" micah-usage.sh
    add_job micah-morning "30 7 * * *" micah-morning.sh
    add_job micah-tidy "0 3 * * *" micah-tidy.sh
}

restart_gateway() {  # so a newly switched-on plugin or hook loads
    if pgrep -f "hermes gateway" >/dev/null 2>&1; then
        pkill -f "hermes gateway run" 2>/dev/null
        if ! pgrep -f "termux/boot/hermes-brain" >/dev/null 2>&1 && [ -x "$HOME/.termux/boot/hermes-brain" ]; then
            nohup bash "$HOME/.termux/boot/hermes-brain" >/dev/null 2>&1 </dev/null &
        fi
        pass "Hermes restarted so the guard loads (start a new chat to use it)."
    fi
}
