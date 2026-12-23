"""How each species travels, by day on the built reef. ROOT is a repo, or a copy of one's aquarium folder in a folder of its own.

    SM_DEPLOYMENT=<id> PYTHONPATH=<repo> python gait_check.py ROOT SEED SECS [event,event]

back>.25, >.10: share of the time it moves over the ground towards its own tail faster than that, body lengths a second, percent;
long s: the longest such run; course deg: median angle between where it goes and where it points, over 0.5 L/s; v: speed through the
water, L/s; <.3: percent of the time slower than that; sharp/s: turns over 45 degrees in half a second; K>1, p90: percent of the time
that the largest curvature is over 1 per body length, and its 90th percentile; lead: percent of bends that the head turns into;
tailamp: tail strength, 1 = a steady beat; pamp: pectoral strength; hold: percent of the time on the spot."""
import sys,time; R=sys.argv[1]; sys.path.insert(0,R)
import numpy as np
from aquarium.service import protocol as P, config
import aquarium; assert aquarium.__path__[0].startswith(R), aquarium.__path__
from aquarium.service.world.sim import World
sd=int(sys.argv[2]); secs=float(sys.argv[3]); ev=sys.argv[4].split(',') if len(sys.argv)>4 else []
w=World(config.built_scene(),sd); a=w.animals; dt=1/60
for i in range(300):
    w.step()
for e in ev: print(e,w.event(e))
n=int(secs*60); N=a.n; rec={k:np.zeros((n,N),np.float32) for k in ('g','side','sp','v','A','K','K1','dy','amp','act','cour','hold','rock')}; ms=[]
prev=a.pos.copy(); py=a.yaw.copy()
for i in range(n):
    t=time.thread_time(); w.step(); ms.append(1e3*(time.thread_time()-t))
    vel=(a.pos-prev)*60; prev=a.pos.copy(); h=P.heading(a.yaw,a.pitch); f=(vel*h).sum(1)/a.L; sp=np.linalg.norm(vel,axis=1)/a.L
    r=rec; r['g'][i]=f; r['sp'][i]=sp; r['v'][i]=a.v/a.L; r['A'][i]=a.amp; r['act'][i]=a.active&(sp<30)
    K=a.bends.K if hasattr(a,'bends') else np.stack([a.bend/.357/3]*3,1); r['K'][i]=np.abs(K).max(1); r['K1'][i]=K[:,0]
    d=(a.yaw-py+np.pi)%(2*np.pi)-np.pi; r['dy'][i]=d; py=a.yaw.copy(); r['amp'][i]=a.pamp
    r['cour'][i]=np.degrees(np.arccos(np.clip(f/np.maximum(sp,1e-6),-1,1))); r['hold'][i]=~a.go&~a.steered&(getattr(a,'roam',np.zeros(N))<=0); r['rock'][i]=a.room/a.L
print('finite',np.isfinite(a.pos).all(),'tick ms mean %.2f p50 %.2f p99 %.2f'%(np.mean(ms),*np.percentile(ms,[50,99])),'max yaw/tick %.2f'%np.nanmax(np.abs(np.where(rec['act']>0,rec['dy'],0))),'current cm/s %.1f'%(100*np.linalg.norm(w.water.current)))
print(f"{'':14s} back>.25  >.10  long s | course deg (sp>.5) |  v L/s p10  med  mean | <.3 | sharp/s | K>1  p90 | lead | tailamp p10/50/90 | pamp | hold")
for s in w.cast.species:
    j=slice(w.cast.first[s['id']],w.cast.first[s['id']]+s['count']); m=rec['act'][:,j]>0
    if not m.any(): continue
    q=lambda k:rec[k][:,j][m]; b=(rec['g'][:,j]<-.25)&m
    # longest run back
    run=0; best=0
    for c in b.T:
        if c.any():
            z=np.flatnonzero(np.diff(np.r_[0,c.astype(int),0])); best=max(best,(z[1::2]-z[::2]).max())
    dy=rec['dy'][:,j]; w12=np.array([dy[k:k+n-12] for k in range(1,12)]).sum(0) if n>12 else dy
    k1=rec['K1'][:n-12,j]; mm=(np.abs(k1)>.8)&m[:n-12]; lead=(np.sign(k1[mm])==np.sign(w12[mm])).mean()*100 if mm.any() else np.nan
    # sharp turns: over 45 deg within 0.5 s
    c=np.cumsum(dy,0); T=30; big=np.abs(c[T:]-c[:-T])>np.radians(45); on=(big[1:]&~big[:-1]).sum()/max(1,m.sum()/60)
    mv=q('sp')>.5
    print(f"{s['name']:14s} {100*b[m].mean():6.2f} {100*(q('g')<-.10).mean():6.2f}  {best/60:5.2f} | {np.median(q('cour')[mv]) if mv.any() else np.nan:5.1f} | {np.percentile(q('v'),10):5.2f} {np.median(q('v')):5.2f} {q('v').mean():5.2f} | {100*(q('v')<.3).mean():4.0f} | {on:5.2f} | {100*(q('K')>1).mean():4.0f} {np.percentile(q('K'),90):5.2f} | {lead:4.0f} | {np.percentile(q('A'),10):.2f} {np.median(q('A')):.2f} {np.percentile(q('A'),90):.2f} | {np.median(q('amp')):.2f} | {100*q('hold').mean():3.0f}")
