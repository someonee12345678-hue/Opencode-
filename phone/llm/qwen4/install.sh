#!/usr/bin/env bash
set -euo pipefail

fail() { printf '%s\n' "$*" >&2; exit 1; }

# The workflow compares this manifest with the pinned Hugging Face listing.
model_manifest() {
    cat <<'MODEL_MANIFEST'
9bf175881f7277a5721b020e78d42b0983b07cb1
9752076384 4356054864a5999aabbf931e13198f0c05bc3e9a65f95ab625caa412a2ce25ee UD-IQ1_S/Qwen4-35B-A3B-UD-IQ1_S-00001-of-00002.gguf
11520258240 419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4 UD-IQ1_S/Qwen4-35B-A3B-UD-IQ1_S-00002-of-00002.gguf
11876524128 a3279790ac5ed52479275f9d7877f473f98261620541184d51a46d4414e2cc3b UD-IQ2_XXS/Qwen4-35B-A3B-UD-IQ2_XXS-00001-of-00002.gguf
11520258240 419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4 UD-IQ2_XXS/Qwen4-35B-A3B-UD-IQ2_XXS-00002-of-00002.gguf
MODEL_MANIFEST
}

if [[ ${1:-} == --print-model-manifest && $# == 1 ]]; then
    model_manifest
    exit 0
fi

network=(--interface 'if!wlan0')
owner=()
wifi=(--wifi)
quant=''
usage='Usage: bash install.sh [--owner | --full-model] [--allow-mobile-data] [--quant=UD-IQ1_S|UD-IQ2_XXS|none]'
for option in "$@"; do
    case "$option" in
        --quant=*) quant=${option#--quant=} ;;
        --allow-mobile-data) network=(); wifi=() ;;
        --owner|--full-model)
            (( ${#owner[@]} == 0 )) || fail "$usage"
            owner=("$option")
            ;;
        -h|--help) echo "$usage"; exit 0 ;;
        *) fail "$usage" ;;
    esac
done

for cmd in curl unzip flock sha256sum python3; do
    command -v "$cmd" >/dev/null || fail 'In Termux, run pkg install curl unzip util-linux coreutils python first.'
done

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root="$HOME/llm-qwen4"
tag=phone-llm-b13016
zip="$tag.zip"
release="https://github.com/someonee12345678-hue/Opencode-/releases/download/$tag"
mkdir -p "$root"
cd "$root"
exec 9>.install.lock
flock -n 9 || fail 'Another Qwen4 install is running.'

space_required() {
    local free
    free=$(df -Pk . | awk 'END {print $4}')
    [[ $free =~ ^[0-9]+$ ]] || fail 'Could not read free storage.'
    (( free * 1024 >= $1 )) ||
        fail "Not enough free space in $root. Need $1 bytes, have $((free * 1024))."
}

fetch() {
    if ! curl -fLsS --retry 3 --connect-timeout 30 "${network[@]}" "$@"; then
        fail 'Download stopped. Check Wi-Fi and rerun to resume. Use --allow-mobile-data only if intended.'
    fi
}

matches() {
    [[ -f $2 ]] && printf '%s  %s\n' "$1" "$2" | sha256sum -c --status
}

size_of() {
    if [[ -f $1 ]]; then stat -c %s "$1"; else echo 0; fi
}

{
    read -r revision
    needed=0
    requests=()
    while read -r size digest path; do
        # --quant fetches one quant (or, with none, only the llama.cpp package).
        if [[ -n $quant && $path != "$quant/"* ]]; then continue; fi
        target="models/$path"
        if [[ $(size_of "$target") == "$size" ]] && matches "$digest" "$target"; then
            continue
        fi
        partial=$(size_of "$target.part")
        if (( partial > size )) || { (( partial == size )) && ! matches "$digest" "$target.part"; }; then
            rm -f "$target.part"
            partial=0
        fi
        needed=$((needed + size - partial))
        requests+=("$size $digest $path")
    done
} < <(model_manifest)

if [[ ! -x "$tag/bin/llama-server" ]]; then
    # Reserve 3 GiB for the compressed archive and extracted binaries.
    space_required $((needed + 3 * 1024 * 1024 * 1024))
else
    space_required "$needed"
fi

if [[ ! -x "$tag/bin/llama-server" ]]; then
    fetch -o "$zip.sha256.part" "$release/$zip.sha256"
    read -r digest filename < "$zip.sha256.part"
    [[ $digest =~ ^[a-f0-9]{64}$ && $filename == "$zip" ]] || fail 'Bad release checksum file.'
    if ! matches "$digest" "$zip"; then
        if ! matches "$digest" "$zip.part"; then
            fetch -C - -o "$zip.part" "$release/$zip"
        fi
        if ! matches "$digest" "$zip.part"; then
            rm -f "$zip.part"
            fail 'Release zip checksum mismatch. Rerun to download a fresh copy.'
        fi
        mv "$zip.part" "$zip"
    fi
    mv "$zip.sha256.part" "$zip.sha256"
    staging=$(mktemp -d "$root/.package.XXXXXXXX")
    trap 'rm -rf "$staging"' EXIT
    unzip -qo "$zip" -d "$staging"
    [[ -f "$staging/models.lock" && -x "$staging/bin/llama-server" ]] || fail 'Release package is incomplete.'
    cmp -s "$staging/models.lock" <(model_manifest) || fail 'Release model pins differ from this installer.'
    mv -T "$staging" "$tag"
fi

for entry in "${requests[@]}"; do
    read -r size digest path <<< "$entry"
    target="models/$path"
    mkdir -p "$(dirname "$target")"
    printf 'Downloading %s (%s bytes)\n' "$path" "$size"
    if [[ $(size_of "$target.part") != "$size" ]]; then
        fetch -C - -o "$target.part" "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/$revision/$path"
    fi
    [[ $(size_of "$target.part") == "$size" ]] || fail "Size mismatch for $path."
    if ! matches "$digest" "$target.part"; then
        rm -f "$target.part"
        fail "SHA-256 mismatch for $path. Rerun to download a fresh copy."
    fi
    mv "$target.part" "$target"
done
echo "Qwen4 Stage 1 is installed in $root."
if (( ${#owner[@]} )); then
    flags=()
    if [[ ${owner[0]} == --full-model ]]; then flags=(--full-model); fi
    umask 077
    python3 "$script_dir/owner_assets.py" install "$root" "${flags[@]}" "${wifi[@]}"
fi
