#!/bin/bash
# Run one processor job of any aquarium builder on the builders' cores (14-19), niced, one thread, in a slot shared by the whole machine:
#   aquarium/tools/builder_cpu.sh python -m ...      (a render, a film, a simulation, a numeric check: anything that is not a card job)
# There are six slots, one a core. Four are for everybody; the other two only the big tank's wrapper (bigtank_cpu.sh) may also take, while the
# owner has that scene first in line (24 Dec). A job waits for a slot; it never runs outside one. ffmpeg inside a job counts as that job.
# BUILDER_SLOTS: the slots this caller may take (default "1 2 3 4").
# While anybody watches an aquarium, nothing new starts and what runs is paused (SIGSTOP), and goes on when they are gone: the owner's
# picture comes first (24 Dec: these jobs had filled the processor, and the reef ran at 36 frames a second and took 47 s to start).
# Slot 7 is the big tank's lead session's own, for its short checks while its helpers fill the rest (BUILDER_SLOTS=7).
cd "$(dirname "$0")/../.." || exit 1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=. PATH="$HOME/.venvs/sm-aquarium/bin:$PATH"
[ "$1" = "--sim" ] && shift                      # the big tank's old flag: every job is one slot now
watched() {                                      # one question every 3 s for the whole machine, however many jobs wait: the answer is shared
  local f=/tmp/aquarium-watched n
  if [ -z "$(find $f -newermt '-3 seconds' 2>/dev/null)" ]; then
    ( flock -n 8 || exit 0
      n=$(curl -s -m 4 "${WATCH_URL:-127.0.0.1:8707/healthz}" 2>/dev/null | grep -oE '"viewers": *[0-9]+' | head -1 | grep -oE '[0-9]+$')
      echo "${n:-0}" > $f ) 8>$f.lock
  fi
  [ "$(cat $f 2>/dev/null)" -gt 0 ] 2>/dev/null
}
run() {                                          # the job in a process group of its own, so that all of it can be paused
  set -m
  taskset -c 14-19 nice -n 19 "$@" <&0 &
  local job=$! paused=
  set +m
  trap 'kill -CONT -$job 2>/dev/null; kill -TERM -$job 2>/dev/null; wait $job; exit 143' TERM INT HUP
  while kill -0 $job 2>/dev/null; do
    if watched; then
      [ -z "$paused" ] && kill -STOP -$job 2>/dev/null && paused=1 && echo "builder_cpu: paused, an aquarium is being watched" >&2
    elif [ -n "$paused" ]; then
      kill -CONT -$job 2>/dev/null; paused=
    fi
    for _ in 1 2 3 4 5 6; do kill -0 $job 2>/dev/null || break; sleep 0.5; done
  done
  wait $job
}
while true; do
  if ! watched; then
    for slot in ${BUILDER_SLOTS:-1 2 3 4}; do
      exec 9>"/tmp/aquarium-builder-cpu.$slot.lock"
      if flock -n 9; then run "$@"; exit $?; fi
    done
  fi
  sleep 1
done
