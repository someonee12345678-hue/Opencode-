#!/usr/bin/env bash
# One line sets up (or updates) Hermes's link to the other bots and its autopilot:
#   curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/claude/hermes-two-way-link/phone/hermes_autopilot_setup.sh | bash
set -uo pipefail
# Everything is inside main() so bash reads the whole script before it runs any of it
# (safe with curl | bash).
main() {
    BRANCH="${HERMES_LINK_BRANCH:-claude/hermes-two-way-link}"
    MAIN="$HOME/repos/Opencode-"
    WT="$HOME/repos/opencode-hermes-link"
    cd "$HOME" || exit 1
    if [ ! -d "$MAIN/.git" ]; then
        mkdir -p "$HOME/repos"
        git clone -q https://github.com/someonee12345678-hue/Opencode-.git "$MAIN" || { echo "FAIL Couldn't download the Opencode- code. Check Wi-Fi and paste the line again."; exit 1; }
    fi
    git -C "$MAIN" fetch -q origin "$BRANCH" || { echo "FAIL Couldn't fetch the Hermes branch. Check Wi-Fi and paste the line again."; exit 1; }
    git -C "$MAIN" worktree remove --force "$WT" 2>/dev/null
    git -C "$MAIN" worktree prune 2>/dev/null
    git -C "$MAIN" worktree add -q --detach "$WT" FETCH_HEAD || { echo "FAIL Couldn't set up the code folder $WT."; exit 1; }
    echo "== Part 1 of 2: Hermes link to the other bots =="
    bash "$WT/phone/install_hermes_link.sh"
    echo
    echo "== Part 2 of 2: Hermes autopilot =="
    bash "$WT/phone/install_hermes_autopilot.sh"
}
main "$@" </dev/null
