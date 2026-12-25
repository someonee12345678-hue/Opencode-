#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/someonee12345678-hue/Opencode-.git"
REPO_DIR="$HOME/repos/Opencode-"
STATE_DIR="$HOME/.local/state/opencode-panel"
TOKEN_FILE="$STATE_DIR/write-token"
BOOT_DIR="$HOME/.termux/boot"
BOOT_SCRIPT="$BOOT_DIR/opencode-panel"

if ! command -v pkg >/dev/null 2>&1; then
    echo "This installer must be run in Termux, where the pkg command is available." >&2
    exit 1
fi

missing=()
for package in python git termux-api util-linux; do
    if ! pkg list-installed 2>/dev/null | sed 's#/.*##' | grep -qx "$package"; then
        missing+=("$package")
    fi
done

if [ "${#missing[@]}" -gt 0 ]; then
    pkg install -y "${missing[@]}"
fi

mkdir -p "$HOME/repos"
if [ -L "$REPO_DIR" ]; then
    echo "$REPO_DIR must not be a symbolic link." >&2
    exit 1
elif [ -d "$REPO_DIR/.git" ]; then
    git -C "$REPO_DIR" pull --ff-only
elif [ -e "$REPO_DIR" ]; then
    echo "$REPO_DIR exists but is not a git checkout; move it aside and retry." >&2
    exit 1
else
    git clone --depth 1 "$REPO_URL" "$REPO_DIR"
fi

mkdir -p "$STATE_DIR" "$BOOT_DIR"
if [ -L "$STATE_DIR" ] || [ -L "$TOKEN_FILE" ] || [ -L "$BOOT_DIR" ] || [ -L "$BOOT_SCRIPT" ] || [ -L "$STATE_DIR/panel.lock" ]; then
    echo "The panel state, token, and Termux:Boot paths must not be symbolic links." >&2
    exit 1
fi
chmod 700 "$STATE_DIR"
if [ ! -s "$TOKEN_FILE" ]; then
    (umask 077; python -c 'import secrets; print(secrets.token_urlsafe(32))' >"$TOKEN_FILE")
fi
chmod 600 "$TOKEN_FILE"

cat >"$BOOT_SCRIPT" <<'BOOT'
#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

REPO_DIR="$HOME/repos/Opencode-"
STATE_DIR="$HOME/.local/state/opencode-panel"
TOKEN_FILE="$STATE_DIR/write-token"
LOCK_FILE="$STATE_DIR/panel.lock"
BOOT_SCRIPT="$HOME/.termux/boot/opencode-panel"

if [ -L "$LOCK_FILE" ]; then
    echo "The panel startup lock must not be a symbolic link." >&2
    exit 1
fi
if ! command -v flock >/dev/null 2>&1; then
    echo "The flock command is unavailable; install the Termux util-linux package." >&2
    exit 1
fi
exec 9>>"$LOCK_FILE"
chmod 600 "$LOCK_FILE"
if ! flock -n 9; then
    exit 0
fi

APP_PID=""
cleanup() {
    trap - EXIT INT TERM
    if [ -n "$APP_PID" ] && kill -0 "$APP_PID" 2>/dev/null; then
        kill "$APP_PID" 2>/dev/null || true
        wait "$APP_PID" 2>/dev/null || true
    fi
    if command -v termux-wake-unlock >/dev/null 2>&1; then
        termux-wake-unlock >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT
trap 'exit 0' INT TERM

if command -v termux-wake-lock >/dev/null 2>&1; then
    if ! termux-wake-lock >/dev/null 2>&1; then
        echo "Warning: could not acquire the Termux wake lock; the panel will still start." >&2
    fi
else
    echo "Warning: termux-wake-lock is unavailable; the panel will still start." >&2
fi
cd "$REPO_DIR"
export PANEL_STATE_DIR="$STATE_DIR"
# One shared job record for the panel, the factory and Hermes (panel/hermes_link).
export OPENCODE_JOBS_DB="${OPENCODE_JOBS_DB:-$HOME/.local/state/opencode-jobs/jobs.sqlite3}"
mkdir -p "$(dirname "$OPENCODE_JOBS_DB")" && chmod 700 "$(dirname "$OPENCODE_JOBS_DB")"
PANEL_WRITE_TOKEN="$(cat "$TOKEN_FILE")"
export PANEL_WRITE_TOKEN
python -m panel.app --state-dir "$STATE_DIR" >>"$STATE_DIR/panel.log" 2>&1 &
APP_PID="$!"
wait "$APP_PID"
BOOT
chmod 700 "$BOOT_SCRIPT"

echo "Installed the phone panel and its Termux:Boot start script."
echo "Private state and write token: $STATE_DIR"
echo "Starting the panel in the background; open http://localhost:8765/ on this phone."
echo "Install the Termux:Boot and Termux:API Android apps if you have not already."
nohup bash "$BOOT_SCRIPT" >>"$STATE_DIR/panel-bootstrap.log" 2>&1 </dev/null &
