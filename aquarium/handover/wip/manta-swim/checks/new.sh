C=aquarium/handover/wip/manta-swim/checks/tankcheck.py; export SCENE=aquarium/handover/wip/big-tank/publish/big-tank.json
for s in $SEEDS; do TRACE=${TR:-0} python $C $s 3 shark,manta > $OUT.$s 2>&1; done; echo done > $OUT.end
