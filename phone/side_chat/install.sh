#!/usr/bin/env bash
# Install the side chat rules for Hermes and Oathbreaker on the phone.
#  1. Hermes skill: ~/.hermes/skills/side-chat/SKILL.md
#  2. Oathbreaker's Drive folder ("Autonomous builder bot backup files.", read every session):
#     adds SIDE_CHAT_RULES.md and appends a short "Side chat" section to CONTEXT.md once.
# Safe to run again. Nothing is deleted. --dry-run prints the steps and changes nothing.
# Usage: curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/<commit>/phone/side_chat/install.sh | SIDE_CHAT_REF=<commit> bash
set -euo pipefail
DRY=0; [ "${1:-}" = "--dry-run" ] && DRY=1
REF="${SIDE_CHAT_REF:-main}"
BASE="${SIDE_CHAT_BASE:-https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/$REF/phone/side_chat}"
REMOTE="${SIDE_CHAT_REMOTE:-gdrive:Autonomous builder bot backup files.}"
SKILL_DIR="$HOME/.hermes/skills/side-chat"
MARK="<!-- side-chat-rules 2026-12-26 -->"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
run() { if [ "$DRY" = 1 ]; then echo "DRY: $*"; else "$@"; fi; }

fetch() { # name
  if [ -n "${SIDE_CHAT_LOCAL:-}" ]; then cp "$SIDE_CHAT_LOCAL/$1" "$WORK/$1"; else curl -fsSL "$BASE/$1" -o "$WORK/$1"; fi
}
fetch SKILL.md; fetch SIDE_CHAT_RULES.md

run mkdir -p "$SKILL_DIR"
run cp "$WORK/SKILL.md" "$SKILL_DIR/SKILL.md"
echo "PASS Hermes skill: $SKILL_DIR/SKILL.md"

if ! command -v rclone >/dev/null 2>&1; then
  echo "SKIP Drive: rclone not found (Hermes skill is installed)"; exit 0
fi
run rclone copyto "$WORK/SIDE_CHAT_RULES.md" "$REMOTE/SIDE_CHAT_RULES.md"
echo "PASS Drive: SIDE_CHAT_RULES.md"
if rclone copyto "$REMOTE/CONTEXT.md" "$WORK/CONTEXT.md" 2>/dev/null; then
  if grep -qF "$MARK" "$WORK/CONTEXT.md"; then
    echo "PASS Drive: CONTEXT.md already has the side chat rules"
  else
    cp "$WORK/CONTEXT.md" "$WORK/CONTEXT.before.md"
    {
      printf '\n%s\n## Side chat (Micah, 26 Dec 2026)\n' "$MARK"
      printf -- '- "Let the main chat be only for conversation discussion for what to build."\n'
      printf -- '- How-to, setup, errors and "I need help doing this" go to a separate help chat by themselves, named "Help: <topic>". The main chat gets one line when help starts and one when it is sorted.\n'
      printf -- '- Nothing is deleted or reworded; history stays verbatim and in order. Full rules: SIDE_CHAT_RULES.md in this folder.\n'
    } >> "$WORK/CONTEXT.md"
    run rclone copyto "$WORK/CONTEXT.before.md" "$REMOTE/CONTEXT.before-side-chat.md"
    run rclone copyto "$WORK/CONTEXT.md" "$REMOTE/CONTEXT.md"
    echo "PASS Drive: CONTEXT.md updated (old copy kept as CONTEXT.before-side-chat.md)"
  fi
else
  echo "FAIL Drive: could not read CONTEXT.md from $REMOTE (Hermes skill is installed)"; exit 1
fi
