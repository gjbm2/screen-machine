#!/bin/bash
cd /tmp/claude-1000/s/275215689325/scratchpad/boat2/w
while pgrep -f "sim.py l4" >/dev/null; do sleep 2; done
../go.sh film.py s4 c2 a=110 b=410 w=1280 spp=4 > ../c2a.log 2>&1 &
A=$!
../go.sh film.py s4 c2 a=410 b=710 w=1280 spp=4 > ../c2b.log 2>&1 &
B=$!; echo $A $B > ../pids
../guard.sh $B &
wait $A; kill -CONT $B; echo "first done" >> ../c2a.log; wait $B; echo all done >> ../c2b.log
