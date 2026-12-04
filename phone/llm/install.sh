#!/usr/bin/env bash
# Installs llama.cpp in Termux and downloads two pinned GGUF models for the phone.
# It needs no key and no root access, and it can be run as many times as you like.
set -euo pipefail

MODEL_DIR="$HOME/llm-models"

NIGHT_MODEL_REPO="Qwen/Qwen3-4B-GGUF"
NIGHT_MODEL_FILE="Qwen3-4B-Q4_K_M.gguf"
NIGHT_MODEL_URL="https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf"
NIGHT_MODEL_SIZE="2497280256"
NIGHT_MODEL_SHA256="7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"

DAY_MODEL_REPO="Qwen/Qwen2.5-1.5B-Instruct-GGUF"
DAY_MODEL_FILE="qwen2.5-1.5b-instruct-q4_k_m.gguf"
DAY_MODEL_URL="https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf"
DAY_MODEL_SIZE="1117320736"
DAY_MODEL_SHA256="6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"

ALLOW_MOBILE_DATA="no"

usage() {
    echo "Usage: bash phone/llm/install.sh [--allow-mobile-data]"
    echo "  --allow-mobile-data  download the models even when the phone is on mobile data"
}

for argument in "$@"; do
    case "$argument" in
        --allow-mobile-data)
            ALLOW_MOBILE_DATA="yes"
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $argument" >&2
            usage >&2
            exit 1
            ;;
    esac
done

network_type() {
    local report route
    if command -v termux-wifi-connectioninfo >/dev/null 2>&1; then
        # termux-api commands hang when the Termux:API app is missing, so give up after 15 s.
        report="$(timeout 15 termux-wifi-connectioninfo 2>/dev/null || true)"
        if [ -n "$report" ]; then
            if printf '%s' "$report" | grep -q '"supplicant_state"[[:space:]]*:[[:space:]]*"COMPLETED"'; then
                printf 'wifi'
                return 0
            fi
            if printf '%s' "$report" | grep -qE '"supplicant_state"[[:space:]]*:[[:space:]]*"(DISCONNECTED|SCANNING|INTERNET_DISABLED)"'; then
                printf 'mobile'
                return 0
            fi
        fi
    fi
    if command -v ip >/dev/null 2>&1; then
        route="$(ip route show default 2>/dev/null || true)"
        if [ -n "$route" ]; then
            if printf '%s' "$route" | grep -q 'dev wlan0'; then
                printf 'wifi'
                return 0
            fi
            if printf '%s' "$route" | grep -qE 'dev (rmnet|ccmni|pdp|wwan)[0-9_]'; then
                printf 'mobile'
                return 0
            fi
            printf 'unknown'
            return 0
        fi
    fi
    printf 'unknown'
}

download_model() {
    local name="$1"
    local url="$2"
    local size="$3"
    local sha="$4"
    local target="$MODEL_DIR/$name"
    local actual got

    if [ -f "$target" ]; then
        actual="$(sha256sum "$target" | cut -d' ' -f1)"
        if [ "$actual" = "$sha" ]; then
            echo "$name is already in $MODEL_DIR and its sha256 matches. Nothing to download."
            return 0
        fi
        echo "$name is in $MODEL_DIR but its sha256 does not match. It will be fetched again."
        rm -f "$target"
    fi

    echo "Downloading $name ($size bytes) ..."
    if ! curl -fL --retry 3 --retry-delay 2 -C - -o "$target.part" "$url"; then
        rm -f "$target.part"
        curl -fL --retry 3 --retry-delay 2 -o "$target.part" "$url"
    fi

    actual="$(sha256sum "$target.part" | cut -d' ' -f1)"
    if [ "$actual" != "$sha" ]; then
        echo "The sha256 of $name does not match the pinned value, so it is not the published model." >&2
        rm -f "$target.part"
        exit 1
    fi

    got="$(wc -c <"$target.part" | tr -d ' ')"
    if [ "$got" != "$size" ]; then
        echo "The size of $name does not match the pinned size, so it is not the published model." >&2
        rm -f "$target.part"
        exit 1
    fi

    mv "$target.part" "$target"
    echo "$name is in $MODEL_DIR and its sha256 matches."
}

if ! command -v pkg >/dev/null 2>&1; then
    echo "pkg is not here. Run this script in Termux on the phone." >&2
    exit 1
fi
if ! command -v curl >/dev/null 2>&1; then
    echo "curl is missing. Run: pkg install -y curl" >&2
    exit 1
fi
if ! command -v sha256sum >/dev/null 2>&1; then
    echo "sha256sum is missing. Run: pkg install -y coreutils" >&2
    exit 1
fi

echo "Installing the small helper packages that read the battery and the network."
pkg install -y iproute2 termux-api

NETWORK="$(network_type)"
if [ "$NETWORK" != "wifi" ] && [ "$ALLOW_MOBILE_DATA" != "yes" ]; then
    if [ "$NETWORK" = "mobile" ]; then
        echo "This phone is on mobile data. The models are big, so the download stops here." >&2
    else
        echo "This script cannot tell whether the phone is on Wi-Fi, so the download stops here." >&2
    fi
    echo "Run it on Wi-Fi, or pass --allow-mobile-data if you really want to use mobile data." >&2
    exit 1
fi
if [ "$NETWORK" = "wifi" ]; then
    echo "The phone is on Wi-Fi."
fi

echo "Installing llama.cpp from the official Termux packages."
pkg install -y llama-cpp

mkdir -p "$MODEL_DIR"
download_model "$NIGHT_MODEL_FILE" "$NIGHT_MODEL_URL" "$NIGHT_MODEL_SIZE" "$NIGHT_MODEL_SHA256"
download_model "$DAY_MODEL_FILE" "$DAY_MODEL_URL" "$DAY_MODEL_SIZE" "$DAY_MODEL_SHA256"

echo
echo "The models are in $MODEL_DIR."
echo "Night test, before bed, plugged in and on Wi-Fi:"
echo "  python ~/repos/Opencode-/phone/llm/bench.py --mode night --post 124"
echo "Day test:"
echo "  python ~/repos/Opencode-/phone/llm/bench.py --mode day"
