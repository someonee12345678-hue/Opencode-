#!/data/data/com.termux/files/usr/bin/bash
# Termux:Boot hook for the ChatGPT wake watcher.
# The installer copies this file to ~/.termux/boot/chatgpt-wake
# (the Termux:Boot add-on runs every script in that folder at boot).
# Starts one watcher only; safe to run by hand too.
set -euo pipefail

WAKE_PY="$HOME/repos/Opencode-/phone/chatgpt_wake.py"
LOG="$HOME/chatgpt-wake.log"

if pgrep -f "chatgpt_wake.py" >/dev/null 2>&1; then
    echo "The ChatGPT wake watcher is already running."
    exit 0
fi

termux-wake-lock || true
nohup python3 "$WAKE_PY" >>"$LOG" 2>&1 &
echo "Started the ChatGPT wake watcher. Log: $LOG"
