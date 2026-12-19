#!/usr/bin/env bash
# Phone runner watchdog (19 Dec 2026).
#
# Micah's rule: a stall must never wait on him, and he is told at once when something can't recover.
# On 19 Dec the runner stopped taking jobs and a Folder Agent update sat untouched until he restarted
# it by hand. This loop checks the runner every few minutes:
#   - not running, or its heartbeat is stale -> stop what is left of it and start it again;
#   - three checks in a row that needed a restart -> open one issue in the workflows repo (and a phone
#     notification when Termux:API is there) saying the runner could not restart itself;
#   - healthy again after that -> comment and close that issue.
# A STOP file (~/STOP-phone-runner) means "leave it alone": the watchdog never starts the runner then.
# The runner starts this script when it isn't running, and install.sh plus the Termux:Boot script
# start it too, so each keeps the other alive. Nothing here prints or stores a secret.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNNER="${PHONE_RUNNER_FILE:-$HERE/phone_runner.py}"
PYTHON="${PHONE_RUNNER_PYTHON:-python3}"
LOG="${PHONE_RUNNER_LOG:-$HOME/phone-runner.log}"
WD_LOG="${PHONE_WATCHDOG_LOG:-$HOME/phone-watchdog.log}"
LOCK="$HOME/.phone-runner.lock"
HEARTBEAT="$HOME/.phone-runner-heartbeat"
STOP_FILE="$HOME/STOP-phone-runner"
PID_FILE="$HOME/.phone-watchdog.pid"
FAILS_FILE="$HOME/.phone-watchdog-fails"
ALERT_FILE="$HOME/.phone-watchdog-alert"
INTERVAL="${PHONE_WATCHDOG_INTERVAL:-300}"
# A runner between jobs writes its heartbeat every poll (about 2 minutes).
IDLE_STALE="${PHONE_WATCHDOG_STALE:-1200}"
# A runner in the middle of a job (an app build, a harvest) may be quiet much longer.
BUSY_STALE="${PHONE_WATCHDOG_BUSY_STALE:-10800}"
ALERT_AFTER="${PHONE_WATCHDOG_ALERT_AFTER:-3}"
GH="${PHONE_WATCHDOG_GH:-gh}"
ALERT_REPO="${PHONE_WATCHDOG_REPO:-someonee12345678-hue/workflows}"
ALERT_TITLE="Phone runner stopped and could not restart itself"

