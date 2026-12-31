#!/bin/bash
# sub.sh name seconds command... : queue a job, start the server if none is waiting or running, wait up to `seconds` for it, print its output
D=/tmp/claude-1000/s/509632751876/scratchpad/turtle; Q=$D/q; n=$1; w=$2; shift 2
rm -f $Q/$n.out $Q/$n.done
echo "cd /home/gjbm2/dev/screen-machine && $*" > $Q/$n.job
if ! pgrep -f "turtle/lab_server.sh" > /dev/null; then (cd /home/gjbm2/dev/screen-machine; setsid nohup aquarium/tools/bigtank_cpu.sh bash $D/lab_server.sh > $D/lab_server.log 2>&1 &); fi
for i in $(seq 1 $w); do [ -f $Q/$n.done ] && break; sleep 1; done
[ -f $Q/$n.done ] || echo "[not finished after $w s]"
tail -${TAILN:-40} $Q/$n.out 2>/dev/null | cut -c1-${CUTN:-400}
