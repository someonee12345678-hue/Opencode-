#!/usr/bin/env bash
# Qwen4 on the phone as the backup brain, on demand only.
#   curl -fsSL https://raw.githubusercontent.com/someonee12345678-hue/Opencode-/<commit>/phone/qwen4_backup_brain.sh | bash
#
# 1. Finds a Qwen4-35B-A3B GGUF already on the phone (the 8 GB English-only build, or Unsloth's
#    UD-IQ1_S / UD-IQ2_XXS from the Stage 1 install) and the Snapdragon llama.cpp package.
#    Only what is missing is downloaded, Wi-Fi only, with size and checksum checks
#    (phone/llm/qwen4/install.sh): the package, and UD-IQ1_S if no Qwen4 file is there.
# 2. Makes it the backup brain's model: it starts only when every cloud model fails and stops
#    after 10 idle minutes (phone/llama_on_demand.py). Context 8K, 4 threads, weights read
#    from storage as needed (mmap, lazy), so the Engram table stays on storage.
# 3. Runs it once and reports speed, memory (budget: 8 GB, half the phone) and the battery
#    temperature before and after.
set -uo pipefail
main() {
    BRANCH="${HERMES_LINK_BRANCH:-claude/hermes-two-way-link}"
    MAIN="$HOME/repos/Opencode-"
    WT="$HOME/repos/opencode-hermes-link"
    HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
    PY="$(command -v python || command -v python3)"
    ROOT="$HOME/llm-qwen4"
    PKG="$ROOT/phone-llm-b13016"
    BUDGET_KIB=$((8 * 1024 * 1024))
    FAILS=0
    pass() { echo "PASS $*"; }
    fail() { echo "FAIL $*"; FAILS=$((FAILS + 1)); }
    cd "$HOME" || exit 1
    mkdir -p "$HERMES_HOME/logs"
    command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock 2>/dev/null
    echo "== Qwen4 as the on-demand backup brain =="

    if [ -n "${HERMES_AUTOPILOT_LINK_DIR:-}" ]; then
        WT="$HERMES_AUTOPILOT_LINK_DIR"
    elif [ -d "$MAIN/.git" ] && git -C "$MAIN" fetch -q origin "$BRANCH" 2>/dev/null; then
        git -C "$MAIN" worktree remove --force "$WT" 2>/dev/null
        git -C "$MAIN" worktree prune 2>/dev/null
        git -C "$MAIN" worktree add -q --detach "$WT" FETCH_HEAD 2>/dev/null
    fi
    [ -f "$WT/phone/llama_on_demand.py" ] || { echo "FAIL The code folder $WT is missing. Paste the Hermes setup line again."; return; }
    LINK_DIR="$WT"

    # 1. The model: the first shard of a Qwen4-35B-A3B file already on the phone.
    find_model() {
        local f best="" best_size=0 size
        while IFS= read -r f; do
            [ -n "$f" ] || continue
            case "$(basename "$f")" in *-0000[2-9]-of-*) continue ;; esac
            size=$(stat -c %s "$f" 2>/dev/null || echo 0)
            [ "$size" -gt 1000000000 ] || continue
            # Prefer the smallest: the 8 GB English-only build, then 1-bit, then 2-bit.
            if [ -z "$best" ] || [ "$size" -lt "$best_size" ]; then best="$f"; best_size=$size; fi
        done < <(find -H "$HOME/llm-models" "$ROOT/models" "$HOME/storage/downloads" "$HOME/Download" \
                      -iname '*qwen4*35b*a3b*.gguf' 2>/dev/null)
        echo "$best"
    }
    MODEL=$(find_model)
    if [ -n "$MODEL" ]; then
        pass "Found Qwen4 on the phone: $(basename "$MODEL") ($(( $(stat -c %s "$MODEL") / 1048576 / 1024 )) GB)."
    fi
    if [ -z "$MODEL" ] || [ ! -x "$PKG/bin/llama-server" ]; then
        local what="--quant=none"
        [ -z "$MODEL" ] && what="--quant=UD-IQ1_S"
        echo "Downloading what's missing ($( [ -z "$MODEL" ] && echo "Qwen4 1-bit, about 21 GB, and " )the Snapdragon llama.cpp package, about 90 MB). Wi-Fi only; paste the line again to resume."
        if ! bash "$WT/phone/llm/qwen4/install.sh" "$what"; then
            fail "The download stopped (Wi-Fi, space or a checksum). Paste this line again on Wi-Fi to resume."
            echo; echo "DONE WITH $FAILS PROBLEM(S) above. Send a screenshot of this screen to Claude."; return
        fi
        MODEL=$(find_model)
    fi
    if [ -z "$MODEL" ] || [ ! -x "$PKG/bin/llama-server" ]; then
        fail "No Qwen4 file or llama.cpp package after the download."; echo; return
    fi

    # 2. Make it the backup brain's on-demand model.
    "$PY" - "$HERMES_HOME/local-model.json" "$PKG" "$MODEL" <<'PY'
