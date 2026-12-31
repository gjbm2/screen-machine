D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
date +%H:%M:%S; echo "drawers left: $(pgrep -fc 'film2.py draw')"; ls -la --time-style=+%H:%M:%S $D/f2_?.mp4 | cut -c24-110; cut -c1-220 $D/r_run.out; cat $D/r_run.err $D/r_test2.err; tail -4 $D/r_test2.out | cut -c1-250; curl -s -m 2 http://127.0.0.1:8707/api/v1/status | grep -o '"viewers": [0-9]*' | tr '\n' ' '; uptime | sed 's/.*load/load/'
