#!/usr/bin/env bash
# Reruns only the autopilot parts that can fail on a real phone: the DeepSeek legal guard and
# the five scheduled jobs. Everything else from the setup line stays as it is.
#   curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/claude/hermes-two-way-link/phone/hermes_autopilot_fix.sh | bash
set -uo pipefail
main() {
    BRANCH="${HERMES_LINK_BRANCH:-claude/hermes-two-way-link}"
    MAIN="$HOME/repos/Opencode-"
    WT="$HOME/repos/opencode-hermes-link"
    cd "$HOME" || exit 1
    if ! command -v hermes >/dev/null 2>&1; then
        echo "FAIL Hermes isn't installed on this phone."; exit 1
    fi
    if [ -n "${HERMES_AUTOPILOT_LINK_DIR:-}" ]; then
        WT="$HERMES_AUTOPILOT_LINK_DIR"  # tests: use this checkout as it is
    else
        if [ ! -d "$MAIN/.git" ]; then
            echo "FAIL The code folder is missing. Paste the Hermes setup line first."; exit 1
        fi
        git -C "$MAIN" fetch -q origin "$BRANCH" || { echo "FAIL Couldn't fetch the Hermes branch. Check Wi-Fi and paste the line again."; exit 1; }
        git -C "$MAIN" worktree remove --force "$WT" 2>/dev/null
        git -C "$MAIN" worktree prune 2>/dev/null
        git -C "$MAIN" worktree add -q --detach "$WT" FETCH_HEAD || { echo "FAIL Couldn't set up the code folder $WT."; exit 1; }
    fi

    LINK_DIR="$WT"
    HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
    PY="$(command -v python || command -v python3)"
    SCRIPTS="$HERMES_HOME/scripts"
    FAILS=0
    pass() { echo "PASS $*"; }
    fail() { echo "FAIL $*"; FAILS=$((FAILS + 1)); }
    mkdir -p "$HERMES_HOME/logs"
    # shellcheck source=hermes_autopilot_parts.sh
    . "$LINK_DIR/phone/hermes_autopilot_parts.sh"

    command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock 2>/dev/null
    echo "== Fixing the DeepSeek legal guard and the scheduled jobs (about a minute) =="
    guard_on
    for s in micah-watch.sh micah-intake.sh micah-usage.sh micah-morning.sh micah-tidy.sh; do
        [ -x "$SCRIPTS/$s" ] || { fail "The script $s is missing. Paste the Hermes setup line again."; }
    done
    jobs_on
    restart_gateway
    echo
    if [ "$FAILS" -eq 0 ]; then
        echo "ALL FIXED. The legal guard is on and the five scheduled jobs are set."
    else
        echo "DONE WITH $FAILS PROBLEM(S) above. Send a screenshot of this screen to Claude."
    fi
}
main "$@" </dev/null