import json, os, sys
path, pkg, model = sys.argv[1:4]
lib = os.path.join(pkg, "lib")
cfg = {"server": os.path.join(pkg, "bin", "llama-server"), "model": model,
       "env": {"LD_LIBRARY_PATH": lib, "ADSP_LIBRARY_PATH": lib, "GGML_HEXAGON_NDEV": "0"},
       "args": ["--alias", "local", "-c", "8192", "-np", "1", "-t", "4", "-tb", "4",
                "-b", "128", "-ub", "128", "--fit", "off", "--load-mode", "mmap",
                "--lazy-mode", "on", "--no-warmup"]}
tmp = path + ".tmp"
with open(tmp, "w", encoding="utf-8") as handle:
    json.dump(cfg, handle, indent=1)
os.replace(tmp, path)
PY
    # shellcheck source=hermes_autopilot_parts.sh
    . "$WT/phone/hermes_autopilot_parts.sh"
    pkill -f "llama_on_demand.py" 2>/dev/null; sleep 1
    pkill -f "llama-server.*--port 808[01]" 2>/dev/null; sleep 1
    nohup "$PY" "$WT/phone/llama_on_demand.py" -m "$MODEL" --host 127.0.0.1 --port 8080 --alias local \
        >>"$HERMES_HOME/logs/llama-server.log" 2>&1 </dev/null &
    local_model_on_demand   # writes the llama-on-demand command and points the start-up script at it

    # 3. One real answer, measured.
    temp() { termux-battery-status 2>/dev/null | "$PY" -c 'import json,sys; print(json.load(sys.stdin).get("temperature",""))' 2>/dev/null; }
    local t0 t1 out speed peak pid start secs
    t0=$(temp)
    echo "Running Qwen4 once to measure it (the first load reads from storage, so it can take a few minutes)..."
    start=$(date +%s)
    ( while sleep 2; do
          pid=$(pgrep -f "llama-server.*--port 8081" | head -n 1)
          [ -n "$pid" ] && awk '/VmHWM/ {print $2}' "/proc/$pid/status" 2>/dev/null > "$HERMES_HOME/.qwen4-peak"
      done ) & local watcher=$!
    out=$(curl -s -m 900 http://127.0.0.1:8080/v1/chat/completions -H 'Content-Type: application/json' \
          -d '{"model":"local","max_tokens":64,"messages":[{"role":"user","content":"Write a Python function that checks whether a number is prime."}]}')
    kill "$watcher" 2>/dev/null
    secs=$(( $(date +%s) - start ))
    t1=$(temp)
    speed=$(printf '%s' "$out" | "$PY" -c 'import json,sys
try: t=json.load(sys.stdin).get("timings") or {}
except Exception: t={}
v=t.get("predicted_per_second"); print("%.1f" % v if v else "")' 2>/dev/null)
    peak=$(cat "$HERMES_HOME/.qwen4-peak" 2>/dev/null); rm -f "$HERMES_HOME/.qwen4-peak"
    if [ -n "$speed" ]; then
        pass "Qwen4 answered at $speed tokens a second (${secs} seconds in all, loading included)."
    else
        fail "Qwen4 didn't answer: $(printf '%s' "$out" | head -c 200) $(tail -n 2 "$HERMES_HOME/logs/llama-server.log" 2>/dev/null | tr '\n' ' ')"
    fi
    if [ -n "$peak" ]; then
        if [ "$peak" -le "$BUDGET_KIB" ]; then pass "Memory: $(( peak / 1024 )) MB at most, inside the 8 GB budget (half the phone)."
        else fail "Memory: $(( peak / 1024 )) MB at most, over the 8 GB budget (half the phone)."; fi
    fi
    if [ -n "$t0" ] && [ -n "$t1" ]; then
        echo "Battery temperature: $t0 °C before, $t1 °C after."
    fi
    echo "Qwen4 now sleeps until every cloud model fails; it shuts off 10 minutes after its last answer."
    echo
    if [ "$FAILS" -eq 0 ]; then echo "ALL SET."; else echo "DONE WITH $FAILS PROBLEM(S) above. Send a screenshot of this screen to Claude."; fi
}
main "$@" </dev/null
