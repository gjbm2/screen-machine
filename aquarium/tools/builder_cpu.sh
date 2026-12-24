#!/bin/bash
# Run one processor job of any aquarium builder on the builders' cores (14-19), niced, one thread, in a slot shared by the whole machine:
#   aquarium/tools/builder_cpu.sh python -m ...      (a render, a film, a simulation, a numeric check: anything that is not a card job)
# There are six slots, one a core. Four are for everybody; the other two only the big tank's wrapper (bigtank_cpu.sh) may also take, while the
# owner has that scene first in line (24 Dec). A job waits for a slot; it never runs outside one. ffmpeg inside a job counts as that job.
# BUILDER_SLOTS: the slots this caller may take (default "1 2 3 4").
# Slot 7 is the big tank's lead session's own, for its short checks while its helpers fill the rest (BUILDER_SLOTS=7).
cd "$(dirname "$0")/../.." || exit 1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=. PATH="$HOME/.venvs/sm-aquarium/bin:$PATH"
[ "$1" = "--sim" ] && shift                      # the big tank's old flag: every job is one slot now
while true; do
  for slot in ${BUILDER_SLOTS:-1 2 3 4}; do
    exec 9>"/tmp/aquarium-builder-cpu.$slot.lock"
    if flock -n 9; then taskset -c 14-19 nice -n 19 "$@"; exit $?; fi
  done
  sleep 1
done
