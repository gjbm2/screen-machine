cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.
BUILDER_SLOTS="6 5 1 2 3 4" aquarium/tools/builder_cpu.sh bash -c "python -m aquarium.tools.open_ocean_fish check; python /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/dry.py --compile > /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/dry.txt 2>&1"; grep '^dry\|Error\|wrong\|FAILED\|called' /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/dry.txt | cut -c1-300; grep -q "^dry: clean" /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/dry.txt || exit 1
Q="/home/gjbm2/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
T="/Game/Aquarium/OpenOcean/Trial/M_OpenOcean_Sardine2"; A=aq_open_ocean
NEW="100, 'sg.AntiAliasingQuality': 2, 'r.AntiAliasingMethod': 1"
p() { ID=$($Q add open-ocean --minutes 2 --who "Aquarium scenes" "scene_still --module aq_open_ocean --name $1 --steps $2level,still --cost --size 2560x1440 --call \"materials=sardine(name='Sardine2', water=$A.W, home='/Trial') and None\" --call \"level=$3level('north-screen', 'c', many=None) or $A.swap('$4')\" --call \"still=clip({out}, {w}, {h}, frames=30, percent=${5%%,*}, cost=True, cvars={${5#*,}})\"" | grep -o '24-[0-9]*-open-ocean[-0-9]*' | head -1); echo "$1 $ID"; $Q wait $ID | grep "FAILED\|still ok\|Error\|levels from" | grep -v "^\\$" | cut -c1-260; }
p ov2_b materials, "lean(name='SM_OpenOcean_LeanB', skin='$T', look={'OF_RIM': 0.0}) or $A." SM_OpenOcean_LeanB "$NEW"
[ -f /mnt/c/Users/Greg/sm-aquarium/renders/unreal/ov2_b/0000.png ] || exit 1
p ov2_c "" "lean(name='SM_OpenOcean_LeanC', skin='$T', look={'OF_RIM': 0.0, 'OF_LOBE': 0.7}) or $A." SM_OpenOcean_LeanC "$NEW"
p ov2_d "" "lean(name='SM_OpenOcean_LeanD', skin='$T', look={'OF_RIM': 0.0, 'OF_LOBE': 0.7}, at=(4.0, 6.5)) or $A." SM_OpenOcean_LeanD "$NEW"
p ov2_c2 "" "" SM_OpenOcean_LeanC "$NEW"
~/.venvs/sm-aquarium/bin/python /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/results.py ov2_b ov2_c ov2_d ov2_c2 | cut -d'|' -f1
