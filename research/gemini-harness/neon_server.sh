#!/bin/sh
# On our own server: run every waiting round through Neon, one at a time. Started by neon.timer.
# The key is in /srv/factory/neon/key (only this user can read it) and is never printed.
B=/srv/factory/neon; cd "$B/code/research/gemini-harness" || exit 1
exec 9>"$B/lock"; flock -n 9 || exit 0
[ -s "$B/key" ] || { echo "no key yet"; exit 0; }
GEMINI_API_KEY=$(cat "$B/key"); SPEND_FILE="$B/spend.json"; export GEMINI_API_KEY SPEND_FILE
[ "$1" = hello ] && exec "$B/venv/bin/python" hello_neon.py
for f in "$B"/inbox/*.md; do
  [ -e "$f" ] || continue
  n=$(basename "$f" .md)
  "$B/venv/bin/python" critic.py --config config.neon.toml --issue 0 --body-file "$f" --out "$B/out/$n.md" >"$B/out/$n.log" 2>&1
  c=$?
  case $c in 0|2|5|6) mv "$f" "$B/done/";; *) echo "$n waits, code $c"; exit 0;; esac
done
