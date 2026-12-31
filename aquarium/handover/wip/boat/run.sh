#!/bin/bash
cd /tmp/claude-1000/s/275215689325/scratchpad/boat2/w
../go.sh film.py s4 c2 a=410 b=580 w=1280 spp=4 > ../c2a.log 2>&1 &
A=$!
../go.sh film.py s4 c2 a=580 b=710 w=1280 spp=4 > ../c2b.log 2>&1 &
B=$!; echo $A $B > ../pids; sleep 1
curl -s 127.0.0.1:8702/api/state | grep -q '"state": "live"' && kill -STOP $B
../guard.sh $B &
wait $A; kill -CONT $B; wait $B; echo all done >> ../c2b.log
