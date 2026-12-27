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
guard_plugin_enabled() { plugin_enabled micah-guard; }

plugin_enabled() {
    hermes plugins show "$1" 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' \
        | grep -qiE '^[[:space:]]*status:[[:space:]]*enabled[[:space:]]*$'
}

guard_enable_by_config() { plugin_enable_by_config micah-guard; }

plugin_enable_by_config() {  # add a plugin to plugins.enabled without the package rebuild
    local name="$1" current merged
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
if sys.argv[1] not in names:
    names.append(sys.argv[1])
print(json.dumps(names))' "$name") || return 1
    ap_log "plugins.enabled: $current -> $merged"
    hermes config set plugins.enabled "$merged" >>"$AP_LOG" 2>&1
}

NEED_RESTART=0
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
        plugin_ok=1; NEED_RESTART=1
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

gateway_up() { pgrep -f "gateway run" >/dev/null 2>&1; }

restart_gateway() {  # so a newly switched-on plugin, hook or setting loads
    gateway_up || return 0
    local i
    if pgrep -f "termux/boot/hermes-brain" >/dev/null 2>&1; then
        # The brain start-up script restarts the gateway by itself when it stops.
        ap_log "stopping the gateway; the brain start-up script brings it back"
        pkill -f "gateway run" 2>/dev/null
        sleep 3
    else
        ap_log "hermes gateway restart"
        timeout 120 hermes gateway restart >>"$AP_LOG" 2>&1
    fi
    for i in $(seq 1 45); do gateway_up && break; sleep 2; done
    if ! gateway_up && [ -x "$HOME/.termux/boot/hermes-brain" ]; then
        nohup bash "$HOME/.termux/boot/hermes-brain" >/dev/null 2>&1 </dev/null &
        sleep 5
    fi
    if gateway_up; then pass "Hermes restarted so the new settings load (start a new chat to use them)."
    else fail "Hermes didn't come back after the restart: $(tail -n 2 "$HERMES_HOME/logs/gateway.log" 2>/dev/null | tr '\n' ' ')"; fi
}

gateway_cpu() {  # the gateway's CPU use over a 20-second sample, in percent (ps shows an average since start)
    local pid t1 t2 tick
    pid=$(pgrep -f "gateway run" | head -n 1); [ -n "$pid" ] || return 1
    tick=$(getconf CLK_TCK 2>/dev/null || echo 100)
    t1=$(awk '{print $14 + $15}' "/proc/$pid/stat" 2>/dev/null) || return 1
    sleep 20
    t2=$(awk '{print $14 + $15}' "/proc/$pid/stat" 2>/dev/null) || return 1
    echo $(( (t2 - t1) * 100 / (tick * 20) ))
}

# --- Local model only when it is needed ---------------------------------------------------
# llama-server (the last fallback when every cloud model fails) held about 40% of the phone's
# memory all day. llama-on-demand takes its place on port 8080 and runs the model only while a
# request needs it, stopping it after 10 idle minutes.

