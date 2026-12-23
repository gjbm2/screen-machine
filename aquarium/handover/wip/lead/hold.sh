#!/bin/bash
# holds the Unreal lock and runs hold/NN.sh in order as they appear; ends at hold/end, or after 4 idle minutes
S=/tmp/claude-1000/s/275215689325/scratchpad; cd /home/gjbm2/dev/screen-machine
export OMP_NUM_THREADS=1 SM_DEPLOYMENT=finsbury AQ_DRAFT=next PYTHONPATH=$S:/home/gjbm2/dev/screen-machine PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools"
echo "lock $(date +%T)"; idle=0
while [ ! -e $S/hold/end ] && [ $idle -lt 120 ]; do
  f=$(ls $S/hold/*.sh 2>/dev/null | head -1)
  if [ -z "$f" ]; then sleep 2; idle=$((idle+1)); continue; fi
  idle=0; echo "== $(basename $f) $(date +%T)"
  if curl -s 127.0.0.1:8702/api/state | grep -E -q '"screen": "(north|south)-screen", "state": "live"'; then echo "a TV is live"; break; fi
  bash $f 2>&1 | cut -c1-600; rc=${PIPESTATUS[0]}; mv $f $f.done
  [ $rc = 0 ] || { echo "FAILED rc $rc: the steps after it are dropped"; for g in $S/hold/*.sh; do [ -e $g ] && mv $g $g.dropped; done; }
done; echo "end $(date +%T)"
