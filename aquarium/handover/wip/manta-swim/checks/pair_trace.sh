cd /home/gjbm2/dev/screen-machine; W=aquarium/handover/wip/manta-swim; export SM_DEPLOYMENT=finsbury PYTHONPATH=. READY=${READY:-$W/ready} BUILDER_SLOTS="7 5 6 1 2 3 4"
aquarium/tools/builder_cpu.sh python $W/checks/mine.py $W/checks/pair_trace.py "$@"
