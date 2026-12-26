#!/usr/bin/env bash
# Hermes pickup: one line installs (or updates) the backup lane that takes GitHub jobs to
# Hermes on this phone. Safe to run again. Run it in Termux:
#   curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/<commit>/phone/hermes_pickup/install.sh | HERMES_PICKUP_REF=<commit> bash
# Every 15 minutes a short check looks for a job (hermes-job issues, or a ChatGPT job with
# no progress for 24 hours). Hermes starts only when there is a job and exits after it,
# so nothing stays loaded in the background.
set -uo pipefail

main() {
    REPO="someonee12345678-hue/Opencode-"
    REF="${HERMES_PICKUP_REF:-main}"
    DIR="$HOME/.local/share/hermes-pickup"
    BIN="$HOME/.local/bin"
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
    if [ ! -f "$CONF/env" ]; then
        cat > "$CONF/env" <<'EOF'
# Hermes pickup settings. Never put a DeepSeek model here.
export HERMES_PICKUP_MODEL="glm-5.3"
# export HERMES_PICKUP_PROVIDER=""
export HERMES_PICKUP_DAILY_CAP="6"
EOF
        chmod 600 "$CONF/env"
    fi
    pass "Settings are in $CONF/env (model GLM-5.3, at most 6 jobs a day)."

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

    # 5. Does Hermes answer on the pickup's model? (One tiny turn.)
    . "$CONF/env"
    PROVIDER_ARGS=()
    [ -n "${HERMES_PICKUP_PROVIDER:-}" ] && PROVIDER_ARGS=(--provider "$HERMES_PICKUP_PROVIDER")
    ANSWER=$(timeout 180 hermes -m "$HERMES_PICKUP_MODEL" "${PROVIDER_ARGS[@]}" --max-turns 1 -z "Reply with the single word OK." </dev/null 2>"$STATE/model-check.log")
    if echo "$ANSWER" | grep -qiw "ok"; then
        pass "Hermes answers on $HERMES_PICKUP_MODEL."
    else
        fail "Hermes didn't answer on $HERMES_PICKUP_MODEL: $(tail -n 2 "$STATE/model-check.log" | tr '\n' ' '). Send a screenshot of this screen to Claude."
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
    if [ "$SCHEDULED" = 0 ]; then
        if hermes cron list 2>/dev/null | grep -q "micah-pickup"; then
            SCHEDULED=1; pass "Hermes's scheduler already runs the pickup check."
        elif hermes cron create "every 15m" --name micah-pickup --no-agent --script micah-pickup.sh --deliver local >/dev/null 2>&1; then
            SCHEDULED=1; pass "Hermes's scheduler runs the pickup check every 15 minutes."
        else
            fail "Couldn't schedule the pickup check. Install the Termux:API app and run: pkg install -y termux-api   then paste the line again."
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
