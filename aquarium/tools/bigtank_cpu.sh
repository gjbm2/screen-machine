#!/bin/bash
# Run one big tank job on the builders' cores (14-19), niced, among all of the big tank's builders:
#   bigtank_cpu.sh python -m ...          a render or anything that uses several threads: one at a time
#   bigtank_cpu.sh --sim python -m ...    a single-thread simulation or numeric check (no drawing): one at a time, beside the render
cd "$(dirname "$0")/../.." || exit 1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONPATH=. PATH="$HOME/.venvs/sm-aquarium/bin:$PATH"
slot=cpu.1
if [ "$1" = "--sim" ]; then slot=sim; shift; fi
while true; do
  exec 9>"/tmp/bigtank-$slot.lock"
  if flock -n 9; then taskset -c 14-19 nice -n 19 "$@"; exit $?; fi
  sleep 1
done
