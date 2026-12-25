cd /home/gjbm2/dev/screen-machine; W=aquarium/handover/wip/manta-swim; export SM_DEPLOYMENT=finsbury PYTHONPATH=.
for s in 21 23; do echo "seed $s live"; ~/.venvs/sm-aquarium/bin/python $W/checks/starts.py $s shark,trevally,turtle 2>&1 | tail -2
 echo "seed $s mine"; READY=$W/frozen ~/.venvs/sm-aquarium/bin/python $W/checks/mine.py $W/checks/starts.py $s shark,trevally,turtle,manta 2>&1 | tail -2; done
