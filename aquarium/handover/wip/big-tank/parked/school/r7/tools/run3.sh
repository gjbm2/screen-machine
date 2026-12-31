#!/bin/bash
# run.sh NAME script.py args: one job in the line, on the frozen tree with the ledges
R=/tmp/claude-1000/s/509632751876/scratchpad/school/r7; cd $R/tree3
(SM_DEPLOYMENT=finsbury setsid nohup /home/gjbm2/dev/screen-machine/aquarium/tools/bigtank_cpu.sh bash -c "cd $R/tree3; PYTHONPATH=$R/tree3:$R exec python $R/$2 ${*:3}" > $R/out/$1.log 2>&1; echo exit >> $R/out/$1.log) &
