cd /home/gjbm2/dev/screen-machine
D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
PYTHONPATH=. python $D/film2.py plan
python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py 2>&1 | tail -4
PYTHONPATH=.:$D python -u $D/tank4.py 240 5 | tail -6
PYTHONPATH=.:$D python -u $D/tank4.py 240 3 | tail -6
