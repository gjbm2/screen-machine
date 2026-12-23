#!/bin/bash
# take what others have committed into my copies
S=/tmp/claude-1000/s/275215689325/scratchpad/schools; cd /home/gjbm2/dev/screen-machine
for f in brain programme school sim streams __init__ window company hunt shoal shoal_core; do p=aquarium/service/world/$f.py; git cat-file -e HEAD:$p 2>/dev/null || continue
 git show HEAD:$p > $S/new.py; [ -f $S/work/head_$f.py ] || git show 6f2c1dcb6:$p > $S/work/head_$f.py
 cmp -s $S/new.py $S/work/head_$f.py || { git merge-file $S/work/$f.py $S/work/head_$f.py $S/new.py && echo merged $f || echo CONFLICT $f; cp $S/new.py $S/work/head_$f.py; }; done
p=aquarium/service/tests/test_world.py; git show HEAD:$p > $S/new.py; [ -f $S/work/head_test_world.py ] || git show 471d39cd2:$p > $S/work/head_test_world.py
cmp -s $S/new.py $S/work/head_test_world.py || { git merge-file $S/work/test_world.py $S/work/head_test_world.py $S/new.py && echo merged test || echo CONFLICT test; cp $S/new.py $S/work/head_test_world.py; }
