cd /tmp/claude-1000/s/275215689325/scratchpad/schools; T=aquarium/service/tests/test_world.py
timeout 2400 ./pt2.sh $T -s -k "(touches or continuous or tank_is_full or tick_fits) and reef" > t3.txt 2>&1
