cd /tmp/claude-1000/s/275215689325/scratchpad/schools; T=aquarium/service/tests/test_world.py
timeout 900 ./go2.sh warm.py > warm.txt 2>&1
bash lane3.sh &
for k in crowd "way_through" opens_for "holds or opens_round" fright trevally_break wave_runs visitors_come hangs_in "spacing" "cast or same_seed or surface or terrain or swell or cloud_draws" runner; do echo "== $k"; timeout 1200 ./pt2.sh $T -s -k "$k" 2>&1 | grep -vE "^(platform|rootdir|plugins|cache|collected|$|=+ test session)"; done > t2.txt 2>&1
