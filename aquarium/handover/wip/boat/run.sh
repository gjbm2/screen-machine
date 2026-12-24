#!/bin/bash
cd /tmp/claude-1000/s/275215689325/scratchpad/boat2/w
../go.sh film.py s3 c1 a=150 b=450 w=1280 spp=4 > ../c1a.log 2>&1 &
A=$!
../go.sh film.py s3 c1 a=450 b=750 w=1280 spp=4 > ../c1b.log 2>&1 &
B=$!; echo $A $B > ../pids
../guard.sh $B &
wait $A; kill -CONT $B; echo "first done" >> ../c1a.log; wait $B; echo all done >> ../c1b.log
