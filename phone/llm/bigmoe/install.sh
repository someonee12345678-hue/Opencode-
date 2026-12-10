#!/usr/bin/env bash
set -euo pipefail

fail() { printf '%s\n' "$*" >&2; exit 1; }

wifi_connected() {
    local report route
    if command -v termux-wifi-connectioninfo >/dev/null; then
        report=$(timeout 15 termux-wifi-connectioninfo 2>/dev/null || true)
        if grep -qE '"supplicant_state"[[:space:]]*:[[:space:]]*"COMPLETED"' <<< "$report"; then
            return 0
        fi
    fi
    if command -v ip >/dev/null; then
        route=$(ip route show default 2>/dev/null || true)
        grep -qE '(^|[[:space:]])dev wlan0([[:space:]]|$)' <<< "$route"
    else
        return 1
    fi
}

case "${1:-}" in
    ''|--allow-mobile-data) ;;
    -h|--help) echo 'Usage: bash install.sh [--allow-mobile-data]'; exit 0 ;;
    *) fail 'Usage: bash install.sh [--allow-mobile-data]' ;;
esac
(( $# <= 1 )) || fail 'Pass at most one option.'

for cmd in curl unzip flock sha256sum; do
    command -v "$cmd" >/dev/null || fail 'In Termux, run pkg install curl unzip util-linux coreutils first.'
done

tag=phone-bigmoe-58ef986
zip="$tag.zip"
release="https://github.com/someonee12345678-hue/Opencode-/releases/download/$tag"
revision=3d8df365c4f151fb00629e8d9f2a2b6a4f8b441a
model=Qwen3.6-35B-A3B-Q4_K_M.gguf
model_size=20419565568
model_digest=671e47e0ec53c665d048b98c3ecbfd5236b5ca9c3e02ed19fc8f81f7b85140c7
model_url="https://huggingface.co/ggml-org/Qwen3.6-35B-A3B-GGUF/resolve/$revision/$model"
root="$HOME/llm-qwen4/bigmoe"
mkdir -p "$root/models"
cd "$root"
exec 9>.install.lock
flock -n 9 || fail 'Another BigMoeOnEdge install is running.'

fetch() {
    [[ ${1:-} == --allow-mobile-data ]] || wifi_connected ||
        fail 'Connect to Wi-Fi before downloading. To use mobile data, rerun with --allow-mobile-data.'
    shift
    curl -fLsS --retry 3 --connect-timeout 30 "$@" ||
        fail 'Download stopped. Check your connection and rerun to resume.'
}

matches() {
    [[ -f $2 ]] && printf '%s  %s\n' "$1" "$2" | sha256sum -c --status
}

size_of() {
    if [[ -f $1 ]]; then stat -c %s "$1"; else echo 0; fi
}

network_option=${1:-}
target="models/$model"
need_model=0
if [[ $(size_of "$target") != "$model_size" ]] || ! matches "$model_digest" "$target"; then
    need_model=1
    partial=$(size_of "$target.part")
    if (( partial > model_size )) ||
        { (( partial == model_size )) && ! matches "$model_digest" "$target.part"; }; then
        rm -f "$target.part"
        partial=0
    fi
fi

needed=0
if (( need_model )); then
    needed=$((model_size - partial))
fi
if [[ ! -x "$tag/bmoe-cli" ]]; then
    # Reserve space for both the small release archive and its extracted binaries.
    needed=$((needed + 512 * 1024 * 1024))
fi
free=$(df -Pk . | awk 'END {print $4}')
[[ $free =~ ^[0-9]+$ ]] || fail 'Could not read free storage.'
(( free * 1024 >= needed )) || fail "Need $needed free bytes in $root."

if [[ ! -x "$tag/bmoe-cli" ]]; then
    fetch "$network_option" -o "$zip.sha256.part" "$release/$zip.sha256"
    read -r digest filename < "$zip.sha256.part"
    [[ $digest =~ ^[a-f0-9]{64}$ && $filename == "$zip" ]] || fail 'Bad release checksum file.'
    if ! matches "$digest" "$zip.part"; then
        fetch "$network_option" -C - -o "$zip.part" "$release/$zip"
        if ! matches "$digest" "$zip.part"; then
            rm -f "$zip.part"
            fail 'Release checksum mismatch. Rerun to download a fresh copy.'
        fi
    fi
    staging=$(mktemp -d "$root/.package.XXXXXXXX")
    trap 'rm -rf "$staging"' EXIT
    unzip -qo "$zip.part" -d "$staging"
    [[ -x "$staging/bmoe-cli" && -f "$staging/libggml-hexagon.so" ]] || fail 'Incomplete release package.'
    mv -T "$staging" "$tag"
    rm -f "$zip.part" "$zip.sha256.part"
fi

if (( need_model )); then
    if (( partial < model_size )); then
        fetch "$network_option" -C - -o "$target.part" "$model_url"
    fi
    [[ $(size_of "$target.part") == "$model_size" ]] || fail "Size mismatch for $model."
    if ! matches "$model_digest" "$target.part"; then
        rm -f "$target.part"
        fail "SHA-256 mismatch for $model. Rerun to download a fresh copy."
    fi
    mv "$target.part" "$target"
fi

echo "BigMoeOnEdge is installed in $root."
echo "The benchmark opens existing Qwen4 shards directly from $HOME/llm-qwen4/models."
