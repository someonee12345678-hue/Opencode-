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

atomic_manifest() {
    cat <<'MODEL_MANIFEST'
afbfb50e957f8cc5576c41ce0ccd4b51a249c10c
11619170592 939428dc41eecfbc28140bf0890d91b1d0d8ef59f7c153491ec0048e85521fc8 Qwen4-35B-A3B-Uncensored-AD-IQ2_XXS-00001-of-00002.gguf
11520258240 49b857ad091ade192fedea77effbb613853803ec78cfef2a021d0502106ad089 Qwen4-35B-A3B-Uncensored-AD-IQ2_XXS-00002-of-00002.gguf
MODEL_MANIFEST
}

usage='Usage: bash install.sh [--owner-chat] [--allow-mobile-data]'
network=(--interface 'if!wlan0')
owner_chat=false
for option in "$@"; do
    case "$option" in
        --owner-chat) owner_chat=true ;;
        --allow-mobile-data) network=() ;;
        -h|--help) echo "$usage"; exit 0 ;;
        *) fail "$usage" ;;
    esac
done

manifest=model_manifest
model_repo=unsloth/Qwen4-35B-A3B-GGUF
model_dir=models
if "$owner_chat"; then
    [[ -t 0 && -t 1 ]] || fail 'Open a local interactive Termux terminal for owner chat.'
    [[ ! -e "$HOME/.phone-runner.lock" ]] || fail 'Use an owner-only Android profile without the phone runner.'
    read -r -p 'Use a separate owner-only Android profile with no automation. Type OWNER to continue: ' confirmation
    [[ $confirmation == OWNER ]] || fail 'Owner chat cancelled.'
    umask 077
    manifest=atomic_manifest
    model_repo=AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF
    model_dir="$HOME/llm-qwen4-owner"
    mkdir -p -m 700 "$model_dir"
    [[ ! -L "$model_dir" && $(stat -c '%a:%u' "$model_dir") == "700:$(id -u)" ]] ||
        fail 'The owner model directory must be private and owned by this Termux account.'
fi

for cmd in curl unzip flock sha256sum python3; do
    command -v "$cmd" >/dev/null || fail 'In Termux, run pkg install curl unzip util-linux coreutils python first.'
done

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
        target="$model_dir/$path"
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
} < <("$manifest")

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

if "$owner_chat"; then
    [[ -x "$tag/bin/llama-cli" ]] || fail 'The phone package is missing llama-cli.'
fi

for entry in "${requests[@]}"; do
    read -r size digest path <<< "$entry"
    target="$model_dir/$path"
    mkdir -p "$(dirname "$target")"
    printf 'Downloading %s (%s bytes)\n' "$path" "$size"
    if [[ $(size_of "$target.part") != "$size" ]]; then
        fetch -C - -o "$target.part" "https://huggingface.co/$model_repo/resolve/$revision/$path"
    fi
    [[ $(size_of "$target.part") == "$size" ]] || fail "Size mismatch for $path."
    if ! matches "$digest" "$target.part"; then
        rm -f "$target.part"
        fail "SHA-256 mismatch for $path. Rerun to download a fresh copy."
    fi
    mv "$target.part" "$target"
done
if "$owner_chat"; then
    # Ignore inherited llama.cpp settings so the owner session uses only the local model.
    for variable in "${!LLAMA_ARG_@}"; do unset "$variable"; done
    unset HF_TOKEN GGML_BACKEND_PATH
    export LD_LIBRARY_PATH="$root/$tag/lib" GGML_HEXAGON_NDEV=0
    exec "$tag/bin/llama-cli" --offline --conversation --device none -ngl 0 -t 4 -c 1024 -b 32 -ub 32 \
        -m "$model_dir/Qwen4-35B-A3B-Uncensored-AD-IQ2_XXS-00001-of-00002.gguf" \
        --jinja --no-warmup --load-mode mmap --lazy-mode on \
        --temp 0.35 --top-k 20 --top-p 0.9 --min-p 0 --repeat-penalty 1
fi
echo "Qwen4 Stage 1 is installed in $root."
