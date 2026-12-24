#!/bin/bash
# engine.py with the questions it may not ask itself: does a screen show a live picture, is an aquarium watched? (as wip/fast-start/bench.sh)
#   ./engine.sh RUN REC.pkl NAME [key=value ...]       RUN: the run tree (mkrun.py). Holds the shared session's lock, taken between two of its jobs.
HERE=$(cd "$(dirname "$0")" && pwd); RUN=$1; shift
export BENCH_WATCH; BENCH_WATCH=$(mktemp /tmp/aquarium-bench-watch.XXXXXX)
export BENCH_HOST; BENCH_HOST=$(hostname -I | awk '{print $1}')       # this Linux's own address, as aquarium/service/config.py _own_address
# The screens' answer now and then takes 20 s when the PC is full (24 Dec): it is asked beside the other one, and holds for 40 s.
screens() {
  local n; n=$(curl -s -m 35 127.0.0.1:8702/api/state | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["sessions"]))' 2>/dev/null)
  [ -n "$n" ] && echo "$n" > "$BENCH_WATCH.screens.new" && mv "$BENCH_WATCH.screens.new" "$BENCH_WATCH.screens"
}
ask() {
  local v s=
  v=$(curl -s -m 3 127.0.0.1:8707/healthz | grep -oE '"viewers": *[0-9]+' | grep -oE '[0-9]+$')
  [ -n "$(find "$BENCH_WATCH.screens" -newermt '-40 seconds' 2>/dev/null)" ] && s=$(cat "$BENCH_WATCH.screens")
  if [ "$v" = 0 ] && [ "$s" = 0 ]; then echo quiet; else echo "viewers ${v:-?}, live sessions ${s:-?}"; fi > "$BENCH_WATCH.new"
  mv "$BENCH_WATCH.new" "$BENCH_WATCH"
}
screens; ask
( while sleep 2; do ask; done ) & asker=$!
( while sleep 2; do screens; done ) & asker2=$!
trap 'kill $asker $asker2 2>/dev/null; rm -f "$BENCH_WATCH"*' EXIT
sleep 1
until [ "$(cat $BENCH_WATCH)" = quiet ]; do echo "waiting: $(cat $BENCH_WATCH)"; sleep 10; done
cd "$RUN" && PYTHONPATH="$RUN" flock /tmp/aquarium-unreal.lock flock /tmp/aquarium-gpu.lock "$HOME/.venvs/sm-aquarium/bin/python" "$HERE/engine.py" "$@"
