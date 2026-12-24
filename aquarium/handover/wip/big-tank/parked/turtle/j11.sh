cd /home/gjbm2/dev/screen-machine
D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
PYTHONPATH=. python $D/film2.py plan
python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py -k turtle 2>&1 | tail -6
