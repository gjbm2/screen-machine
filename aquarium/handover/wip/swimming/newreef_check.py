"""newreef_check.py ROOT SCENE SEED: visits of every kind, who is stuck, who has no bed or gives up on the way to it; who touches or jumps, by name and place"""
import sys,collections,logging; R=sys.argv[1]; sys.path.insert(0,R); logging.disable(logging.CRITICAL)
import numpy as np
from pathlib import Path
from aquarium.service import protocol as P
from aquarium.service.world.sim import World
from aquarium.service.world.night import Night,_off
from aquarium.service.world.streams import KINDS
nobed=collections.Counter(); mk=Night._make_beds
def make(self,i,kind):
    mk(self,i,kind); L=float(self.w.animals.L[i].max()); at=self.w.terrain.to_height(self.w.brain.home[i],_off(L),8)
    if np.allclose(self.bed[i],at): nobed[self.w.cast.species[self.w.cast.sp[i[0]]]['name']]+=len(i)
Night._make_beds=make
w=World(Path(sys.argv[2]),int(sys.argv[3])); a,b=w.animals,w.brain; B=np.array([.47,.25,0,-.25,-.45])
name=np.array([s['name'] for s in w.cast.species])[w.cast.sp]; print('surface',w.terrain.surface_y,'active',int(a.active.sum()),'no bed found for',dict(nobed),flush=True)
touch,hop,stuck,top=collections.Counter(),{},collections.Counter(),collections.defaultdict(lambda:-9.); where={}
old=None; pos=a.pos.copy(); act=a.active.copy(); seen=collections.defaultdict(list); visits=collections.defaultdict(lambda:[0,0]); n=0
def run(secs):
    global old,pos,act,n
    for _ in range(int(secs*60)):
        w.step(); n+=1; on=np.flatnonzero(a.active)
        q=a.pos[on,None]+B[:,None]*(a.L[on,None]*P.heading(a.yaw[on],a.pitch[on]))[:,None]; d=w.terrain.sample(q)[0].min(1); y=q[...,1].max(1)
        for i,x in zip(on[d<0],d[d<0]): touch[name[i],int(b.mode[i])]+=1; where.setdefault((name[i],'touch'),a.pos[i].round(2).tolist()+[round(float(x)*1000,1),'mm',round(w.t,1)])
        for i in on[y>=w.terrain.surface_y]: touch[name[i],'surface']+=1
        for s in set(name[on]): top[s]=max(top[s],y[name[on]==s].max())
        h=np.linalg.norm(a.pos-pos,axis=1)*(a.active&act); j=int(h.argmax()); hop[name[j]]=max(hop.get(name[j],0),round(float(h[j]),3)); pos=a.pos.copy(); act=a.active.copy()
        if n%600==0:
            if old is not None:
                far=np.linalg.norm(a.aim-a.base,axis=1); k=np.flatnonzero(a.active&act&a.go&old[1]&(np.linalg.norm(a.base-old[0],axis=1)<.5*a.L)&(far>1.5*a.L)&(np.linalg.norm(old[2]-old[0],axis=1)>1.5*a.L))
                for i in k: stuck[name[i],int(b.mode[i])]+=1; print('  stuck',name[i],i,'mode',int(b.mode[i]),'at',a.pos[i].round(2).tolist(),'aim',a.aim[i].round(2).tolist(),'to rock',round(float(a.room[i]),2),'v/L',round(a.v[i]/a.L[i],2),'L',round(a.L[i],2),'tries',int(w.night.tries[i]),'t',round(w.t),flush=True)
            old=(a.base.copy(),(a.go&a.active).copy(),a.aim.copy())
for turn in range(3):
    for k in KINDS:
        for _ in range(4):
            v=visits[k]; v[0]+=1
            if any(x.kind==k for x in w.passes): v[0]-=1; v.append('still here'); break
            if w.event(k): v[1]+=1; break
            v.append('no way')
        run(9)
print('visits [asked, came]',dict(visits)); print('by day: touch',dict(touch),'stuck',dict(stuck),'hop',max(hop.values()),{k:v for k,v in hop.items() if v>.045})
w.set_night(1.0); run(130); N=w.night; k=np.flatnonzero(N.sleeps&a.active); near=np.linalg.norm(a.base[k]-N.own[0][k],axis=1)<.5*a.L[k]+.05
c=collections.Counter; print('night: sleepers',len(k),'in their own bed',int((near&a.asleep[k]).sum()),'asleep elsewhere',dict(c(name[k[~near&a.asleep[k]]].tolist())),'still up',dict(c(name[k[~a.asleep[k]]].tolist())))
w.set_night(0.0); run(60); print('morning: still abed',int(a.asleep.sum()),'not yet home',dict(c(name[N.back&a.active].tolist())))
print('all: touch',dict(touch),'stuck',dict(stuck),'hop',max(hop.values()),'nearest to the surface',{x:round(w.terrain.surface_y-float(v),2) for x,v in top.items() if w.terrain.surface_y-v<.3}); print(where)
