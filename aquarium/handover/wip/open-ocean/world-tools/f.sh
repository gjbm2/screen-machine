cd ~/dev/screen-machine
python /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/life.py 1,2,3 170
F="python -m aquarium.tools.open_ocean_film"
for t in $(ls -t /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/rush_*.npz /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/drum_*.npz 2>/dev/null | head -2); do timeout 120 $F sheet $t ${t%.npz}.jpg --every .75 --size 960 540 --water open-ocean --eye 1.1 .30 .2; done