log() { printf '%s watchdog: %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" >>"$WD_LOG"; }

runner_pid() {
    # The runner's own lock file holds its pid; only a live phone_runner.py counts.
    local pid
    pid="$(cat "$LOCK" 2>/dev/null | tr -dc '0-9')"
    [ -n "$pid" ] || return 1
    kill -0 "$pid" 2>/dev/null || return 1
    if [ -r "/proc/$pid/cmdline" ] && ! tr '\0' ' ' <"/proc/$pid/cmdline" | grep -q "phone_runner.py"; then
        return 1
    fi
    printf '%s' "$pid"
}

heartbeat_age() {
    # Prints the heartbeat's age in seconds and its state (idle/busy), or nothing when it is missing.
    local stamp state now
    [ -r "$HEARTBEAT" ] || return 1
    stamp="$(sed -n 1p "$HEARTBEAT" | tr -dc '0-9')"
    state="$(sed -n 2p "$HEARTBEAT" | tr -dc 'a-z')"
    [ -n "$stamp" ] || return 1
    now="$(date +%s)"
    printf '%s %s' "$((now - stamp))" "${state:-idle}"
}

start_runner() {
    command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock >/dev/null 2>&1
    nohup "$PYTHON" "$RUNNER" >>"$LOG" 2>&1 &
    log "started the runner (pid $!)"
}

stop_runner() {
    local pid="$1" i
    kill "$pid" 2>/dev/null
    for i in 1 2 3 4 5 6 7 8 9 10; do
        kill -0 "$pid" 2>/dev/null || return 0
        sleep 1
    done
    kill -9 "$pid" 2>/dev/null
    log "runner pid $pid did not stop on TERM; killed it"
}

alert() {
    [ -e "$ALERT_FILE" ] && return 0
    local body
    body="The phone runner stopped taking jobs and the watchdog could not get it going after $1 tries. Jobs for the phone (Folder Agent updates and builds) wait until it runs again.

Last thing the watchdog saw: $2

To restart it by hand, open Termux and run:

    pkill -f phone_runner.py; bash ~/repos/Opencode-/phone/install.sh"
    local url
    url="$("$GH" issue create -R "$ALERT_REPO" --title "$ALERT_TITLE" --body "$body" 2>>"$WD_LOG")"
    if [ -n "$url" ]; then
        printf '%s\n' "$url" >"$ALERT_FILE"
        log "opened alert issue $url"
    else
        log "could not open the alert issue"
    fi
    command -v termux-notification >/dev/null 2>&1 && termux-notification --id phone-watchdog \
        --title "Phone runner stopped" --content "It could not restart itself. Open Termux to restart it." \
        >/dev/null 2>&1
    return 0
}

recovered() {
    [ -e "$ALERT_FILE" ] || return 0
    local url
    url="$(cat "$ALERT_FILE")"
    if [ -n "$url" ]; then
        "$GH" issue comment "$url" --body "The phone runner is taking jobs again." >/dev/null 2>>"$WD_LOG"
        "$GH" issue close "$url" >/dev/null 2>>"$WD_LOG"
    fi
    rm -f "$ALERT_FILE"
    command -v termux-notification-remove >/dev/null 2>&1 && termux-notification-remove phone-watchdog >/dev/null 2>&1
    log "runner healthy again; alert closed"
}

check_once() {
    local pid age state limit fails reason=""
    if [ -e "$STOP_FILE" ]; then
        log "STOP file present; leaving the runner alone"
        return 0
    fi
    pid="$(runner_pid)" || pid=""
    if [ -z "$pid" ]; then
        reason="runner not running"
    else
        read -r age state <<<"$(heartbeat_age)" || true
        limit="$IDLE_STALE"
        [ "${state:-}" = "busy" ] && limit="$BUSY_STALE"
        if [ -z "${age:-}" ]; then
            reason="runner pid $pid wrote no heartbeat"
        elif [ "$age" -gt "$limit" ]; then
            reason="runner pid $pid heartbeat ${age}s old (${state:-idle}, limit ${limit}s)"
        fi
    fi
    if [ -z "$reason" ]; then
        rm -f "$FAILS_FILE"
        recovered
        return 0
    fi
    fails="$(cat "$FAILS_FILE" 2>/dev/null | tr -dc '0-9')"
    fails=$(( ${fails:-0} + 1 ))
    printf '%s\n' "$fails" >"$FAILS_FILE"
    log "$reason; restart $fails"
    # A runner that wrote no heartbeat may be an older copy without one: give it one check to update.
    if [ -n "$pid" ] && [ -z "${age:-}" ] && [ "$fails" -lt 2 ]; then
        return 0
    fi
    [ -n "$pid" ] && stop_runner "$pid"
    start_runner
    [ "$fails" -ge "$ALERT_AFTER" ] && alert "$fails" "$reason"
    return 0
}

if [ "${1:-}" = "--once" ]; then
    check_once
    exit 0
fi

# One watchdog at a time.
old="$(cat "$PID_FILE" 2>/dev/null | tr -dc '0-9')"
if [ -n "$old" ] && [ "$old" != "$$" ] && kill -0 "$old" 2>/dev/null \
        && tr '\0' ' ' <"/proc/$old/cmdline" 2>/dev/null | grep -q "watchdog.sh"; then
    exit 0
fi
printf '%s\n' "$$" >"$PID_FILE"
log "watching the runner every ${INTERVAL}s"
while true; do
    check_once
    sleep "$INTERVAL"
done
