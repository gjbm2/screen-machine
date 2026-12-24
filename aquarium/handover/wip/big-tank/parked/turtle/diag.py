import numpy as np, sys
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; seed=int(sys.argv[1]); mins=float(sys.argv[2])
r=np.random.default_rng([seed,9]); t=TS.SwimTurtle([r.uniform(-8.5,8.5),r.uniform(-.8,1.5),r.uniform(-13,-2)],r.uniform(-np.pi,np.pi),seed=seed)
w=TS.Water([t],{"floor":t.floor,"surface":t.surface}); tip=[];log=[]
for i in range(int(mins*3600)):
    h=float(w.body.held[0]); p=float(w.body.phase[0]); t.step(DT); w.step(DT)
    tip.append(w.p.r[7+TS.STRIPS].copy())
    log.append((t.do,t.stage,t.want["turn"],t.w,t.speed,w.swim.xi[0,:3]@t.A[:,0],w.swim.xi[0,:3]@t.A[:,1],h,p,*t.effort,*t.fold,*t.look,t.bank,t.pitch,*t.pos,w.reflex.beating[0]))
tip=np.array(tip); a=np.linalg.norm(np.diff(tip,2,axis=0),axis=1)*3600
names="do stage wturn w speed slip heave held phase effL effR foldL foldR lookA lookU bank pitch x y z beat".split()
def show(k): print("  %7.2fs "%(k*DT)+" ".join("%s %s"%(n,v if isinstance(v,(str,int)) else "%.2f"%v) for n,v in zip(names,log[k])))
print("flipper spikes over 20:"); last=-99
for k in np.argsort(-a)[:400]:
    pass
for k in np.flatnonzero(a>20):
    if k-last>30: print(" acc %.0f"%a[k]); show(k); show(k+1); show(k+2)
    last=k
s=np.array([abs(l[5]) for l in log]); print("slides, worst spells:"); last=-999
for k in np.argsort(-s):
    if all(abs(k-q)>300 for q in getattr(show,"seen",[])):
        show.seen=getattr(show,"seen",[])+[k]; show(k)
        if len(show.seen)>7: break
do=np.array([l[0]+str(l[1]) for l in log]); wt=np.abs([l[2] for l in log])
for d in np.unique(do): print("  %-10s %4.1f%% of time, sliding %.0f%% of it"%(d,100*(do==d).mean(),100*(s[do==d]>.1).mean()))
for lo,hi in ((0,.05),(.05,.1),(.1,.2),(.2,.3),(.3,.4),(.4,.7)):
    m=(wt>=lo)&(wt<hi); print("  turn asked %.2f-%.2f: %4.1f%% of time, mean slide %.3f, over .10 %.0f%%"%(lo,hi,100*m.mean(),s[m].mean() if m.any() else 0,100*(s[m]>.1).mean() if m.any() else 0))
