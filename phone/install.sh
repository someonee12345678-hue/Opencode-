#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNNER="$SCRIPT_DIR/phone_runner.py"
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

if pgrep -f "phone_runner.py" >/dev/null 2>&1; then
    echo "The phone runner is already running."
else
    termux-wake-lock
    nohup python3 "$RUNNER" >>"$LOG" 2>&1 &
    echo "$!" >"$PID_FILE"
    echo "Started the phone runner in the background."
    echo "Log: $LOG"
fi

if [ -d "$HOME/.termux/boot" ]; then
    cat >"$HOME/.termux/boot/phone-runner" <<EOF
#!/data/data/com.termux/files/usr/bin/bash
termux-wake-lock
nohup python3 "$RUNNER" >>"$LOG" 2>&1 &
EOF
    chmod +x "$HOME/.termux/boot/phone-runner"
    echo "Added a Termux:Boot start script."
fi

echo
echo "To stop it, use any one of these:"
echo "  1. touch $HOME/STOP-phone-runner"
echo "  2. Open an issue titled STOP in someonee12345678-hue/workflows"
echo "  3. pkill -f phone_runner.py"
echo
echo "To start it again after stopping, run: bash $SCRIPT_DIR/install.sh"
