#!/bin/bash
# Run one processor job of any aquarium builder on the builders' cores (14-19), niced, one thread, in a slot shared by the whole machine:
#   aquarium/tools/builder_cpu.sh python -m ...      (a render, a film, a simulation, a numeric check: anything that is not a card job)
# There are six slots, one a core. Four are for everybody; the other two only the big tank's wrapper (bigtank_cpu.sh) may also take, while the
# owner has that scene first in line (24 Dec). A job waits for a slot; it never runs outside one. ffmpeg inside a job counts as that job.
# BUILDER_SLOTS: the slots this caller may take (default "1 2 3 4").
# While anybody watches an aquarium, two jobs in the whole machine go on, one of slot 7 and one of the others; the rest are paused (SIGSTOP) and
# go on when they are gone. The two are paused as well, for 15 s at a time, whenever the live animals' steps come late: the owner's picture comes
# first, and background work slows down for it, it does not stop (owner, 24 Dec).
# Slot 7 is the big tank's lead session's own, for its short checks while its helpers fill the rest (BUILDER_SLOTS=7).
cd "$(dirname "$0")/../.." || exit 1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=. PATH="$HOME/.venvs/sm-aquarium/bin:$PATH"
[ "$1" = "--sim" ] && shift                      # the big tank's old flag: every job is one slot now
ask() {                                          # one question every 3 s for the whole machine, however many jobs wait: "viewers late-steps strained-until"
  local f=/tmp/aquarium-live
  if [ -z "$(find $f -newermt '-3 seconds' 2>/dev/null)" ]; then
    ( flock -n 8 || exit 0
      curl -s -m 4 "${WATCH_URL:-127.0.0.1:8707/api/v1/status}" 2>/dev/null | python3 -c '
import json, sys, time
f = "/tmp/aquarium-live"
try: was = [float(x) for x in open(f).read().split()]
except (OSError, ValueError): was = [0, 0, 0]
try:
    d = json.load(sys.stdin); n, late = d["viewers"], (d.get("world") or {}).get("late") or 0
except (ValueError, KeyError): n, late = 0, 0
until = time.time() + 15 if n and was[0] and late - was[1] > 6 else was[2]
print(int(n), int(late), int(until))' > $f.new && mv $f.new $f ) 8>$f.lock
  fi
  cat $f 2>/dev/null
}
held() {                                         # must this job wait now? $1: its slot
  local n late until lane=any
  read -r n late until <<< "$(ask)"
  [ "${n:-0}" -gt 0 ] 2>/dev/null || { exec 7>&-; return 1; }
  [ "$1" = 7 ] && lane=7
  { true >&7; } 2>/dev/null || exec 7>"/tmp/aquarium-builder-cpu.watched-$lane.lock"
  flock -n 7 || return 0                         # another one has the place
  [ "${until:-0}" -gt "$(date +%s)" ]
}
run() {                                          # the job in a process group of its own, so that all of it can be paused. $1: its slot
  local slot=$1 paused=; shift
  set -m
  taskset -c 14-19 nice -n 19 "$@" <&0 7>&- &
  local job=$!
  set +m
  trap 'kill -CONT -$job 2>/dev/null; kill -TERM -$job 2>/dev/null; wait $job; exit 143' TERM INT HUP
  while kill -0 $job 2>/dev/null; do
    if held $slot; then
      [ -z "$paused" ] && kill -STOP -$job 2>/dev/null && paused=1 && echo "builder_cpu: paused, an aquarium is being watched" >&2
    elif [ -n "$paused" ]; then
      kill -CONT -$job 2>/dev/null; paused=
    fi
    for _ in 1 2 3 4 5 6; do kill -0 $job 2>/dev/null || break; sleep 0.5; done
  done
  wait $job
}
while true; do
  for slot in ${BUILDER_SLOTS:-1 2 3 4}; do
    exec 9>"/tmp/aquarium-builder-cpu.$slot.lock"
    if flock -n 9; then
      if held $slot; then exec 9>&-; break; fi
      run $slot "$@"; exit $?
    fi
  done
  sleep 1
done
