#!/bin/bash
# cond.sh NAME [secs]: what is on now, in one line per TV: shown frames (Chrome's presentation times), chip, flips
cd "$(dirname "$0")"; mkdir -p /tmp/tv_smooth; H="ssh -o BatchMode=yes $KIOSK_SSH"; S=${2:-8}
echo "== $1 $(date +%T)"; ( $H "bash -s $S" < rc6.sh | head -1 ) & ( $H "python3 - $S" < gpu.py | tail -1 ) &
~/.venvs/sm-room/bin/python tr.py $S wayland 0 >/dev/null; wait; python3 fb.py | grep -v "by second"
