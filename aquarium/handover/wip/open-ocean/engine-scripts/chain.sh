cd /home/gjbm2/dev/screen-machine; O=/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine
Q="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"; export PYTHONPATH=.; M="scene_still --module aq_open_ocean"
one() { ID=$($Q add open-ocean --minutes 3 --who "Aquarium scenes" "$@" | grep -o '24-[0-9]*-open-ocean[-0-9]*' | head -1); echo $ID; $Q wait $ID | cut -c1-300 | grep "FAILED\|still\|built\|Error\|cost" | tail -14; date; }
rm -f /mnt/c/Users/Greg/sm-aquarium/renders/unreal/ocean_e_north/0000.png   # check and dry.py --compile must have passed first
one "$M --name ocean_e_north --steps materials,level,still --size 2560x1440 --call \"materials=materials(['sardine', 'whaler', 'sardine_tape', 'whaler_tape'])\" --call \"level=level('north-screen', 'c', many=None)\" --call \"still=still({out}, {w}, {h}, cvars={'sg.AntiAliasingQuality': 2})\""
[ -f /mnt/c/Users/Greg/sm-aquarium/renders/unreal/ocean_e_north/0000.png ] || exit 1
one "$M --name ocean_clip3 --steps level,still --cost --size 2560x1440 --call \"level=level('north-screen', 'tape', many=None)\" --call \"still=clip({out}, {w}, {h}, frames=300, percent=60, cost=True, cvars={'sg.AntiAliasingQuality': 2})\""
one "$M --name ocean_clip3_aa1 --steps level,still --cost --size 2560x1440 --call \"level=level('north-screen', 'tape', many=None)\" --call \"still=clip({out}, {w}, {h}, first=150, frames=30, percent=60, cost=True, cvars={'sg.AntiAliasingQuality': 1})\""
