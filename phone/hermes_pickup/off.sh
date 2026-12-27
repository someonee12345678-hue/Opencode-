#!/usr/bin/env bash
# Hermes pickup OFF: one line turns off the job pickup check on this phone.
# Micah, 27 Dec 2026: Hermes is a client for APIs, not a job lane. Run it in Termux:
#   curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/<commit>/phone/hermes_pickup/off.sh | bash
# It stops the 15-minute Android job, the Hermes 10-minute script and any pickup run in
# progress. It does not touch Hermes itself, its settings, its gateway or its other jobs,
# and it leaves the saved copy of the old intake (micah-intake.sh.off) as it is.
# Safe to run again.
set -uo pipefail

main() {
    FAILS=0
    pass() { echo "PASS $*"; }
    fail() { echo "FAIL $*"; FAILS=$((FAILS + 1)); }
    BIN1="${PREFIX:-/data/data/com.termux/files/usr}/bin/hermes-pickup"
    BIN2="$HOME/.local/bin/hermes-pickup"
    SCRIPTS="$HOME/.hermes/scripts"
    WORK="$HOME/hermes-jobs/pickup/work"
    NOOP='#!/usr/bin/env bash
# Hermes pickup is off (Micah, 27 Dec 2026: Hermes is not a job lane).
exit 0'

    # 1. Android's 15-minute job.
    if command -v termux-job-scheduler >/dev/null 2>&1; then
        termux-job-scheduler --cancel --job-id 7071 >/dev/null 2>&1
        if termux-job-scheduler --pending 2>/dev/null | grep -q "7071"; then
            fail "Android's 15-minute pickup job is still listed."
        else
            pass "Android's 15-minute pickup job is cancelled."
        fi
    else
        pass "Android's 15-minute job isn't set up on this phone (no Termux:API)."
    fi

    # 2. The restart script that would put the Android job back.
    rm -f "$HOME/.termux/boot/hermes-pickup"
    if [ -e "$HOME/.termux/boot/hermes-pickup" ]; then
        fail "Couldn't remove ~/.termux/boot/hermes-pickup."
    else
        pass "A phone restart won't turn the pickup back on."
    fi

    # 3. Hermes's own scheduler: both scripts it can run now do nothing.
    #    (The Hermes jobs stay, so nothing in Hermes's settings changes.)
    mkdir -p "$SCRIPTS"
    for name in micah-intake.sh micah-pickup.sh; do
        f="$SCRIPTS/$name"
        if [ -f "$f" ]; then
            if printf '%s\n' "$NOOP" > "$f" && chmod 700 "$f"; then
                pass "Hermes's scheduled $name now does nothing."
            else
                fail "Couldn't change $f."
            fi
        fi
    done
    if [ -f "$SCRIPTS/micah-intake.sh.off" ]; then
        pass "The saved old intake (micah-intake.sh.off) is left as it was."
    fi

    # 4. Typing hermes-pickup only says it's off.
    for b in "$BIN1" "$BIN2"; do
        if [ -f "$b" ]; then
            if printf '#!/usr/bin/env bash\necho "Hermes pickup is off (Hermes is not a job lane)."\nexit 0\n' > "$b" && chmod 755 "$b"; then
                pass "The hermes-pickup command at $b is off."
            else
                fail "Couldn't change $b."
            fi
        fi
    done

    # 5. Stop a pickup run that is working now, and the Hermes turn it started.
    pkill -f "hermes-pickup/pickup.py" >/dev/null 2>&1
    STOPPED=0
    if [ -d /proc ]; then
        for p in /proc/[0-9]*; do
            cwd=$(readlink "$p/cwd" 2>/dev/null) || continue
            case "$cwd" in
                "$WORK"*) [ "${p#/proc/}" != "$$" ] && kill "${p#/proc/}" 2>/dev/null && STOPPED=$((STOPPED + 1)) ;;
            esac
        done
    fi
    sleep 1
    if pgrep -f "hermes-pickup/pickup.py" >/dev/null 2>&1; then
        fail "A pickup run is still going. Close Termux fully and open it again."
    elif [ "$STOPPED" -gt 0 ]; then
        pass "Stopped the job Hermes was working on ($STOPPED process(es))."
    else
        pass "No pickup job was running."
    fi
    rm -f "$HOME/hermes-jobs/pickup/.lock"

    echo
    if [ "$FAILS" -eq 0 ]; then
        echo "ALL OFF. Hermes no longer takes jobs. Hermes itself is unchanged."
    else
        echo "DONE WITH $FAILS PROBLEM(S) above. Send a screenshot of this screen to Claude."
    fi
}
main "$@" </dev/null
