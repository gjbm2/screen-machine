cd /home/gjbm2/dev/screen-machine; S=/tmp/claude-1000/s/509632751876/scratchpad
while pgrep -f "[b]igtank_export_shark sandtiger maps" >/dev/null; do sleep 2; done
grep -q "sandtiger: textures done" $S/shape/maps2_sandtiger.log || { echo "STOP maps failed"; exit 1; }
BUILDER_SLOTS="7 6 5 1 2 3 4" aquarium/tools/builder_cpu.sh python -m aquarium.tools.bigtank_export_shark sandtiger blacktip spec || { echo "STOP spec failed"; exit 1; }
python3 - <<'P' || { echo "STOP spec differs beyond the sand tiger's maps"; exit 1; }
import json,sys
a=json.load(open('/tmp/claude-1000/s/509632751876/scratchpad/shape/spec_before.json')); b=json.load(open('/mnt/c/Users/Greg/sm-aquarium/assets/big-tank/bigtank_sharks.json'))
def walk(x,y,p=''):
    if isinstance(x,dict) and isinstance(y,dict):
        for k in sorted(set(x)|set(y)): yield from walk(x.get(k),y.get(k),p+'/'+k)
    elif x!=y: yield p
d=list(walk(a,b)); print('changed in the spec:',d); sys.exit(any('andtiger' not in q or not q.startswith('/textures') for q in d) or not d)
P
st() { echo "bigtank_still --steps level,still --pose $1 --name $2 --size 2560x1440 --percent 100"; }
~/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs add big-tank --minutes 25 --who "big tank sand tiger's tail" "bigtank_still --steps bring,materials --only sandtiger" "bigtank_still --steps live" "$(st sandtiger_side~0.672~-0.84 r7_st_tail)" "$(st sandtiger_side r7_st_side)" "$(st sandtiger_one r7_st_one)" "$(st sandtiger_above r7_st_above)" "$(st sandtiger_head r7_st_head)" "bigtank_still --steps live"
echo GO-DONE
