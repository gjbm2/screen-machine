S=/tmp/claude-1000/s/509632751876/scratchpad; cd $S/ov; export PYTHONPATH=.
run() { echo "== $1 $(date +%T)"; shift; "$@"; echo "-- exit $?"; }
run drawing python $S/shape/mouth.py $S/shape/n6.png sandtiger
run shaders env BIGTANK_SHADERS=$S/shape/shaders python -m aquarium.tools.bigtank_shark_check compile
run swimtests python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py
run export python $S/shape/side.py sandtiger mesh maps
run movement python $S/shape/sidecheck.py move
run seams python $S/shape/sidecheck.py seam
