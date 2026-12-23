import sys,json,shutil,time,numpy as np
from pathlib import Path
from aquarium.tools.common import workspace
from aquarium.service.world.sim import World
from aquarium.service.views import windows
src=workspace()/"scene"; d=Path("/tmp/claude-1000/s/275215689325/scratchpad/anemone/scene"); d.mkdir(exist_ok=True)
shutil.copy(src/"reef_sdf.npz",d); r=json.loads((src/"reef.json").read_text())
r["features"]=[f for f in r["features"] if f["kind"]!="anemone"]
for s,R,p in (("magnifica",.28,(-5.1,-.7,-2.05)),("magnifica",.22,(-7.0,.18,-3.7)),("quadricolor",.15,(-3.1,-.6,-2.7)),("quadricolor",.13,(-5.75,-.7,-2.95)),("magnifica",.28,(5.2,-.68,-2.05)),("magnifica",.22,(3.15,-.2,-3.75)),("quadricolor",.15,(6.35,-.85,-3.05)),("quadricolor",.13,(3.6,-.8,-3.65))):
    from aquarium.service.world.terrain import Terrain
    r["features"].append(dict(kind="anemone",sort=s,pos=list(p),normal=[0,1,0],radius=R))
(d/"reef.json").write_text(json.dumps(r))
v=windows(); w=World(d,3,[v["devtest-l"],v["devtest-r"]])
w.anemones.foot=w.terrain.to_height(w.anemones.foot,0.0,8)
c=w.cast.slots("clownfish"); print("groups",w.cast.group[c],"hosts",w.brain.host[c],"feet",w.anemones.foot.round(2).tolist())
T=[];real=w._anemones
def timed():
    t=time.thread_time_ns(); real(); T.append(time.thread_time_ns()-t)
w._anemones=timed
O=[];far=[];ins=[];touch=[]
for k in range(60*int(sys.argv[1])):
    w.step()
    if k%30==0:
        O.append(w.anemones.open.copy())
        h=w.brain.host[c]; b=np.array([w.anemones.bed(i)[0] for i in h]); far.append(np.linalg.norm(w.animals.pos[c]-b,axis=1)); ins.append(w.anemones.nest[:,2].copy()); touch.append(w.anemones.touch[:,2].copy())
far=np.array(far); print("clownfish from the crown's middle, m: median",np.median(far,0).round(2),"95%",np.percentile(far,95,0).round(2),"max",far.max(0).round(2))
print("nested share",(np.array(ins)>.5).mean(0).round(2),"touched share",(np.array(touch)>.3).mean(0).round(2)); print("cost ms",np.median(T)/1e6, np.percentile(T,99)/1e6); print(w.report()["anemones_open"])
w.message(0,w.t)
O=np.array(O); print("open: mean",O.mean(0).round(2),"least",O.min(0).round(2)); s=O<0.7; print("closings",(np.diff(s.astype(int),axis=0)==1).sum(0),"shut at once",np.bincount(s.sum(1))/len(s))
