"""A reef's day measured: who is awake, asleep, lost or in sight; rock, hops, turns, pops, wakings, tick cost. Real reef, live windows.

    day_check.py <seed> day|slider|dusk [night at the start]      day 18 min of the reef's time, slider 12, dusk 55
"""
import sys, time, collections
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[4]))
import numpy as np
from aquarium.service import config, views, protocol as P
from aquarium.service.daylight import Day
from aquarium.service.world.sim import World
from aquarium.service.world import brain as B
import smconfig
seed=int(sys.argv[1]); mode=sys.argv[2]
t0=time.time()
w=World(config.built_scene(),seed,list(views.windows(strength=0.5).values()),night=float(sys.argv[3]) if len(sys.argv)>3 else 0.0)
print("scene",config.built_scene(),"init s",round(time.time()-t0,2),"n",w.cast.n,flush=True)
day=Day(smconfig.read_data(config.SCENE_DIR/"day.yaml"))
a,b=w.animals,w.brain
names=np.array([s["name"] for s in w.cast.species])[w.cast.sp]
BODY=np.array([.47,.25,0,-.25,-.45])
# schedule: list of (sim seconds, hour)
S={"day":[(0,12),(60,15),(420,20.6),(600,24),(660,28),(1020,32),(1100,34)],
   "slider":None,
   "dusk":[(0,16.8),(3000,20.6),(3300,21)]}[mode]
def hour(t):
    if mode=="slider": return [12,20.6,24,12,18.6,9,24,12][min(7,int(t//90))]
    return np.interp(t,*zip(*S))%24
T=720 if mode=="slider" else S[-1][0]
was=None; ms=[]; touch=collections.Counter(); wakes=collections.Counter(); slept_since=np.zeros(a.n)
worst=(9,);hopw=(0,);yaww=(0,);pops=[]
lastlevel=None
nextlog=0
stats=collections.defaultdict(list)
for n in range(int(T*60)):
    if n%15==0:
        h=hour(w.t); lv=round(float(day._at("night",h)),3)
        if lv!=lastlevel: w.set_night(lv); lastlevel=lv
    t=time.thread_time(); w.step(); ms.append(1000*(time.thread_time()-t))
    on=np.flatnonzero(a.active)
    p=a.pos[on,None]+BODY[:,None]*(a.L[on,None]*P.heading(a.yaw[on],a.pitch[on]))[:,None]
    d=w.terrain.sample(p)[0].min(1)
    m=d.argmin()
    if d[m]<worst[0]: worst=(float(d[m]),names[on[m]],round(w.t,1),bool(a.asleep[on[m]]))
    for i in on[d<0]: touch[names[i]]+=1
    if was:
        ch=np.flatnonzero(a.active!=was[0])
        for i in ch[w.windows.sees(a.pos[ch],0.4*a.L[ch])] if len(ch) else []: pops.append((round(w.t,1),names[i]))
        both=a.active&was[0]
        hop=np.linalg.norm(a.pos-was[1],axis=1)*both; i=hop.argmax()
        if hop[i]>hopw[0]: hopw=(float(hop[i]),names[i],round(w.t,1))
        dy=np.abs((a.yaw-was[2]+np.pi)%(2*np.pi)-np.pi)*both; i=dy.argmax()
        if dy[i]>yaww[0]: yaww=(float(dy[i]),names[i],round(w.t,1))
        up=np.flatnonzero(was[3]&~a.asleep&w.night.abed)
        for i in up: wakes[names[i]]+=1
    was=(a.active.copy(),a.pos.copy(),a.yaw.copy(),a.asleep.copy())
    if w.t>=nextlog:
        nextlog+=30 if mode!="dusk" else 150
        vis=w.windows.shows(a.pos,w.terrain)&a.active
        aw=vis&~a.asleep&~a.steered; sl=vis&a.asleep
        lost=w.night.abed&~a.asleep
        print(f"t{w.t:6.0f} h{hour(w.t):5.1f} night{w.night.level:.2f} awake_vis{aw.sum():4d} asleep_vis{sl.sum():4d} asleep{a.asleep.sum():4d} abed_awake{lost.sum():4d} abed_awake_vis{(lost&vis).sum():4d} back{w.night.back.sum():4d} modes{np.bincount(b.mode[a.active],minlength=11).tolist()} on{[p.kind for p in w.passes]}",flush=True)
        if w.night.level>0.99: print("   visible sleepers",dict(collections.Counter(names[sl])),"awake",dict(collections.Counter(names[aw])),"lost",dict(collections.Counter(names[lost])))
print("rock",worst,"touch ticks",dict(touch)); print("hop",hopw,"yaw",yaww,"pops",pops[:10],len(pops))
print("woke while abed",dict(wakes)); q=np.percentile(ms,[50,90,99,100]); print("ms",q.round(2))
