#!/bin/bash
L=/tmp/claude-1000/s/275215689325/scratchpad/life; cd $L/tree2
export SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONPATH=$L/tree2:/home/gjbm2/dev/screen-machine
exec taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python -u "$@"
