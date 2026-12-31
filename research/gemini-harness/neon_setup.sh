#!/bin/sh
# One time, on the server: sh neon_setup.sh. No key in here.
set -e
B=/srv/factory/neon
mkdir -p $B/inbox $B/out $B/done; chmod 700 $B
sudo apt-get install -y -q python3-venv >/dev/null
[ -d $B/venv ] || python3 -m venv $B/venv
$B/venv/bin/pip install -q -r $B/code/research/gemini-harness/requirements.txt
(cd $B/code/research/gemini-harness && $B/venv/bin/python tests/test_critic.py 2>/dev/null | grep -c '^ok')
printf '[Unit]\nDescription=Ask Neon about waiting rounds\n[Service]\nType=oneshot\nUser=%s\nExecStart=/bin/sh %s/code/research/gemini-harness/neon_server.sh\nTimeoutStartSec=3600\nMemoryMax=600M\n' "$(id -un)" $B | sudo tee /etc/systemd/system/neon.service >/dev/null
printf '[Unit]\nDescription=Neon every 15 minutes\n[Timer]\nOnBootSec=3min\nOnUnitActiveSec=15min\nPersistent=true\n[Install]\nWantedBy=timers.target\n' | sudo tee /etc/systemd/system/neon.timer >/dev/null
sudo systemctl daemon-reload; sudo systemctl enable --now neon.timer 2>/dev/null
echo SETUP DONE
