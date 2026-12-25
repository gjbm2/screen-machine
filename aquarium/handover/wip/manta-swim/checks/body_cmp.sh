# body_cmp.sh folder name : hardturn.py on a set of files
cd /home/gjbm2/dev/screen-machine; W=aquarium/handover/wip/manta-swim; export SM_DEPLOYMENT=finsbury PYTHONPATH=. READY=$W/$1
BUILDER_SLOTS="7 5 6 1 2 3 4" aquarium/tools/builder_cpu.sh python $W/checks/mine.py $W/checks/hardturn.py > $W/runs/glass/hard_$2.txt 2>&1
