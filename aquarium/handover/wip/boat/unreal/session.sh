#!/bin/bash
# The materials and the level in the private project, in an editor session of its own on the P4000, ended when done.
#   ./session.sh RUN STEP [STEP ...]        a step: an argument list of unreal_server ("import", "materials water,sun,boat", "level", "py ...")
# Holds the shared session's lock for as long as it takes, so take it between two jobs of the queue and keep it short.
HERE=$(cd "$(dirname "$0")" && pwd); RUN=$1; shift; PY=$HOME/.venvs/sm-aquarium/bin/python; Q="python3 $HERE/quiet.py"
exec 9>>/tmp/aquarium-unreal.lock
while true; do $Q wait; flock 9; $Q && break; flock -u 9; done
used=$(nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader,nounits); echo "lock held $(date +%T); card $used MiB"
[ "$used" -gt 5200 ] && { echo "no room beside the resident session"; exit 4; }
cd "$RUN" || exit 1; export PYTHONPATH=$RUN; S="$PY -m aquarium.tools.unreal_server"
$S start --adapter 1 --spare 22 --timeout 900 || exit 5
ok=0; for s in "$@"; do echo "== $s $(date +%T)"; $S $s || { ok=1; echo "FAILED: $s"; break; }; done
nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader
$S stop; sleep 12; P=$(cat /mnt/c/Users/Greg/sm-aquarium/unreal/AquariumBoat/work/session.pid)
powershell.exe -NoProfile -Command "\$p=Get-CimInstance Win32_Process -Filter 'ProcessId=$P'; if (\$p.CommandLine -like '*AquariumBoat*') { Stop-Process -Id $P -Force; 'it had to be ended' }" </dev/null
flock -u 9; echo "SESSION DONE $ok $(date +%T)"
