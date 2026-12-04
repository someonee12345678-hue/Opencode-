#!/usr/bin/env bash
# One-minute Crush test. It uses the free OpenCode Zen model, big-pickle.
# It never prints your key and it never approves an edit for you.
set -euo pipefail

if [ -z "${OPENCODE_API_KEY:-}" ]; then
    echo "OPENCODE_API_KEY is not set. Export your own key in Termux, then run this again." >&2
    exit 1
fi

if ! command -v crush >/dev/null 2>&1; then
    echo "crush is not installed yet. Run phone/crush/install.sh first, then run this again." >&2
    exit 1
fi

mkdir -p ~/crush-test
printf 'hello\n' > ~/crush-test/hello.txt

echo "Asking Crush to add a second line. If Crush asks you to allow the edit, say yes."
crush run -c ~/crush-test -m opencode-zen/big-pickle --small-model opencode-zen/big-pickle "add a second line that says hello again to hello.txt"
cat ~/crush-test/hello.txt

echo "Asking Crush to add a third line. If Crush asks you to allow the edit, say yes."
crush run -C -c ~/crush-test -m opencode-zen/big-pickle --small-model opencode-zen/big-pickle "now add a third line"
cat ~/crush-test/hello.txt
