D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
for f in r_tests r_plan r_pose r_meet3 r_meet5 r_meet7; do echo "== $f"; tail -${1:-3} $D/$f.out | cut -c1-230; tail -1 $D/$f.err | cut -c1-120; done
echo "viewers: $(curl -s -m 2 http://127.0.0.1:8707/api/v1/status | grep -o '"viewers": [0-9]*' | tr '\n' ' ')"; date +%H:%M; uptime | sed 's/.*load/load/'
