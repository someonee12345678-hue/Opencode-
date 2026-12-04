#!/usr/bin/env bash
# Installs one pinned Crush release for Android arm64 into Termux. Test use only.
# It needs no key and no root access, and it can be run as many times as you like.
set -euo pipefail

CRUSH_VERSION="0.105.0"
CRUSH_TAG="v0.105.0"
CRUSH_ASSET="crush_0.105.0_Android_arm64.tar.gz"
CRUSH_BASE_URL="https://github.com/charmbracelet/crush/releases/download/${CRUSH_TAG}"
CHECKSUM_ASSET="checksums.txt"
PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
BIN_DIR="$PREFIX/bin"
BASHRC="$HOME/.bashrc"

for tool in curl tar sha256sum awk; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "$tool is missing. Install it in Termux, then run this again." >&2
        exit 1
    fi
done

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

echo "Downloading Crush $CRUSH_VERSION ($CRUSH_ASSET) from $CRUSH_BASE_URL"
curl -fsSL --retry 3 -o "$WORK_DIR/$CRUSH_ASSET" "$CRUSH_BASE_URL/$CRUSH_ASSET"
curl -fsSL --retry 3 -o "$WORK_DIR/$CHECKSUM_ASSET" "$CRUSH_BASE_URL/$CHECKSUM_ASSET"

expected="$(awk -v name="$CRUSH_ASSET" '$2 == name { print $1 }' "$WORK_DIR/$CHECKSUM_ASSET")"
actual="$(sha256sum "$WORK_DIR/$CRUSH_ASSET" | awk '{ print $1 }')"
if [ -z "$expected" ]; then
    echo "The published checksums.txt has no entry for $CRUSH_ASSET." >&2
    exit 1
fi
if [ "$expected" != "$actual" ]; then
    echo "Checksum mismatch for $CRUSH_ASSET. The download is not the published release." >&2
    exit 1
fi
echo "Checksum matches the published checksums.txt."

tar -xzf "$WORK_DIR/$CRUSH_ASSET" -C "$WORK_DIR"
mkdir -p "$BIN_DIR"
cp "$WORK_DIR/${CRUSH_ASSET%.tar.gz}/crush" "$BIN_DIR/crush"
chmod 0755 "$BIN_DIR/crush"
echo "Installed $BIN_DIR/crush"

set_bashrc_once() {
    local assignment="$1"
    if grep -Eq "^[[:space:]]*(export[[:space:]]+)?${assignment}[[:space:]]*$" "$BASHRC"; then
        echo "$assignment is already in $BASHRC"
    else
        printf 'export %s\n' "$assignment" >>"$BASHRC"
        echo "Added export $assignment to $BASHRC"
    fi
}

touch "$BASHRC"
set_bashrc_once "CRUSH_DISABLE_METRICS=1"
set_bashrc_once "DO_NOT_TRACK=1"

echo
"$BIN_DIR/crush" --version || echo "crush --version did not run here. Try it by hand: $BIN_DIR/crush --version" >&2
