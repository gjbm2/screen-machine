import sys,time,numpy as np
from rec import world
from scipy.spatial import cKDTree
kind,count,sd=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); every=float(sys.argv[4]) if len(sys.argv)>4 else 5
w=world(sd); [w.step() for _ in range(30)]
t=time.time(); p=w.programme._visit(kind,count=count); print('start %.2fs'%(time.time()-t),kind,count,'route',round(p.route.length,1),'stop',p.route.stop,'tube',p.tube.round(2),'pace %.2f'%p.pace,flush=True)
if len(sys.argv)>5: p.stay=float(sys.argv[5])
a=w.animals; t0=w.t; step=[]; rockmin=9; nn1=[]; pops=0; was=None; hop=0
import types
while w.passes and w.t-t0<400:
    s=time.thread_time(); w.step(); step.append(1e3*(time.thread_time()-s))
    act=a.active.copy()
    if was is not None:
        for c in (act&~was[0],was[0]&~act): pops+=int(w.windows.sees(a.pos[c],.4*a.L[c]).sum())
        b=act&was[0]&a.flown; hop=max(hop,np.linalg.norm(a.pos-was[1],axis=1)[b].max(initial=0))
    was=(act,a.pos.copy())
    k=p.i[a.active[p.i]]
    if w.tick%60==0 and len(k)>20:
        nose=np.c_[np.sin(a.yaw[k])*np.cos(a.pitch[k]),np.sin(a.pitch[k]),-np.cos(a.yaw[k])*np.cos(a.pitch[k])]
        r=min(w.terrain.distance(a.pos[k]+e*a.L[k][:,None]*nose).min() for e in (.47,0,-.45)); rockmin=min(rockmin,r)
    if w.tick%int(every*60)==0 and len(k)>20:
        c=a.pos[k]; d=cKDTree(c).query(c,k=2)[0][:,1]/a.L[k]; seen=w.windows.shows(c,w.terrain)
        # local order: with the twenty nearest
        j=cKDTree(c).query(c,k=20)[1]; loc=np.linalg.norm(p.h[p.live][:, :][j].mean(1),axis=1).mean()
        print('t %5.1f on %4d in sight %4d nnd %.2f 1%% %.2f order %.2f local %.2f v %.2f rock %.3f lag %.1f round %d alarmed %d ms %.1f/%.1f'%(w.t-t0,len(k),seen.sum(),np.median(d),np.percentile(d,1),np.linalg.norm(p.h[p.live].mean(0)),loc,a.v[k].mean(),r,p.head-p.s[p.live].min(),p.round.sum(),(p.alarm>0).sum(),*np.percentile(step[-int(every*60):],[50,99])),flush=True)
print('over after %.0f s'%(w.t-t0),'pops',pops,'rockmin %.3f'%rockmin,'hop %.3f'%hop)
