#!/bin/bash
# Run one processor job of any aquarium builder on the builders' cores (14-19), niced, one thread, in a slot shared by the whole machine:
#   aquarium/tools/builder_cpu.sh python -m ...      (a render, a film, a simulation, a numeric check: anything that is not a card job)
# There are six slots, one a core. Four are for everybody; the other two only the big tank's wrapper (bigtank_cpu.sh) may also take, while the
# owner has that scene first in line (24 Dec). A job waits for a slot; it never runs outside one. ffmpeg inside a job counts as that job.
# BUILDER_SLOTS: the slots this caller may take (default "1 2 3 4").
# While anybody watches an aquarium, two jobs in the whole machine go on, one of slot 7 and one of the others; the rest are paused (SIGSTOP) and
# go on when they are gone. The two are paused as well, for 15 s at a time, whenever the live animals' steps come late: the owner's picture comes
# first, and background work slows down for it, it does not stop (owner, 24 Dec).
# When the chip has room, up to six extra slots (x1 .. x6) open for everybody, one at a time, on cores 6-19 (chip_room.py: how many, and why;
# `cat /tmp/aquarium-room` shows it). An extra job is the first to pause when the chip fills up, and takes an ordinary slot as soon as one is free,
# so that it never waits for ever. No extra jobs while any screen is live, or for 10 minutes after `touch /tmp/aquarium-room.hold` (a timing test).
# Slot 7 is the big tank's lead session's own, for its short checks while its helpers fill the rest (BUILDER_SLOTS=7).
cd "$(dirname "$0")/../.." || exit 1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=. PATH="$HOME/.venvs/sm-aquarium/bin:$PATH"
[ "$1" = "--sim" ] && shift                      # the big tank's old flag: every job is one slot now
T=${BUILDER_TMP:-/tmp}
extra() {                                        # how many extra slots are open: none unless a fresh line says so. Starts the watcher if there is none
  local at n rest now
  now=$(date +%s)
  read -r at n rest 2>/dev/null < $T/aquarium-room
  if [ -z "$at" ] || [ $((now - at)) -gt 15 ]; then
    n=0
    if [ -z "$BUILDER_NO_ROOM" ] && [ -z "$(find $T/aquarium-room.try -newermt '-20 seconds' 2>/dev/null)" ]; then
      touch $T/aquarium-room.try
      setsid nice -n 10 python -m aquarium.tools.chip_room </dev/null >/dev/null 2>&1 7>&- 9>&- &
    fi
  fi
  EXTRA=${n:-0}
}
ask() {                                          # one question every 3 s for the whole machine, however many jobs wait: "viewers late-steps strained-until"
  local f=$T/aquarium-live
  if [ -z "$(find $f -newermt '-3 seconds' 2>/dev/null)" ]; then
    ( flock -n 8 || exit 0
      curl -s -m 4 "${WATCH_URL:-127.0.0.1:8707/api/v1/status}" 2>/dev/null | python3 -c '
import json, sys, time
f = sys.argv[1]
try: was = [float(x) for x in open(f).read().split()]
except (OSError, ValueError): was = [0, 0, 0]
try:
    d = json.load(sys.stdin); n, late = d["viewers"], (d.get("world") or {}).get("late") or 0
except (ValueError, KeyError): n, late = 0, 0
until = time.time() + 15 if n and was[0] and late - was[1] > 6 else was[2]
print(int(n), int(late), int(until))' $f > $f.new && mv $f.new $f ) 8>$f.lock
  fi
  cat $f 2>/dev/null
}
held() {                                         # must this job wait now? $1: its slot
  local n late until lane=any
  read -r n late until <<< "$(ask)"
  case $1 in x*) exec 7>&-; [ "${n:-0}" -gt 0 ] 2>/dev/null && return 0; extra; [ "${1#x}" -gt "$EXTRA" ]; return;; esac
  [ "${n:-0}" -gt 0 ] 2>/dev/null || { exec 7>&-; return 1; }
  [ "$1" = 7 ] && lane=7
  { true >&7; } 2>/dev/null || exec 7>"$T/aquarium-builder-cpu.watched-$lane.lock"
  flock -n 7 || return 0                         # another one has the place
  [ "${until:-0}" -gt "$(date +%s)" ]
}
run() {                                          # the job in a process group of its own, so that all of it can be paused. $1: its slot
  local slot=$1 paused= cores=14-19 s; shift
  case $slot in x*) cores=6-19;; esac
  set -m
  case $slot in
    x*) taskset -c $cores nice -n 19 "$@" <&0 7>&- 9>&- & ;;       # this script alone holds an extra slot, so that it can let go of it
    *)  taskset -c $cores nice -n 19 "$@" <&0 7>&- & ;;
  esac
  local job=$!
  set +m
  trap 'kill -CONT -$job 2>/dev/null; kill -TERM -$job 2>/dev/null; wait $job; exit 143' TERM INT HUP
  while kill -0 $job 2>/dev/null; do
    if [ -n "$paused" ]; then case $slot in x*)    # an extra job that had to pause goes into the next ordinary slot, before any job that has not begun
      touch $T/aquarium-builder-cpu.first
      for s in ${BUILDER_SLOTS:-1 2 3 4}; do
        exec 8>"$T/aquarium-builder-cpu.$s.lock"
        if flock -n 8; then exec 9>&-; exec 9>&8; exec 8>&-; slot=$s; break; fi
        exec 8>&-
      done;; esac; fi
    if held $slot; then
      [ -z "$paused" ] && kill -STOP -$job 2>/dev/null && paused=1 && echo "builder_cpu: paused, the machine is needed (slot $slot)" >&2
    elif [ -n "$paused" ]; then
      kill -CONT -$job 2>/dev/null; paused=
    fi
    for _ in 1 2 3 4 5 6; do kill -0 $job 2>/dev/null || break; sleep 0.5; done
  done
  wait $job
}
while true; do
  for slot in ${BUILDER_SLOTS:-1 2 3 4}; do
    [ "$slot" != 7 ] && [ -n "$(find $T/aquarium-builder-cpu.first -newermt '-5 seconds' 2>/dev/null)" ] && break
    exec 9>"$T/aquarium-builder-cpu.$slot.lock"
    if flock -n 9; then
      if held $slot; then exec 9>&-; break; fi
      run $slot "$@"; exit $?
    fi
  done
  extra
  for ((k = 1; k <= EXTRA; k++)); do
    exec 9>"$T/aquarium-builder-cpu.x$k.lock"
    if flock -n 9; then run x$k "$@"; exit $?; fi
  done
  exec 9>&-
  sleep 1
done
