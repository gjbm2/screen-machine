D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
timeout 90 python $D/cache.py; timeout 90 python $D/glass.py $D/g.png 10 12 13.5 15 16.5 18; echo glass; timeout 120 python $D/sim.py
