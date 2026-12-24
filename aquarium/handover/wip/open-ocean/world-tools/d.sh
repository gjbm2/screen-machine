cd ~/dev/screen-machine
F="python -m aquarium.tools.open_ocean_film"
$F tape /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/t2.npz --scene own --seconds 12 --warm 130 --seed 1 --fps 10
$F sheet /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/t2.npz /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/s2.jpg --every 1 --size 960 540 --water open-ocean --eye 1.1 .30 .2
python /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/prof2.py 1 30
python /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/trial.py '[{"count":16000,"apart":0.95,"near":0.68,"skin":0.5,"turn_with":0.1,"depth":[0.5,3.4],"water":[-4.4,4.4,-8.0,-2.8]},{"count":16000,"apart":0.95,"near":0.68,"skin":0.5,"depth":[0.5,3.4],"water":[-4.4,4.4,-8.0,-2.8]}]' 4 3,4 3
python /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/why.py
