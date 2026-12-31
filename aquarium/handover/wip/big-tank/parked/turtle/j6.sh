cd /home/gjbm2/dev/screen-machine
D=/tmp/claude-1000/s/509632751876/scratchpad/turtle
python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py -k 'turtle' 2>&1 | tail -3
PYTHONPATH=.:$D python -u $D/tank4.py 240 5 | tail -22
