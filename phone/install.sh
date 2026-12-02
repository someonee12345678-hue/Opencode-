#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

if ! command -v pkg >/dev/null 2>&1; then
  echo "This installer is for Termux on Micah's phone."
  exit 1
fi

install_if_missing() {
  package="$1"
  command_name="$2"
  if command -v "$command_name" >/dev/null 2>&1; then
    echo "Already installed: $package"
  else
    echo "Installing: $package"
    pkg install -y "$package"
  fi
}

install_if_missing python python3
install_if_missing git git
install_if_missing gh gh
install_if_missing termux-api termux-wake-lock

if ! gh auth status >/dev/null 2>&1; then
  echo "GitHub CLI is not signed in. Run: gh auth login"
  exit 1
fi

gh auth setup-git >/dev/null 2>&1 || true

mkdir -p "$HOME/repos"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_FILE="$HOME/phone-runner.log"
PID_FILE="$HOME/.phone-runner.pid"

termux-wake-lock || true
nohup python3 "$SCRIPT_DIR/phone_runner.py" >> "$LOG_FILE" 2>&1 &
echo $! > "$PID_FILE"

BOOT_DIR="$HOME/.termux/boot"
if [ -d "$BOOT_DIR" ]; then
  cat > "$BOOT_DIR/phone-runner" <<EOF
#!$PREFIX/bin/sh
termux-wake-lock
nohup python3 "$SCRIPT_DIR/phone_runner.py" >> "$LOG_FILE" 2>&1 &
EOF
  chmod +x "$BOOT_DIR/phone-runner"
  echo "Added start-at-boot script: $BOOT_DIR/phone-runner"
fi

echo
echo "Phone runner started. Log: $LOG_FILE"
echo "Stop it with any one of these:"
echo "  touch ~/STOP-phone-runner"
echo "  open an issue in someonee12345678-hue/workflows titled STOP"
echo "  pkill -f phone_runner.py"
