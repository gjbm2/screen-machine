# name seeds
export SM_DEPLOYMENT=finsbury PYTHONPATH=. BUILDER_SLOTS="7 5 6 1 2 3 4" PROPEL=shark,trevally,turtle,manta; W=aquarium/handover/wip/manta-swim
aquarium/tools/builder_cpu.sh python $W/checks/mine.py $W/checks/seeds20.py 4 $2 $W/runs/glass/scene2.json > $W/runs/glass/$1.txt 2>&1
