cd /home/gjbm2/dev/screen-machine
D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
echo "== test_swim (all)"; python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py 2>&1 | tail -4
echo "== four minutes"; PYTHONPATH=.:$D python -u $D/tank4.py 240 5 | tail -6
echo "== test_bigtank on the scratch scene"; PYTHONPATH=.:$D python -m pytest -q -p no:cacheprovider -p scratch_scene aquarium/service/tests/test_bigtank.py 2>&1 | tail -15
echo "== the runner's own loop, 60 s"; PYTHONPATH=.:$D python $D/runner_try.py 60 2>&1 | tail -5
