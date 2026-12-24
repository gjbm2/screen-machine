# try.sh NAME PERCENT "'r.X': 1, ..." [frames] [w x h]: one second of the rush (30 pictures a second), one job
cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.
Q="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
ID=$($Q add open-ocean --minutes 1 --who "Aquarium scenes" "scene_still --module aq_open_ocean --name $1 --steps still --cost --size ${5:-2560x1440} --call \"still=clip({out}, {w}, {h}, first=150, frames=${4:-30}, percent=$2, cost=True, cvars={$3})\"" | grep -o '24-[0-9]*-open-ocean[-0-9]*' | head -1)
echo "$1 $ID"; $Q wait $ID | grep "FAILED\|still\|Error" | grep -v "^\\$" | cut -c1-200
