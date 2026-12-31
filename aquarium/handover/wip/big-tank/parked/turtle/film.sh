#!/bin/bash
# the film in two halves at once (each runs the whole swim, and draws its half), then joined
D=/tmp/claude-1000/s/509632751876/scratchpad/turtle; cd /home/gjbm2/dev/screen-machine
PYTHONPATH=. timeout 3400 aquarium/tools/bigtank_cpu.sh --sim python -u $D/film.py $D/a.mp4 62 0 62 > $D/a.log 2>&1 & A=$!
PYTHONPATH=. timeout 3400 aquarium/tools/bigtank_cpu.sh --sim python -u $D/film.py $D/b.mp4 124 62 124 > $D/b.log 2>&1 & B=$!
wait $A $B
printf "file '%s'\nfile '%s'\n" $D/a.mp4 $D/b.mp4 > $D/list.txt
nice -n 19 taskset -c 14-19 ffmpeg -v error -y -f concat -safe 0 -i $D/list.txt -c copy $D/turtle.mp4 && ls -la $D/turtle.mp4
tail -3 $D/a.log $D/b.log
