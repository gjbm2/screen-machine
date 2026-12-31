#!/bin/bash
# tests.sh NAME COPY SCENE pytest-args
R=/tmp/claude-1000/s/509632751876/scratchpad/school/r7; cd $R/tree2
(SM_DEPLOYMENT=finsbury setsid nohup /home/gjbm2/dev/screen-machine/aquarium/tools/bigtank_cpu.sh bash -c "cd $R/tree2; SCHOOL_COPY=$2 BIGTANK_SCENE=$3 PYTHONPATH=$R/tree2:$R exec python -m pytest -q -p no:cacheprovider -p schoolplug --tb=short ${*:4}" > $R/out/$1.log 2>&1; echo exit >> $R/out/$1.log) &
