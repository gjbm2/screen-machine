#!/bin/bash
# go.sh <tree|base|...> <args to python>
L=/tmp/claude-1000/s/275215689325/scratchpad/life2; T=$1; shift; cd $L/$T
export SM_DEPLOYMENT=finsbury OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONPATH=$L/$T
exec taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python -u "$@"
