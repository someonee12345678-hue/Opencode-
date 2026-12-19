#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNNER="$SCRIPT_DIR/phone_runner.py"
WATCHDOG="$SCRIPT_DIR/watchdog.sh"
LOG="$HOME/phone-runner.log"
PID_FILE="$HOME/.phone-runner.pid"

missing=()
for package in python git gh termux-api; do
    if ! pkg list-installed 2>/dev/null | sed 's#/.*##' | grep -qx "$package"; then
        missing+=("$package")
    fi
done

if [ "${#missing[@]}" -gt 0 ]; then
    pkg install -y "${missing[@]}"
else
    echo "python, git, gh and termux-api are already installed."
fi

if ! gh auth status >/dev/null 2>&1; then
    echo "GitHub CLI is not signed in. Run: gh auth login"
    echo "Then run this installer again."
    exit 1
fi

gh auth setup-git >/dev/null 2>&1 || true
mkdir -p "$HOME/repos"

# A runner that was just stopped (pkill right before this script) can take a few seconds to exit.
# 19 Dec 2026: "already running" was printed for such a dying runner, and then no runner ran at all.
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
    pgrep -f "phone_runner.py" >/dev/null 2>&1 || break
    sleep 1
done
if pgrep -f "phone_runner.py" >/dev/null 2>&1; then
    echo "The phone runner is already running."
else
    termux-wake-lock
    nohup python3 "$RUNNER" >>"$LOG" 2>&1 &
    echo "$!" >"$PID_FILE"
    echo "Started the phone runner in the background."
    echo "Log: $LOG"
fi

# The watchdog restarts the runner when it stops taking jobs (19 Dec 2026). One copy at a time.
if ! pgrep -f "phone/watchdog.sh" >/dev/null 2>&1; then
    nohup bash "$WATCHDOG" >>"$HOME/phone-watchdog.log" 2>&1 &
    echo "Started the runner watchdog."
fi

if [ -d "$HOME/.termux/boot" ]; then
    cat >"$HOME/.termux/boot/phone-runner" <<EOF
#!/data/data/com.termux/files/usr/bin/bash
termux-wake-lock
nohup python3 "$RUNNER" >>"$LOG" 2>&1 &
nohup bash "$WATCHDOG" >>"$HOME/phone-watchdog.log" 2>&1 &
EOF
    chmod +x "$HOME/.termux/boot/phone-runner"
    echo "Added a Termux:Boot start script."
fi

echo
echo "To stop it, use any one of these:"
echo "  1. touch $HOME/STOP-phone-runner"
echo "  2. Open an issue titled STOP in someonee12345678-hue/workflows"
echo "  3. pkill -f phone_runner.py (the watchdog starts it again within minutes; use 1 or 2 to keep it stopped)"
echo
echo "To start it again after stopping, run: bash $SCRIPT_DIR/install.sh"
