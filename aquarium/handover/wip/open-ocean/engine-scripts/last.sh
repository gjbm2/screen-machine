cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.
Q="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
ID=$($Q add open-ocean --minutes 3 --who "Aquarium scenes" "scene_still --module aq_open_ocean --name ocean_live --steps materials,live --call \"materials=materials(['water', 'backdrop', 'surface', 'sun', 'specks', 'sardine', 'whaler'])\" --call \"live=live()\"" | grep -o '24-[0-9]*-open-ocean[-0-9]*' | head -1)
echo $ID; $Q wait $ID | cut -c1-400; date
