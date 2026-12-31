"""why.py ROOT SEED SECS [events]: who travels tail first, jumps or touches rock, and what it was doing."""
import sys; R=sys.argv[1]; sys.path.insert(0,R)
import numpy as np
from collections import Counter
from aquarium.service import protocol as P, config
from aquarium.service.world.sim import World
seed,secs=int(sys.argv[2]),float(sys.argv[3]); ev=[e for e in (sys.argv[4].split(',') if len(sys.argv)>4 else []) if e]
MODES="HOLD PICK MOVE DIVE HIDE TO_FEED FEED TO_CLIENT POSE TRAVEL SLEEP ROAM".split()
w=World(config.built_scene(),seed); a,b=w.animals,w.brain; B=np.array([.47,.25,0,-.25,-.45]); name=np.array([s['name'] for s in w.cast.species])[w.cast.sp]
for _ in range(300): w.step()
n=int(secs*60); marks=[n//(len(ev)+1)*(i+1) for i in range(len(ev))]
back,jump,touch,ticks,rest=Counter(),Counter(),Counter(),Counter(),Counter(); worst={}; samples=[]; deep=Counter()
p,base,yaw=a.pos.copy(),a.base.copy(),a.yaw.copy(); act=a.active.copy(); run=np.zeros(a.n)
mv={}
for i in range(n):
    if i in marks: print(ev[marks.index(i)], w.event(ev[marks.index(i)]))
    w.step(); ok=a.active&act; vel=(a.pos-p)*60; h=P.heading(a.yaw,a.pitch); f=(vel*h).sum(1)/a.L; sp=np.linalg.norm(vel,axis=1)
    what=lambda j: ('steered' if a.steered[j] else MODES[b.mode[j]])+('+dart' if a.dart[j] else '')+('+wall' if a.room[j]<.3*a.L[j]+.02 else '')
    for j in np.flatnonzero(ok&(f<-.25)): back[name[j],what(j)]+=1; samples.append((-f[j],name[j],what(j),i,j))
    for j in np.flatnonzero(ok&(sp>np.maximum(1.5,1.35*np.maximum(a.v,0)+.3))&(sp<30)): jump[name[j],what(j)]+=1; worst[name[j]]=max(worst.get(name[j],(0,)),(round(float(sp[j])/60*100,1),what(j),i,int(j),round(float(a.v[j]),2)))
    on=np.flatnonzero(ok&(a.room<.7*a.L)); d=w.terrain.distance(a.pos[on]+B[:,None,None]*(a.L[on,None]*h[on])).min(0)
    for j,x in zip(on[d<0],d[d<0]): touch[name[j],what(j)]+=1; deep[name[j]]=min(deep[name[j]],round(float(x)*1000,1))
    for s in w.cast.species:
        k=w.cast.slots(s['name']); k=k[ok[k]]; ticks[s['name']]+=len(k)
        mv.setdefault(s['name'],[]).append(np.stack([a.v[k]/a.L[k],sp[k]/a.L[k],a.bends.K[k].__abs__().max(1),b.mode[k]]) )
    p,base,yaw,act=a.pos.copy(),a.base.copy(),a.yaw.copy(),a.active.copy()
print('ticks an animal',n)
for s in ticks:
    t=max(ticks[s],1); q=np.concatenate(mv[s],1)
    if not q.size: continue
    print(f"{s:14s} back>.25 {100*sum(c for (x,_),c in back.items() if x==s)/t:5.2f}% touch {100*sum(c for (x,_),c in touch.items() if x==s)/t:5.3f}% deepest {deep[s]} mm | v/L p10 50 90 {np.round(np.percentile(q[0],[10,50,90]),2)} |K| p50 90 {np.round(np.percentile(q[2],[50,90]),2)} modes "+' '.join(f'{MODES[m]} {100*(q[3]==m).mean():.0f}' for m in np.unique(q[3]).astype(int)))
print('BACK',*[f'{k[0]}/{k[1]}: {c}' for k,c in back.most_common(25)],sep='\n  ')
print('JUMP',*[f'{k[0]}/{k[1]}: {c}' for k,c in jump.most_common(12)],worst,sep='\n  ')
print('TOUCH',*[f'{k[0]}/{k[1]}: {c}' for k,c in touch.most_common(20)],sep='\n  ')
samples.sort(reverse=True); print('worst back',[(round(float(x[0]),2),)+x[1:3]+(x[3],int(x[4])) for x in samples[:8]])
