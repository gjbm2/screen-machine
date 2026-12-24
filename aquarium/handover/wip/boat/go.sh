#!/bin/bash
cd /tmp/claude-1000/s/275215689325/scratchpad/boat2/w; export OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
exec taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python "$@"
