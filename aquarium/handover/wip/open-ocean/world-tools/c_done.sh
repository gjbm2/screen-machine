cd ~/dev/screen-machine
F="python -m aquarium.tools.open_ocean_film"
export SCENE_FILM_SS=1
$F tape /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/t1.npz --scene own --seconds 8 --warm 100 --seed 2 --fps 10
$F sheet /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/t1.npz /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/s1.jpg --every .7 --size 960 540 --water open-ocean --eye 1.1 .30 .2
python /tmp/claude-1000/s/881950641706/scratchpad/ocean-world/trial.py '[{"count":14000,"apart":0.85,"near":0.6,"skin":0.5,"turn_with":0.1,"depth":[0.7,3.8],"water":[-4.6,4.6,-9.2,-3.2]}]' 4 1,2 3
timeout 200 python -m pytest -q -s -x -p no:cacheprovider aquarium/service/tests/test_scenes.py -k open-ocean 2>&1 | tail -30
