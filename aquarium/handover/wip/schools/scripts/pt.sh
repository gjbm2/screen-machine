#!/bin/bash
S=/tmp/claude-1000/s/275215689325/scratchpad/schools; cd $S/tree
export SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONPATH=$S/tree:/home/gjbm2/dev/screen-machine
exec flock $S/schools.lock taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python -m pytest -q -p no:cacheprovider --tb=short "$@"
