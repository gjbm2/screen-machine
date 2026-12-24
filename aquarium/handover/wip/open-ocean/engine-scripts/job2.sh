cd /home/gjbm2/dev/screen-machine
O=/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine
[ -f /mnt/c/Users/Greg/sm-aquarium/assets/open-ocean/moments.json ] || python -m aquarium.tools.open_ocean_engine moments --at 25,55,85,115 --seed 1
for m in a b c d; do for s in south north; do python -m aquarium.tools.open_ocean_engine look $m $O/look_$m$s.png --screen $s-screen; done; done
python -m aquarium.tools.open_ocean_engine tape --at 50 --seconds 8 --seed 1
