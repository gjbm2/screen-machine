# live.sh name seed : the repo's files, the live propel (manta on its old motion), same checks
cd /home/gjbm2/dev/screen-machine
export SM_DEPLOYMENT=finsbury PYTHONPATH=. BUILDER_SLOTS="7 5 6 1 2 3 4" NATURAL=1 PROPEL=shark,trevally,turtle; W=aquarium/handover/wip/manta-swim
aquarium/tools/builder_cpu.sh python $W/checks/seeds20.py 4 $2 aquarium/scene/big-tank.json > $W/runs/glass/$1.txt 2>&1
