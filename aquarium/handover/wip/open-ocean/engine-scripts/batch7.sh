cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.
Q="/home/gjbm2/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"; A=aq_open_ocean
p() { ID=$($Q add open-ocean --minutes 1 --who "Aquarium scenes" "scene_still --module aq_open_ocean --name $1 --steps level,still --cost --size 2560x1440 --call \"level=$2\" --call \"still=clip({out}, {w}, {h}, frames=30, percent=$3, cost=True, cvars={'sg.AntiAliasingQuality': 2$4})\"" | grep -o '24-[0-9]*-open-ocean[-0-9]*' | head -1); echo "$1 $ID"; $Q wait $ID | grep "FAILED\|still ok\|Error" | grep -v "^\\$" | cut -c1-160; }
for i in 1 2; do
p ov2_s_old$i "level('south-screen', 'b', many=None)" 60 ""
p ov2_s_new$i "level('south-screen', 'b', many=None) or $A.swap('SM_OpenOcean_LeanE')" 100 ", 'r.AntiAliasingMethod': 1"
done
~/.venvs/sm-aquarium/bin/python /tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/results.py ov2_s_old1 ov2_s_new1 ov2_s_old2 ov2_s_new2 | cut -d'|' -f1
