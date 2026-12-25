# bench.sh folder name script args : a check on a set of files
cd /home/gjbm2/dev/screen-machine; W=aquarium/handover/wip/manta-swim; export SM_DEPLOYMENT=finsbury PYTHONPATH=. READY=$W/$1; n=$2; s=$3; shift 3
~/.venvs/sm-aquarium/bin/python $W/checks/mine.py $W/checks/$s "$@" > $W/runs/glass/${n}.txt 2>&1
