#!/usr/bin/env bash
# One-minute Crush test. It uses the free NVIDIA model minimaxai/minimax-m3.1-flash.
# It never prints your key and it never turns on Crush's skip-permissions flag.
set -euo pipefail

if [ -z "${NVIDIA_API_KEY:-}" ]; then
    echo "NVIDIA_API_KEY is not set. Export your own NVIDIA key in Termux, then run this again." >&2
    exit 1
fi

if ! command -v crush >/dev/null 2>&1; then
    echo "crush is not installed yet. Run phone/crush/install.sh first, then run this again." >&2
    exit 1
fi

mkdir -p ~/crush-test
printf 'hello\n' > ~/crush-test/hello.txt

cat > ~/crush-test/.crushrc <<'CRUSHRC'
provider add nvidia --type completions --base-url "https://integrate.api.nvidia.com/v1" --api-key "$NVIDIA_API_KEY"
model add nvidia/minimaxai/minimax-m3.1-flash --name "MiniMax M3.1 Flash (NVIDIA, free)" --context-window 262144 --default-max-tokens 8192 --price-input 0 --price-output 0
permissions allow view ls edit
CRUSHRC

cd ~/crush-test

echo "Asking Crush to add a second line."
crush run -m nvidia/minimaxai/minimax-m3.1-flash --small-model nvidia/minimaxai/minimax-m3.1-flash "add a second line that says hello again to hello.txt"
cat ~/crush-test/hello.txt

echo "Asking Crush to add a third line."
crush run -C -m nvidia/minimaxai/minimax-m3.1-flash --small-model nvidia/minimaxai/minimax-m3.1-flash "now add a third line"
cat ~/crush-test/hello.txt
