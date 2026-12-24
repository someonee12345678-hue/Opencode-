#!/usr/bin/env bash
# Install the ChatGPT wake watcher on Termux. Safe to run twice.
#
# - installs python, inotify-tools and gh if missing
# - checks Termux storage access and creates
#   ~/storage/shared/chatgpt_wake/ with done/ and failed/
# - copies wake_now.sh to ~/.shortcuts/ as the Termux:Widget
#   button "Wake ChatGPT"
# - copies chatgpt_wake_boot.sh to ~/.termux/boot/chatgpt-wake
#   so the watcher starts on boot (Termux:Boot add-on)
# - starts the watcher now
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WAKE_DIR="$HOME/storage/shared/chatgpt_wake"

missing=()
for package in python inotify-tools gh; do
    if ! pkg list-installed 2>/dev/null | sed 's#/.*##' | grep -qx "$package"; then
        missing+=("$package")
    fi
done
if [ "${#missing[@]}" -gt 0 ]; then
    pkg install -y "${missing[@]}"
else
    echo "python, inotify-tools and gh are already installed."
fi

if [ ! -d "$HOME/storage/shared" ]; then
    echo "Termux storage is not set up yet. Running termux-setup-storage:"
    echo "approve the storage permission prompt, then run this installer again."
    termux-setup-storage
    exit 1
fi
mkdir -p "$WAKE_DIR/done" "$WAKE_DIR/failed"
echo "Wake folder ready: $WAKE_DIR (with done/ and failed/)"

if ! gh auth status >/dev/null 2>&1; then
    echo "GitHub CLI is not signed in. Run: gh auth login"
    echo "Then run this installer again."
    exit 1
fi

mkdir -p "$HOME/.shortcuts"
cp "$SCRIPT_DIR/wake_now.sh" "$HOME/.shortcuts/Wake ChatGPT"
chmod +x "$HOME/.shortcuts/Wake ChatGPT"
echo "Termux:Widget button installed: 'Wake ChatGPT'"

mkdir -p "$HOME/.termux/boot"
cp "$SCRIPT_DIR/chatgpt_wake_boot.sh" "$HOME/.termux/boot/chatgpt-wake"
chmod +x "$HOME/.termux/boot/chatgpt-wake"
echo "Termux:Boot hook installed: ~/.termux/boot/chatgpt-wake"

bash "$HOME/.termux/boot/chatgpt-wake"
echo
echo "Drop a job .json file into $WAKE_DIR and it is sent at once."
echo "To stop the watcher: pkill -f chatgpt_wake.py"
