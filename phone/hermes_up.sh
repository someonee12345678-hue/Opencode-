#!/usr/bin/env bash
# Starts Hermes again after Termux was closed or killed (the start-up scripts only run when the
# phone boots), opens the port the Hermes Mobile app connects to, and checks the legal guard and
# the job tools. Safe to run any time; it only starts what isn't running.
#   curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/<commit>/phone/hermes_up.sh | bash
set -uo pipefail
main() {
    BRANCH="${HERMES_LINK_BRANCH:-claude/hermes-two-way-link}"
    MAIN="$HOME/repos/Opencode-"
    WT="$HOME/repos/opencode-hermes-link"
    HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
    PY="$(command -v python || command -v python3)"
    SCRIPTS="$HERMES_HOME/scripts"
    BOOT="$HOME/.termux/boot"
    PORT="${HERMES_DASHBOARD_PORT:-9119}"
    APP_PORT="${HERMES_APP_PORT:-9120}"
    FAILS=0
    pass() { echo "PASS $*"; }
    fail() { echo "FAIL $*"; FAILS=$((FAILS + 1)); }
    up() { local c; c=$(curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:$1/" 2>/dev/null); [ -n "$c" ] && [ "$c" != "000" ]; }
    gateway_up() { pgrep -f "hermes gateway" >/dev/null 2>&1; }
    cd "$HOME" || exit 1
    mkdir -p "$HERMES_HOME/logs"
    command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock 2>/dev/null
    echo "== Starting Hermes again (about a minute) =="

    # 0. Latest code from the Hermes branch (the code folder the scheduled jobs use).
    if [ -n "${HERMES_AUTOPILOT_LINK_DIR:-}" ]; then
        WT="$HERMES_AUTOPILOT_LINK_DIR"  # tests: use this checkout as it is
    elif [ -d "$MAIN/.git" ] && git -C "$MAIN" fetch -q origin "$BRANCH" 2>/dev/null; then
        git -C "$MAIN" worktree remove --force "$WT" 2>/dev/null
        git -C "$MAIN" worktree prune 2>/dev/null
        git -C "$MAIN" worktree add -q --detach "$WT" FETCH_HEAD 2>/dev/null
    fi

    # 1. The Hermes Mobile app connects to Hermes on port 9120, which Hermes only opens when its
    #    web workspace is on. It stays on this phone only (127.0.0.1).
    local changed=0
    if [ "$(hermes config get webapp.enabled 2>/dev/null | tr -d '[:space:]')" != "true" ]; then
        hermes config set webapp.enabled true >/dev/null 2>&1 \
            && hermes config set webapp.host 127.0.0.1 >/dev/null 2>&1 && changed=1
    fi
    if [ "$changed" = 1 ] && gateway_up; then
        pkill -f "hermes gateway run" 2>/dev/null; sleep 2   # it reads that setting only at start
    fi

    # 2. Everything Hermes starts at boot, unless it is already up another way.
    local started=0 f
    for f in "$BOOT"/hermes-*; do
        [ -f "$f" ] || continue
        pgrep -f "$f" >/dev/null 2>&1 && continue
        case "$f" in
            *hermes-brain*) gateway_up && continue ;;
            *hermes-dashboard*) up "$PORT" && continue ;;
        esac
        nohup bash "$f" >/dev/null 2>&1 </dev/null &
        started=$((started + 1))
    done
    [ "$started" -gt 0 ] && echo "Started $started Hermes start-up script(s); waiting for them..."

    local i
    for i in $(seq 1 30); do
        gateway_up && up "$PORT" && up "$APP_PORT" && break
        sleep 4
    done
    if gateway_up; then pass "Hermes is running."
    else fail "Hermes didn't start. Last lines of its log: $(tail -n 3 "$HERMES_HOME/logs/gateway.log" 2>/dev/null | tr '\n' ' ')"; fi
    if up "$PORT"; then pass "Browser dashboard is up at 127.0.0.1:$PORT."
    else fail "The browser dashboard didn't answer. Last lines of its log: $(tail -n 3 "$HERMES_HOME/logs/dashboard.log" 2>/dev/null | tr '\n' ' ')"; fi
    if up "$APP_PORT"; then pass "Hermes Mobile's port $APP_PORT is open: close and reopen the app and it should connect."
    else fail "Port $APP_PORT for Hermes Mobile didn't open: $(hermes webapp --status 2>&1 | grep -v '^[[:space:]]*$' | tail -2 | tr '\n' ' ')"; fi

    # 3. The legal guard (plugin plus its backup copy, tested) and the shared job tools.
    if [ -f "$WT/phone/hermes_autopilot_parts.sh" ]; then
        LINK_DIR="$WT"
        # shellcheck source=hermes_autopilot_parts.sh
        . "$WT/phone/hermes_autopilot_parts.sh"
        guard_on
    else
        fail "The code folder $WT is missing. Paste the Hermes setup line again."
    fi
    local mcp_out
    mcp_out=$(timeout 90 hermes mcp test panel_jobs 2>&1)
    if [ $? -eq 0 ]; then
        pass "Shared job tools answer (new chats get them; the chat screen may show them only after the first message)."
    else
        fail "Shared job tools didn't start: $(echo "$mcp_out" | grep -v '^[[:space:]]*$' | tail -2 | tr '\n' ' ')"
    fi
    echo
    if [ "$FAILS" -eq 0 ]; then echo "ALL RUNNING."; else echo "DONE WITH $FAILS PROBLEM(S) above. Send a screenshot of this screen to Claude."; fi
}
main "$@" </dev/null
