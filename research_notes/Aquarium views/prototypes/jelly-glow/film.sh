#!/bin/bash
# film.sh NAME SECONDS SCENE FPS SIZE ZOOM : two halves at once, joined
cd /tmp/claude-1000/s/315004999854/scratchpad/clip; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 ZOOM=$6
for p in 0 1; do PART=$p/2 taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python glow.py film out/$1-$p.mp4 $2 $3 $4 $5 & done; wait
printf "file '%s'\n" $PWD/out/$1-0.mp4 $PWD/out/$1-1.mp4 > out/$1.txt
ffmpeg -v error -y -f concat -safe 0 -i out/$1.txt -c copy out/$1.mp4 && ls -la out/$1.mp4
