#!/bin/bash
# Run one big tank job on the builders' cores, niced, one at a time among all of the big tank's builders: bigtank_cpu.sh python -m ...
cd "$(dirname "$0")/../.." || exit 1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONPATH=. PATH="$HOME/.venvs/sm-aquarium/bin:$PATH"
while true; do
  for n in 1; do
    exec 9>"/tmp/bigtank-cpu.$n.lock"
    if flock -n 9; then taskset -c 14-19 nice -n 19 "$@"; exit $?; fi
  done
  sleep 1
done
