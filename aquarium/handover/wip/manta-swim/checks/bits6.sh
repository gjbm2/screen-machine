cd /home/gjbm2/dev/screen-machine; W=aquarium/handover/wip/manta-swim; export SM_DEPLOYMENT=finsbury PYTHONPATH=. BUILDER_SLOTS="7 5 6 1 2 3 4"
aquarium/tools/builder_cpu.sh python $W/checks/bits.py 240 5 aquarium/scene/big-tank.json shark,trevally,turtle > $W/runs/glass/bits6_repo.txt 2>&1
READY=$W/rvo1 ONLY=bigtank_ahead,bigtank aquarium/tools/builder_cpu.sh python $W/checks/mine.py $W/checks/bits.py 240 5 aquarium/scene/big-tank.json shark,trevally,turtle > $W/runs/glass/bits6_mine.txt 2>&1
