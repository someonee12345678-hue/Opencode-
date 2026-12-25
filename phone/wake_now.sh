#!/data/data/com.termux/files/usr/bin/bash
# Termux:Widget shortcut "Wake ChatGPT".
# The installer copies this file to ~/.shortcuts/Wake ChatGPT.
# It sends the newest job file in ~/storage/shared/chatgpt_wake/,
# or re-wakes the last sent job when the folder is empty.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WAKE_PY="$HOME/repos/Opencode-/phone/chatgpt_wake.py"
if [ ! -f "$WAKE_PY" ]; then
    WAKE_PY="$SCRIPT_DIR/chatgpt_wake.py"
fi

termux-wake-lock || true
python3 "$WAKE_PY" --once
termux-toast "ChatGPT wake sent" || true
