cd /home/gjbm2/dev/screen-machine; W=aquarium/handover/wip/manta-swim; export SM_DEPLOYMENT=finsbury PYTHONPATH=.
~/.venvs/sm-aquarium/bin/python $W/checks/bits.py 240 5 aquarium/scene/big-tank.json shark,trevally,turtle > $W/runs/glass/bits4_repo.txt 2>&1
READY=$W/frozen3 ONLY=bigtank_ahead,bigtank ~/.venvs/sm-aquarium/bin/python $W/checks/mine.py $W/checks/bits.py 240 5 aquarium/scene/big-tank.json shark,trevally,turtle > $W/runs/glass/bits4_mine.txt 2>&1
