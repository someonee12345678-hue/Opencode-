#!/data/data/com.termux/files/usr/bin/bash
# ============================================================================
# FACTORY INSTALL - one clean system, no conflicts
# Installs: software factory (the ONE program), its folder watch (the ONE
# gate), and the phone bridge lane (file-exchange with the live bridge).
# Retires every ad-hoc chatbot folder watcher copy.
# ============================================================================

set -e

echo "== 1/6 Stop and retire old ad-hoc watchers ==" 
pkill -f chatbot_handoff.py 2>/dev/null || true
pkill -f chatbot_folder_watch 2>/dev/null || true
rm -f "$HOME/watch.pid"

if [ -d "$HOME/chatbot_handoff" ]; then
    mv "$HOME/chatbot_handoff" \
        "$HOME/chatbot_handoff.retired.$(date +%s)" 2>/dev/null || true
fi
echo "   retired ad-hoc watchers (none will compete with the factory)"

echo "== 2/6 Create ~/factory tree ==" 
mkdir -p "$HOME/factory"/{factory/adapters,tests,data/inbox,data/processed,data/quarantine,data/artifacts}
cd "$HOME/factory"

echo "== 3/6 Write config.json ==" 
cat > config.json <<'EOF'
{
  "chatbot": {"adapter": "mock"},
  "telephony": {"adapter": "mock", "webhook_secret": "test-secret"},
  "storage": {
    "ledger": "data/ledger.jsonl",
    "fingerprints": "data/fingerprints.json"
  },
  "watcher": {
    "inbox": "data/inbox",
    "processed": "data/processed",
    "quarantine": "data/quarantine",
    "debounce_seconds": 0.2
  },
  "sandbox": {
    "allow_host_exec": false,
    "max_seconds": 59,
    "max_memory_mb": 256
  },
  "pipeline": {
    "max_retries": 3,
    "max_seconds": 300,
    "max_diff_lines": 400,
    "best_of_n": 1
  },
  "gates": {
    "auto_approve": true,
    "protected_paths": ["infra/", ".github/", "secrets/"],
    "high_risk_paths": ["infra/", "security/"]
  },
  "publish": {"artifacts": "data/artifacts"},
  "llm": {
    "base_url": "",
    "model": "generic",
    "api_key_env": "FACTORY_LLM_KEY"
  },
  "twilio": {
    "account_sid_env": "TWILIO_SID",
    "auth_token_env": "TWILIO_TOKEN",
    "from_number": ""
  },
  "github": {
    "repo": "someonee12345678-hue/deepseek-phone-bridge",
    "label": "factory-job",
    "poll_seconds": 60,
    "enabled": false
  },
  "github_lane": {
    "repo": "someonee12345678-hue/deepseek-phone-bridge",
    "label": "factory-job",
    "poll_seconds": 60,
    "enabled": false
  },
  "phone_bridge": {
    "inbox": "~/bridge-requests",
    "outbox": "~/bridge-replies",
    "running": "~/bridge-running"
  },
  "server": {
    "host": "127.0.0.1",
    "port": 8085
  }
}
EOF

echo "== 4/6 You must place the source files ==" 
if [ ! -f factory/pipeline.py ] \
    || [ ! -f factory/publish.py ] \
    || [ ! -f factory/adapters/phone_bridge.py ] \
    || [ ! -f AGENTS.md ]; then
    echo "   !! source files missing - copy the handoff tree into ~/factory first"
    exit 1
fi

echo "== 5/6 Python environment + verify ==" 
python3 -m pip install -q -r requirements.txt
python3 -m py_compile factory/*.py factory/adapters/*.py tests/*.py
python3 -m pytest -q

echo "== 6/6 Install commands + start the factory ==" 
cat > "$HOME/factory/factory_start.sh" <<'EOF'
#!/data/data/com.termux/files/usr/bin/bash
cd "$HOME/factory"
exec python3 -m factory.server
EOF
chmod +x "$HOME/factory/factory_start.sh"

mkdir -p "$PREFIX/bin"
install -m 755 "$HOME/factory/factory_start.sh" \
    "$PREFIX/bin/factory-start"

echo ""
echo "============================================"
echo " INSTALL COMPLETE - one system, one gate"
echo "============================================"
echo " Start it:      factory-start   (or: ~/factory/factory_start.sh)"
echo " Stop it:       pkill -f factory.server"
echo " Send a job:    curl -X POST 127.0.0.1:8085/webhook \\"
echo "                -H 'X-Factory-Signature: test-secret' -H 'X-Event-Id: e1' \\"
echo "                -d '{\"text\":\"my job\"}'"
echo " Folder gate:   drop JSON in ~/factory/data/inbox/"
echo " Other bots:    MUST read ~/factory/AGENTS.md - the rules."
echo "                No bot may publish unless the rules pass (enforced)."
echo " Ledger:        ~/factory/data/ledger.jsonl   (append-only audit)"
echo " Logs/ETAs:     every ticket returns position + eta_seconds"
echo "============================================"
