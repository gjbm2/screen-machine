cd /home/gjbm2/dev/screen-machine
D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
PYTHONPATH=. python $D/cost2.py
echo "== runner, sharks only (the live scene's propel)"; WORLD=scratch_world_shark:World PYTHONPATH=.:$D python $D/runner_try.py 45 2>&1 | tail -3
echo "== runner, sharks and turtle (scratch scene)"; PYTHONPATH=.:$D python $D/runner_try.py 45 2>&1 | tail -3
echo "== runner, sharks only again"; WORLD=scratch_world_shark:World PYTHONPATH=.:$D python $D/runner_try.py 45 2>&1 | tail -2
echo "== runner, sharks and turtle again"; PYTHONPATH=.:$D python $D/runner_try.py 45 2>&1 | tail -2
