#!/usr/bin/env bash
# Hermes pickup: one line installs (or updates) the backup lane that takes GitHub jobs to
# Hermes on this phone. Safe to run again. Run it in Termux:
#   curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/<commit>/phone/hermes_pickup/install.sh | HERMES_PICKUP_REF=<commit> bash
# Every 15 minutes a short check looks for a job (hermes-job issues, or a ChatGPT job with
# no progress for 24 hours). Hermes starts only when there is a job and exits after it,
# so nothing stays loaded in the background.
set -uo pipefail

main() {
    # Off since 27 Dec 2026 (Micah: "I do not want it to be taking jobs"; Hermes is a
    # client for APIs, not a job lane). This installer no longer installs anything.
    echo "FAIL The Hermes pickup is off: Hermes doesn't take jobs. Nothing was installed."
    exit 1
    REPO="someonee12345678-hue/Opencode-"
    REF="${HERMES_PICKUP_REF:-main}"
    DIR="$HOME/.local/share/hermes-pickup"
    # Termux's own bin folder is on PATH, so "hermes-pickup" works when typed.
    # (The first versions used ~/.local/bin, which Termux doesn't put on PATH.)
    BIN="${PREFIX:-$HOME/.local}/bin"
    CONF="$HOME/.config/hermes-pickup"
    STATE="$HOME/hermes-jobs/pickup"
    PY="$(command -v python3 || command -v python || true)"
    FAILS=0
    pass() { echo "PASS $*"; }
    fail() { echo "FAIL $*"; FAILS=$((FAILS + 1)); }

    [ -n "$PY" ] || { echo "FAIL Python isn't installed. Run: pkg install -y python   then paste the line again."; exit 1; }
    command -v git >/dev/null 2>&1 || { echo "FAIL git isn't installed. Run: pkg install -y git   then paste the line again."; exit 1; }
    command -v gh >/dev/null 2>&1 || { echo "FAIL The GitHub command (gh) isn't installed. Run: pkg install -y gh   then paste the line again."; exit 1; }
    command -v hermes >/dev/null 2>&1 || { echo "FAIL Hermes isn't installed on this phone, so there is nothing to hand jobs to."; exit 1; }

    mkdir -p "$DIR" "$BIN" "$CONF" "$STATE" "$HOME/.termux/boot"
    chmod 700 "$DIR" "$CONF" "$STATE"

    # 1. The pickup code, from the same commit as this line.
    if curl -fsSL "https://raw.githubusercontent.com/$REPO/$REF/phone/hermes_pickup/pickup.py" -o "$DIR/pickup.py.new" \
        && "$PY" -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "$DIR/pickup.py.new"; then
        mv "$DIR/pickup.py.new" "$DIR/pickup.py"
        pass "Pickup code downloaded ($REF)."
    else
        rm -f "$DIR/pickup.py.new"
        echo "FAIL Couldn't download the pickup code. Check Wi-Fi and paste the line again."
        exit 1
    fi

    # 2. GitHub sign-in (gh keeps it; this script never reads it) and git pushes through gh.
    if gh auth status >/dev/null 2>&1; then
        gh auth setup-git >/dev/null 2>&1
        pass "GitHub is signed in, and git pushes use that sign-in."
    else
        fail "GitHub isn't signed in on this phone. Run: gh auth login   then paste the line again."
    fi

    # 3. Settings: the model every pickup run uses. Never a DeepSeek model, because job text
    #    can hold legal words. Your own edits to this file are kept.
    # The first version wrote model glm-5.3, and a job run on it said it was on Kimi K3.1 Pro.
    # That default is cleared, so jobs use the model in Hermes's own settings; a model you
    # typed in yourself is kept.
    if [ -f "$CONF/env" ] && grep -qx 'export HERMES_PICKUP_MODEL="glm-5.3"' "$CONF/env"; then
        sed -i 's/^export HERMES_PICKUP_MODEL="glm-5.3"$/export HERMES_PICKUP_MODEL=""/' "$CONF/env"
    fi
    if [ ! -f "$CONF/env" ]; then
        cat > "$CONF/env" <<'EOF'
# Hermes pickup settings. Empty model = the model in Hermes's own settings.
# Never put a DeepSeek model here.
export HERMES_PICKUP_MODEL=""
# export HERMES_PICKUP_PROVIDER=""
export HERMES_PICKUP_DAILY_CAP="6"
EOF
        chmod 600 "$CONF/env"
    fi
    pass "Settings are in $CONF/env (Hermes's own model, at most 6 jobs a day)."

    # 4. The command the scheduler runs, and a copy Hermes's own scheduler can run.
    cat > "$BIN/hermes-pickup" <<EOF
#!/usr/bin/env bash
# Written by the Hermes pickup installer.
export PATH="${PREFIX:-/data/data/com.termux/files/usr}/bin:$BIN:\$PATH"
[ -f "$CONF/env" ] && . "$CONF/env"
exec "$PY" "$DIR/pickup.py" "\$@"
EOF
    chmod 755 "$BIN/hermes-pickup"
    mkdir -p "$HOME/.hermes/scripts"
    printf '#!/usr/bin/env bash\nexec %q --quiet\n' "$BIN/hermes-pickup" > "$HOME/.hermes/scripts/micah-pickup.sh"
    chmod 700 "$HOME/.hermes/scripts/micah-pickup.sh"
    pass "Command hermes-pickup is ready (type it to check for a job now)."

    # 5. Does Hermes answer on the pickup's model? One tiny turn through the exact call jobs use.
    #    (Only flags this phone's Hermes lists in its own help are passed.)
    CHECK=$("$BIN/hermes-pickup" --check-model 2>&1)
    if echo "$CHECK" | grep -q "^PASS"; then
        pass "${CHECK#PASS }"
    else
        fail "Hermes didn't answer on the pickup's model: ${CHECK#FAIL }. Send a screenshot of this screen to Claude."
    fi

    #     Which model is that? (Reading the setting costs nothing.) DeepSeek can't take jobs,
    #     because job text carries legal words and the guard stops those turns.
    . "$CONF/env"
    if [ -z "${HERMES_PICKUP_MODEL:-}" ]; then
        CFG=$(hermes config get model 2>/dev/null | tr '\n' ' ' | cut -c1-120)
        if echo "$CFG" | grep -qi "deepseek"; then
            fail "Hermes's own model is DeepSeek ($CFG), and jobs can't run on DeepSeek. Put a GLM model name in $CONF/env, then paste the line again."
        elif [ -n "$CFG" ]; then
            pass "Jobs use Hermes's own model setting: $CFG"
        else
            pass "Jobs use Hermes's own model setting (Hermes didn't print its name)."
        fi
    fi

    # 5b. One pickup only. The Dec 25 autopilot's GitHub intake also takes hermes-job issues,
    #     so the same job ran twice. Its scheduled script is switched off (kept as .off);
    #     its watch, usage and morning jobs keep running.
    #     Hermes's own scheduler already runs that script every 10 minutes and has kept
    #     running, while Android can hold back its own 15-minute job for a long time. So
    #     the script now runs the pickup check instead: same schedule, new job.
    OLD="$HOME/.hermes/scripts/micah-intake.sh"
    if [ -f "$OLD" ] && ! grep -q "hermes-pickup" "$OLD"; then
        cp "$OLD" "$OLD.off"
        pass "Turned off the older GitHub intake, so each job runs once (its copy is micah-intake.sh.off)."
    fi
    if [ -f "$OLD" ]; then
        printf '#!/usr/bin/env bash\n# GitHub jobs are taken by hermes-pickup now (one pickup only). Old script: micah-intake.sh.off\nexec %q --quiet\n' "$BIN/hermes-pickup" > "$OLD"
        chmod 700 "$OLD"
        pass "Hermes's 10-minute scheduler now runs the pickup check too."
    fi

    # 6. Every 15 minutes, on its own, and again after the phone restarts.
    SCHEDULED=0
    if command -v termux-job-scheduler >/dev/null 2>&1; then
        termux-job-scheduler --cancel --job-id 7071 >/dev/null 2>&1
        if termux-job-scheduler --job-id 7071 --period-ms 900000 --persisted true --network any \
               --script "$BIN/hermes-pickup" >/dev/null 2>&1; then
            SCHEDULED=1
            pass "Android runs the pickup check every 15 minutes."
        fi
    fi
    if ! hermes cron list 2>/dev/null | grep -q "micah-intake"; then
        SCHEDULED=0  # no Hermes schedule drives the pickup yet, so add one (Android's can lag)
    fi
    if [ "$SCHEDULED" = 0 ]; then
        if hermes cron list 2>/dev/null | grep -q "micah-pickup"; then
            SCHEDULED=1; pass "Hermes's scheduler already runs the pickup check."
        elif hermes cron create "every 15m" --name micah-pickup --no-agent --script micah-pickup.sh --deliver local >/dev/null 2>&1; then
            SCHEDULED=1; pass "Hermes's scheduler runs the pickup check every 15 minutes."
        else
            if command -v termux-job-scheduler >/dev/null 2>&1; then
                pass "Only Android's scheduler runs the pickup check (Hermes's scheduler didn't take it)."
            else
                fail "Couldn't schedule the pickup check. Install the Termux:API app and run: pkg install -y termux-api   then paste the line again."
            fi
        fi
    fi
    cat > "$HOME/.termux/boot/hermes-pickup" <<EOF
#!/data/data/com.termux/files/usr/bin/sh
# Written by the Hermes pickup installer: put the 15-minute check back after a restart.
command -v termux-job-scheduler >/dev/null 2>&1 && termux-job-scheduler --job-id 7071 --period-ms 900000 --persisted true --network any --script "$BIN/hermes-pickup" >/dev/null 2>&1
exit 0
EOF
    chmod 700 "$HOME/.termux/boot/hermes-pickup"
    command -v termux-battery-status >/dev/null 2>&1 \
        || fail "Termux:API is missing, so the pickup can't see Wi-Fi or charging and jobs will wait. Install the Termux:API app and run: pkg install -y termux-api"

    # 7. One check now, so you see the result.
    echo
    echo "Checking GitHub for a job once now..."
    "$BIN/hermes-pickup"
    echo
    if [ "$FAILS" -eq 0 ]; then
        echo "ALL SET. Hermes now takes hermes-job issues, and ChatGPT jobs with no progress for 24 hours, by itself."
    else
        echo "DONE WITH $FAILS PROBLEM(S) above. Send a screenshot of this screen to Claude."
    fi
}
main "$@" </dev/null
