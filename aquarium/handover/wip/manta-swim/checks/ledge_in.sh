cd /home/gjbm2/dev/screen-machine; export SM_DEPLOYMENT=finsbury PYTHONPATH=.; W=aquarium/handover/wip/manta-swim
~/.venvs/sm-aquarium/bin/python $W/checks/ledge_in.py 24 manta0 32 > $W/runs/glass/ledge_24.txt 2>&1
~/.venvs/sm-aquarium/bin/python $W/checks/ledge_in.py 22 manta1 228 > $W/runs/glass/ledge_22.txt 2>&1
