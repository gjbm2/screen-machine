# judge.sh name seed : the frozen set on the live scene, every kind on its own body as live
export READY=/home/gjbm2/dev/screen-machine/aquarium/handover/wip/manta-swim/frozen2 SM_DEPLOYMENT=finsbury PYTHONPATH=. BUILDER_SLOTS="7 5 6 1 2 3 4" NATURAL=1 PROPEL=shark,trevally,turtle,manta; W=aquarium/handover/wip/manta-swim
aquarium/tools/builder_cpu.sh python $W/checks/mine.py $W/checks/seeds20.py 4 $2 aquarium/scene/big-tank.json > $W/runs/glass/$1.txt 2>&1
