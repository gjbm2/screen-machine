"""measure.py <scene> <seed> <seconds> <new|old> <corals-from>: how much of what is seen is about a coral. Judged from positions alone, the same for old and new."""
import sys,json,time,numpy as np
from aquarium.service.views import windows
from aquarium.service.protocol import heading
from aquarium.service.world import features as F
from aquarium.service.world.sim import World
from aquarium.service.world.brain import HIDE,FEED,DIVE
scene,seed,secs,which=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
C=F.Colonies.load(scene)
if which=='old': F.Colonies.load=classmethod(lambda cls,d: cls([]))
v=windows(); w=World(scene,seed,[v['devtest-l'],v['devtest-r']]); a,b=w.animals,w.brain
name=np.array([s['name'] for s in w.cast.species])[w.cast.sp]
br=C.of(*F.BRANCHING); br=br[(C.R[br]>.11)&(C.at[br,2]>-7)]; bo=C.of(*F.BOULDERS); bo=bo[(C.R[bo]>.12)&(C.at[bo,2]>-7)]; tb=C.of('table','plate'); tb=tb[(C.R[tb]>.35)&(C.at[tb,2]>-8)]
own=np.isin(name,['dascyllus','chromis']); par=name=='parrotfish'; und=np.isin(name,['snapper','sweetlips','grouper']); wr=np.flatnonzero(name=='wrasse')
S=[]; feeds=dict(coral=0,rock=0); drops=0; last={}; trailing=np.zeros(w.cast.n); trails=0; looks=0; was_out=False; mode=b.mode.copy(); on=None
ownd=[]; vis_n=[]; t0=time.thread_time(); hidden=0
g_of=w.cast.group
near_heads={g:[] for g in np.unique(g_of[own])}
for n in range(secs*60):
    w.step()
    now=b.mode
    k=np.flatnonzero((now==FEED)&(mode!=FEED)&a.active)
    if len(k):
        see=w.windows.shows(a.pos[k],w.terrain)
        for i in k[see]:
            m=a.pos[i]+.47*a.L[i]*heading(a.yaw[i],a.pitch[i]); q=(m-C.at[bo]-C.up[bo]*(.45*C.H[bo])[:,None])/np.c_[.93*C.R[bo],.57*C.H[bo],.93*C.R[bo]]
            r=np.linalg.norm(q,axis=1); feeds['coral' if (np.abs(r-1)*np.minimum(C.R[bo],C.H[bo]))[r<1.6].min(initial=9)<.08 else 'rock']+=1
    d=(now==DIVE)&(mode!=DIVE)&own
    for g in np.unique(g_of[d]):
        kk=np.flatnonzero(d&(g_of==g)); last.setdefault(g,[]).extend([(w.t,i) for i in kk])
    mode=now.copy()
    if n%30: continue
    act=np.flatnonzero(a.active&~a.steered&np.isinf(b.guest_until)); see=np.zeros(w.cast.n,bool); see[act]=w.windows.shows(a.pos[act],w.terrain)
    row=dict(seen=int(see.sum()))
    i=np.flatnonzero(own); D=np.linalg.norm(a.pos[i][:,None]-C.top[br],axis=-1); j=D.argmin(1); S.append((see.copy(),j,D.min(1),D))
    k=np.flatnonzero(par&see); row['feed']=int(np.isin(now[k],[FEED]).sum())
    k=np.flatnonzero(und&see)
    if len(k):
        L=a.L[k]; up=np.linspace(0,.65,9)[:,None]; q=a.pos[k]+(.33*L+up)[...,None]*[0,1.,0]      # rock or coral over its back, not far up
        row['under']=int((w.terrain.distance(q.reshape(-1,3)).reshape(9,-1)<.09).any(0).sum())
    row['hide']=int((np.isin(now,[HIDE])&see).sum())
    P=np.flatnonzero(par&a.active); dd=np.linalg.norm(a.pos[wr][:,None]-a.pos[P],axis=-1).min(1)<.55
    trailing[wr]=np.where(dd,trailing[wr]+.5,0); trails+=int((see[wr]&(trailing[wr]==6)).sum()); row['trail']=int((see[wr]&(trailing[wr]>=3)).sum())
    G=np.flatnonzero(name=='grouper')[0]; 
    vis_n.append(row)
ms=1000*(time.thread_time()-t0)/(secs*60)
# a cloud's own heads: the ones (1 for dascyllus, 4 for chromis) most of it is nearest to over the whole run
i=np.flatnonzero(own); eng=np.zeros(len(S)); 
for g in np.unique(g_of[i]):
    m=np.flatnonzero(g_of[i]==g); cnt=np.bincount(np.concatenate([s[1][m] for s in S]),minlength=len(br)); q=np.argsort(-cnt)[:1 if name[i[m[0]]]=='dascyllus' else 4]
    for t,(see,j,dm,D) in enumerate(S): eng[t]+=((D[m][:,q]<C.R[br[q]]+.30).any(1)&see[i[m]]).sum()
ndrop=0; big=[]
for g,l in last.items():
    l=np.array(l); t=l[:,0]; p=0
    while p<len(t):
        q=np.searchsorted(t,t[p]+4); 
        if q-p>=5: ndrop+=1; big.append((round(t[p]),g,int(q-p)))
        p=q
mean=lambda key: float(np.mean([r.get(key,0) for r in vis_n]))
mins=secs/600
out=dict(which=which,seed=seed,seen=mean('seen'),cloud_seen=float(np.mean([s[0][own].sum() for s in S])),cloud_on_own_coral=float(eng.mean()),parrot_biting=mean('feed'),under_table=mean('under'),hiding=mean('hide'),trailing=mean('trail'),
 per10=dict(bites_on_coral=feeds['coral']/mins,bites_on_rock=feeds['rock']/mins,trail_episodes=trails/mins,drops=ndrop/mins),drops=big,events=w.programme.history,ms=round(ms,2))
out['engaged']=out['cloud_on_own_coral']+out['parrot_biting']+out['under_table']+out['trailing']
print(json.dumps(out,default=float))
