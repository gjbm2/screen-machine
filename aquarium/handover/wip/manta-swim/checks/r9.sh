python aquarium/handover/wip/manta-swim/checks/noseon.py 45 > /tmp/claude-1000/s/509632751876/scratchpad/manta/no9.out 2>&1
export SCENE=aquarium/handover/wip/manta-swim/../big-tank/publish/big-tank.json
for s in 5 3; do TRACE=$((s==5)) python aquarium/handover/wip/manta-swim/checks/tankcheck.py $s 2.5 shark,manta > /tmp/claude-1000/s/509632751876/scratchpad/manta/n8.$s 2>&1; done
