cd /tmp/claude-1000/s/509632751876/scratchpad/ov
echo "== shaders"; PYTHONPATH=. BIGTANK_SHADERS=/tmp/claude-1000/s/509632751876/scratchpad/shape/shaders python -m aquarium.tools.bigtank_shark_check compile; echo "exit $?"
echo "== swim tests"; PYTHONPATH=. python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py 2>&1 | tail -4
