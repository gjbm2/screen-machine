cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.
Q="/home/gjbm2/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
LEV="level('north-screen', 'c', many=None)"
NOW="60, 'sg.AntiAliasingQuality': 2"; NEW="100, 'sg.AntiAliasingQuality': 2, 'r.AntiAliasingMethod': 1"
p() { # name steps level percent,cvars
 ID=$($Q add open-ocean --minutes 2 --who "Aquarium scenes" "scene_still --module aq_open_ocean --name $1 --steps $2still --cost --size 2560x1440 --call \"bring=lean()\" --call \"level=$3\" --call \"still=clip({out}, {w}, {h}, frames=30, percent=${4%%,*}, cost=True, cvars={${4#*,}})\"" | grep -o '24-[0-9]*-open-ocean[-0-9]*' | head -1); echo "$1 $ID"; $Q wait $ID | grep "FAILED\|still ok\|Error\|Lean" | grep -v "^\\$" | cut -c1-260; }
LEAN="$LEV or aq_open_ocean.swap('SM_OpenOcean_Shoal5Lean')"
p ov2_l_now bring,level, "$LEAN" "$NOW"
[ -f /mnt/c/Users/Greg/sm-aquarium/renders/unreal/ov2_l_now/0000.png ] || exit 1
p ov2_l_new "" x "$NEW"
p ov2_o_now level, "$LEV" "$NOW"
p ov2_o_new "" x "$NEW"
p ov2_l_now2 level, "$LEAN" "$NOW"
p ov2_l_new2 "" x "$NEW"
