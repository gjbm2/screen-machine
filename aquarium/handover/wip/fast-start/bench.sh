#!/bin/bash
# start_bench.py with the two questions it may not ask itself (smconfig/devices.py keeps it from every live port): is an aquarium watched, does a
# screen show a live picture? Asked here, read only, every 2 s; the answer is a file that the bench reads. No answer or an old one counts as yes.
#   aquarium/handover/wip/fast-start/bench.sh run before,after reef --times 3
cd "$(dirname "$0")/../../../.." || exit 1
export BENCH_WATCH; BENCH_WATCH=$(mktemp /tmp/aquarium-bench-watch.XXXXXX)
export BENCH_HOST; BENCH_HOST=$(hostname -I | awk '{print $1}')       # this Linux's own address, as aquarium/service/config.py _own_address
ask() {
  local v s
  v=$(curl -s -m 3 127.0.0.1:8707/healthz | grep -oE '"viewers": *[0-9]+' | grep -oE '[0-9]+$')
  s=$(curl -s -m 3 127.0.0.1:8702/api/state | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["sessions"]))' 2>/dev/null)
  if [ "$v" = 0 ] && [ "$s" = 0 ]; then echo quiet; else echo "viewers ${v:-?}, live sessions ${s:-?}"; fi > "$BENCH_WATCH.new"
  mv "$BENCH_WATCH.new" "$BENCH_WATCH"
}
ask
( while sleep 2; do ask; done ) & asker=$!
trap 'kill $asker 2>/dev/null; rm -f "$BENCH_WATCH" "$BENCH_WATCH.new"' EXIT
"$HOME/.venvs/sm-aquarium/bin/python" aquarium/handover/wip/fast-start/start_bench.py "$@"
