cd /home/gjbm2/dev/screen-machine
python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py > /tmp/claude-1000/s/509632751876/scratchpad/turtle/r5/swim6.out 2>&1
python -u -m aquarium.tools.bigtank_turtle_life --seeds 4 --minutes 15 --room=-11.75,11.75,-22.5 > /tmp/claude-1000/s/509632751876/scratchpad/turtle/r5/life6.out 2>&1
python -u /tmp/claude-1000/s/509632751876/scratchpad/turtle/film4.py plan > /tmp/claude-1000/s/509632751876/scratchpad/turtle/r5/plan6.out 2>&1
python -u -m aquarium.tools.bigtank_meet --scene /tmp/claude-1000/s/509632751876/scratchpad/turtle/scene/big-tank.json --propel shark,trevally,turtle --seeds 3,5,7 > /tmp/claude-1000/s/509632751876/scratchpad/turtle/r5/meet6.out 2>&1
python -u -m aquarium.tools.bigtank_turtle_life --seeds 4 --minutes 15 --room=-13,13,-30 > /tmp/claude-1000/s/509632751876/scratchpad/turtle/r5/life6b.out 2>&1
SM_DEPLOYMENT=finsbury python -m pytest -q -p no:cacheprovider -p scratch_scene aquarium/service/tests/test_bigtank.py > /tmp/claude-1000/s/509632751876/scratchpad/turtle/r5/tank6.out 2>&1
echo done > /tmp/claude-1000/s/509632751876/scratchpad/turtle/r5/checks.done