local_model_on_demand() {
    local bin="${PREFIX:-$HOME/.local}/bin" boot="$HOME/.termux/boot/hermes-brain" args pid i
    command -v llama-server >/dev/null 2>&1 || [ -f "$HERMES_HOME/local-model.json" ] || return 0   # no local model
    mkdir -p "$bin"
    printf '#!/usr/bin/env bash\nexec %q %q "$@"\n' "$PY" "$LINK_DIR/phone/llama_on_demand.py" > "$bin/llama-on-demand"
    chmod 755 "$bin/llama-on-demand"
    if [ -f "$boot" ] && grep -q "nohup llama-server " "$boot"; then
        cp "$boot" "$boot.bak-local-model"
        sed -i -e 's/nohup llama-server /nohup llama-on-demand /' \
               -e 's/pgrep -f "llama-server\.\*--port 8080"/pgrep -f "llama.(server|on.demand).*--port 8080"/' "$boot"
    fi
    # Which model wakes up: a Qwen4 file on the phone that fits in memory (under 10 GB) if there is
    # one, else the one the phone has now. Nothing is downloaded.
    local found choice=""
    found=$(find "$HOME/llm-models" "$HOME/llm-qwen4" -name '*.gguf' -size +100M 2>/dev/null | sort)
    if [ -n "$found" ]; then
        echo "Local model files on this phone:"
        while IFS= read -r f; do
            echo "  - $(basename "$f") ($(( $(stat -c %s "$f") / 1073741824 )) GB)"
            case "$(basename "$f")" in
                *-0000[2-9]-of-*) ;;
                *[Qq]wen4*) [ "$(stat -c %s "$f")" -lt 10737418240 ] && [ -z "$choice" ] && choice="$f" ;;
            esac
        done <<<"$found"
    fi
    if [ -n "$choice" ]; then
        echo "$choice" > "$HERMES_HOME/local-model.txt"
        pass "The backup brain's local model is now $(basename "$choice")."
    fi
    # Swap the running model for the on-demand stand-in, with the same settings.
    pid=$(pgrep -f "llama-server.*--port 8080" | head -n 1)
    if [ -n "$pid" ]; then
        args=$(tr '\0' '\n' < "/proc/$pid/cmdline" 2>/dev/null | tail -n +2)
        kill "$pid" 2>/dev/null
        for i in $(seq 1 20); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
        mapfile -t argv <<<"$args"
        nohup "$bin/llama-on-demand" "${argv[@]}" >>"$HERMES_HOME/logs/llama-server.log" 2>&1 </dev/null &
    elif ! pgrep -f "llama.on.demand.*--port 8080" >/dev/null 2>&1; then
        local gguf
        gguf=$(ls "$HOME"/llm-models/*.gguf 2>/dev/null | head -n 1)
        [ -n "$gguf" ] && nohup "$bin/llama-on-demand" -m "$gguf" --host 127.0.0.1 --port 8080 --alias local \
            -c 8192 -t 4 >>"$HERMES_HOME/logs/llama-server.log" 2>&1 </dev/null &
    fi
    for i in $(seq 1 10); do curl -s http://127.0.0.1:8080/health 2>/dev/null | grep -q sleeping && break; sleep 1; done
    if curl -s http://127.0.0.1:8080/health 2>/dev/null | grep -q sleeping \
       && ! pgrep -f "llama-server.*--port 8080" >/dev/null 2>&1; then
        pass "The local model now sleeps until every cloud model fails, then wakes for the request and sleeps again after 10 idle minutes (frees about 40% of memory)."
    elif pgrep -f "llama.on.demand.*--port 8080" >/dev/null 2>&1; then
        pass "The local model runs only when needed."
    else
        fail "The local model's on-demand switch didn't start: $(tail -n 2 "$HERMES_HOME/logs/llama-server.log" 2>/dev/null | tr '\n' ' ')"
    fi
}

# --- Shared job tools without the MCP package -----------------------------------------------
# Hermes's MCP client needs the 'mcp' package, which Hermes on Termux doesn't have, and installing
# it means the package rebuild that gets Termux stopped. The micah-jobs plugin gives Hermes the
# same eight tools; each call runs the panel's job code as a short separate process.

JOBS_DB="${JOBS_DB:-$HOME/.local/state/opencode-jobs/jobs.sqlite3}"

jobs_tools_on() {
    local dir="$HERMES_HOME/plugins/micah-jobs" out
    mkdir -p "$dir" "$(dirname "$JOBS_DB")"
    cp "$LINK_DIR/panel/hermes_link/plugin/micah_jobs/plugin.yaml" \
       "$LINK_DIR/panel/hermes_link/plugin/micah_jobs/__init__.py" "$dir/" \
        || { fail "Couldn't copy the job tools into $dir."; return; }
    "$PY" -c 'import json, sys; json.dump({"python": sys.argv[1], "link_dir": sys.argv[2], "db": sys.argv[3]}, open(sys.argv[4], "w"))' \
        "$PY" "$LINK_DIR" "$JOBS_DB" "$dir/link.json"
    (cd "$LINK_DIR" && PYTHONPATH="$LINK_DIR" OPENCODE_JOBS_DB="$JOBS_DB" "$PY" -m panel.hermes_link.mcp_server --tools) \
        >"$dir/tools.json" 2>>"$AP_LOG" || { fail "Couldn't list the job tools."; return; }
    plugin_enabled micah-jobs || { plugin_enable_by_config micah-jobs && NEED_RESTART=1; }
    hermes tools enable micah_jobs --platform cli >>"$AP_LOG" 2>&1 || true
    # The old MCP entry can't start without the package and slows every new chat: take it out.
    if hermes config get mcp_servers.panel_jobs >/dev/null 2>&1 \
       && ! "$PY" -c 'import mcp' >/dev/null 2>&1; then
        hermes config unset mcp_servers.panel_jobs >>"$AP_LOG" 2>&1
    fi
    out=$(HOME="$HOME" "$PY" -c '
import importlib.util, sys
spec = importlib.util.spec_from_file_location("micah_jobs_check", sys.argv[1])
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
print(mod._run("lanes_list", {}))' "$dir/__init__.py" 2>&1)
    ap_log "job tools check: $out"
    if plugin_enabled micah-jobs && echo "$out" | grep -q '^\['; then
        pass "Shared job tools are in Hermes (8 tools, no extra package): new chats can list, start and hand on jobs."
    else
        fail "Shared job tools didn't pass their check: $(echo "$out" | tail -1 | cut -c1-200)"
    fi
}

# --- One background process instead of three loops -----------------------------------------
# Android stops Termux ("signal 9") when it keeps too many child processes. The job worker, the
# GitHub relay and the scheduler backup now run in one Python process (panel.hermes_link.supervisor).

supervisor_on() {
    local boot="$HOME/.termux/boot/hermes-link" bin="${PREFIX:-$HOME/.local}/bin"
    mkdir -p "$HOME/.termux/boot" "$HERMES_HOME/logs"
    cat > "$boot" <<BOOTEOF
#!/data/data/com.termux/files/usr/bin/bash
# One process for the job worker, the GitHub relay and the scheduler backup (written by Hermes autopilot).
exec 9>"\$HOME/.hermes/link-boot.lock"
command -v flock >/dev/null 2>&1 && ! flock -n 9 && exit 0
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock
cd '$LINK_DIR' || exit 1
export OPENCODE_JOBS_DB='$JOBS_DB' PYTHONPATH='$LINK_DIR' PATH='$bin':"\$PATH"
exec '$PY' -m panel.hermes_link.supervisor >> "\$HOME/.hermes/logs/link-supervisor.log" 2>&1
BOOTEOF
    chmod 700 "$boot"
    # Stop the old loops (their steps go back to the queue and are picked up again).
    pkill -f "termux/boot/hermes-autopilot" 2>/dev/null
    pkill -f "termux/boot/hermes-link" 2>/dev/null
    pkill -f "panel.hermes_link.supervisor" 2>/dev/null
    pkill -f "panel.hermes_link.worker" 2>/dev/null
    pkill -f "panel.hermes_link.github_relay" 2>/dev/null
    rm -f "$HOME/.termux/boot/hermes-autopilot"
    sleep 1
    nohup bash "$boot" >/dev/null 2>&1 </dev/null &
    sleep 3
    if pgrep -f "panel.hermes_link.supervisor" >/dev/null 2>&1; then
        pass "Background work is one process now (job worker, GitHub relay, scheduler backup), so Android is less likely to stop Termux."
    else
        fail "The background process didn't start: $(tail -n 2 "$HERMES_HOME/logs/link-supervisor.log" 2>/dev/null | tr '\n' ' ')"
    fi
}

# ---------- Hermes takes no jobs (Micah, 27 Dec 2026) ----------
# "I do not want it to be taking jobs." "Hermes is just a client that takes apis." So the job worker,
# the GitHub relay, the job intake and the job tools are turned off on this phone, and SOUL.md tells
# Hermes it is Micah's own client. Hermes itself, the legal guard, the dashboard, the app port, the
# health check, the usage view and the local model on demand stay as they are. Safe to run again.
plugin_disable_by_config() {  # take a plugin out of plugins.enabled
    local name="$1" current kept
    current=$(hermes config get plugins.enabled --json 2>/dev/null) || return 0
    kept=$(printf '%s' "$current" | "$PY" -c '
import json, sys
try:
    value = json.loads(sys.stdin.read() or "[]")
except ValueError:
    value = []
if isinstance(value, str):
    value = [value]
if not isinstance(value, list):
    value = []
print(json.dumps([str(v) for v in value if str(v).strip() and str(v) != sys.argv[1]]))' "$name") || return 1
    [ "$kept" = "$current" ] && return 0
    ap_log "plugins.enabled: $current -> $kept"
    hermes config set plugins.enabled "$kept" >>"$AP_LOG" 2>&1 && NEED_RESTART=1
}

pickup_off() {
    local noop f left
    noop='#!/usr/bin/env bash
# Job intake is off (Micah, 27 Dec 2026: Hermes is his client, not a job lane).
exit 0'
    # 1. Nothing restarts the job loops when the phone or Termux starts.
    rm -f "$HOME/.termux/boot/hermes-link" "$HOME/.termux/boot/hermes-autopilot" "$HOME/.termux/boot/hermes-pickup"
    command -v termux-job-scheduler >/dev/null 2>&1 && termux-job-scheduler --cancel --job-id 7071 >/dev/null 2>&1
    # 2. The loops that are running now stop.
    pkill -f "termux/boot/hermes-(link|autopilot|pickup)" 2>/dev/null
    pkill -f "panel\.hermes_link\.(supervisor|worker|github_relay)" 2>/dev/null
    pkill -f "hermes_pickup/pickup\.py" 2>/dev/null
    # 3. Hermes's scheduled intake (GitHub issues to jobs, PR rescue) does nothing from now on.
    mkdir -p "$SCRIPTS"
    for f in "$SCRIPTS/micah-intake.sh" "$SCRIPTS/micah-pickup.sh"; do
        [ -f "$f" ] && printf '%s\n' "$noop" > "$f" && chmod 700 "$f"
    done
    # 4. Hermes no longer has the job tools (take, check in, finish a job step).
    plugin_disable_by_config micah-jobs
    # 5. SOUL.md: the autopilot section is swapped for "you are Micah's client" (a .bak is kept).
    (cd "$LINK_DIR" && PYTHONPATH="$LINK_DIR" "$PY" -m panel.hermes_link.rules_sync --client >>"$AP_LOG" 2>&1)
    sleep 1
    left=$(pgrep -f "panel\.hermes_link\.(supervisor|worker|github_relay)|hermes_pickup/pickup\.py" 2>/dev/null | head -n 1)
    if [ -n "$left" ]; then
        fail "A job loop is still running (process $left). Restart Termux and paste this line again."
    elif [ -f "$SCRIPTS/micah-intake.sh" ] && ! grep -q "intake is off\|pickup is off" "$SCRIPTS/micah-intake.sh"; then
        fail "Couldn't turn off the scheduled job intake ($SCRIPTS/micah-intake.sh)."
    elif ! grep -q "^# Hermes is Micah's client" "$HERMES_HOME/SOUL.md" 2>/dev/null; then
        fail "Couldn't update SOUL.md to say Hermes takes no jobs (details in ~/.hermes/logs/autopilot-install.log)."
    else
        pass "Hermes takes no jobs: the job worker, GitHub relay, job intake and job tools are off, and SOUL.md says Hermes is your own client."
    fi
}
