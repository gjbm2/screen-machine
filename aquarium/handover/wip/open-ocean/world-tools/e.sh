cd ~/dev/screen-machine
python /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/prof2.py 1 20
timeout 120 python -m pytest -q -x -p no:cacheprovider aquarium/service/tests/test_open_ocean_school.py 2>&1 | tail -30
python /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/life.py '{}' 5 1,2 170
F="python -m aquarium.tools.open_ocean_film"
$F tape /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/t3.npz --scene own --seconds 10 --warm 70 --seed 3 --fps 10
$F sheet /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/t3.npz /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/s3.jpg --every .8 --size 960 540 --water open-ocean --eye 1.1 .30 .2
python /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/wall_ours.py /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/t3.npz 0,40 /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/w3_%d.png 1.1 .3 .2
