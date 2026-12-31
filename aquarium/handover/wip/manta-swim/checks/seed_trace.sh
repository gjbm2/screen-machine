cd /home/gjbm2/dev/screen-machine; W=aquarium/handover/wip/manta-swim; export SM_DEPLOYMENT=finsbury PYTHONPATH=. READY=${READY:-$W/frozen}
~/.venvs/sm-aquarium/bin/python $W/checks/mine.py $W/checks/seed_trace.py "$@"
