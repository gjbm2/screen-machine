cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.
A="'sg.AntiAliasingQuality': 2"
Q="/home/gjbm2/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
p() { ID=$($Q add open-ocean --minutes 2 --who "Aquarium scenes" "scene_still --module aq_open_ocean --name $1 --steps $2still --cost --size 2560x1440 --call \"level=level('north-screen', 'c', many=None)\" --call \"still=clip({out}, {w}, {h}, frames=30, percent=$3, cost=True, cvars={$4})\"" | grep -o '24-[0-9]*-open-ocean[-0-9]*' | head -1); echo "$1 $ID"; $Q wait $ID | grep "FAILED\|still ok\|Error" | grep -v "^\\$" | cut -c1-160; }
p ov2_posed level, 60 "$A"
p ov2_posed0 "" 60 "$A, 'r.ForceLOD': 0"
p ov2_posed1 "" 60 "$A, 'r.ForceLOD': 1"
p ov2_posed_again "" 60 "$A"
