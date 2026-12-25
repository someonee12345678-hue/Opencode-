#!/usr/bin/env bash
# Install the ChatGPT share receiver on Termux. Safe to run twice.
#
# - installs python, gh and termux-api if missing
# - checks gh is signed in (the receiver posts through the owner's
#   existing gh sign-in; no token is stored or printed)
# - copies share_receiver.py to ~/.local/share/chatgpt-share/
# - installs ~/bin/termux-file-editor and ~/bin/termux-url-opener
#   hooks that hand off to the receiver. A hook that was already there
#   is never overwritten: it is moved to
#   ~/.bin/.<name>.before-chatgpt-share and the new hook chains to it,
#   so the old hook keeps working.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RECEIVER_DIR="$HOME/.local/share/chatgpt-share"
BIN_DIR="$HOME/bin"

missing=()
for package in python gh termux-api; do
    if ! pkg list-installed 2>/dev/null | sed 's#/.*##' | grep -qx "$package"; then
        missing+=("$package")
    fi
done
if [ "${#missing[@]}" -gt 0 ]; then
    pkg install -y "${missing[@]}"
else
    echo "python, gh and termux-api are already installed."
fi

if ! gh auth status >/dev/null 2>&1; then
    echo "GitHub CLI is not signed in. Run: gh auth login"
    echo "Then run this installer again."
    exit 1
fi

mkdir -p "$RECEIVER_DIR"
cp "$SCRIPT_DIR/share_receiver.py" "$RECEIVER_DIR/share_receiver.py"
echo "Receiver installed: $RECEIVER_DIR/share_receiver.py"

install_hook() {
    local name="$1"
    local hook="$BIN_DIR/$name"
    local chain="$BIN_DIR/.$name.before-chatgpt-share"
    mkdir -p "$BIN_DIR"
    if [ -f "$hook" ] && ! grep -q "chatgpt-share hook" "$hook"; then
        if [ ! -e "$chain" ]; then
            mv "$hook" "$chain"
            chmod +x "$chain"
            echo "Kept your existing $name: moved to $chain (the new hook chains to it)."
        else
            echo "$name is not the chatgpt-share hook, but a chained copy already"
            echo "exists at $chain; leaving $name exactly as it is."
            return 0
        fi
    fi
    cp "$SCRIPT_DIR/hooks/$name" "$hook"
    chmod +x "$hook"
    echo "Hook installed: $hook"
}

install_hook termux-file-editor
install_hook termux-url-opener

echo
echo "Share a ChatGPT answer's text to Termux and it is checked and"
echo "posted as a comment on its wake job issue."
