cd /home/gjbm2/dev/screen-machine
python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py -k 'turtle' 2>&1 | tail -4
PYTHONPATH=. python -u /tmp/claude-1000/s/509632751876/scratchpad/turtle/tank4.py 240 5 | tail -7
