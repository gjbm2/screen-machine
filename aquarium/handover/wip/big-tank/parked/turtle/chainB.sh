python -m pytest -q -p no:cacheprovider -p scratch_scene --tb=short aquarium/service/tests/test_bigtank.py > /tmp/claude-1000/s/509632751876/scratchpad/turtle/tbig5.out 2>&1
python -u -m aquarium.tools.bigtank_meet --scene aquarium/handover/wip/big-tank/publish/big-tank.json --propel shark,turtle --seeds 3,5,7 > /tmp/claude-1000/s/509632751876/scratchpad/turtle/meet357.out 2>&1
echo done > /tmp/claude-1000/s/509632751876/scratchpad/turtle/chainB.done
