"""life.py SEEDS SECONDS_EACH [tag]: the scene's own world lived on from job to job (kept beside this file); states, what each TV sees, a tape of a drum and of a rush."""
import sys,json,time,os,pickle,hashlib,numpy as np
from collections import deque
from aquarium.service.world import open_ocean as O, open_ocean_school as M
from aquarium.service import panes as PN
from aquarium.tools import encounters as E, open_ocean_sharks as SH
import trial
D=os.path.dirname(os.path.abspath(__file__))
mark=hashlib.sha1(b"".join(open(f,'rb').read() for f in (O.__file__,M.__file__,SH.__file__,'aquarium/scene/open-ocean.json'))).hexdigest()[:8]
EY={"%g/%g/%g"%e:PN.panes(scale=1.0,eye_back=e[0],eye_drop=e[1],strength=e[2]) for e in ((1.1,.3,.2),(1.1,.3,.12),(1.1,.3,0.))}
def frame(w):
    s=w.school; q={k:getattr(s,k).astype(np.float32).copy() for k in ("p","h","roll","phase","bend","amp","place")}
    q["X"]=np.array([a.pos for a in w.sharks.all]); q["A"]=np.array([a.A for a in w.sharks.all]); q["beat"]=np.array([(a.phase,a.amp,a.bend) for a in w.sharks.all]); return q
def save(w,buf,name):
    np.savez(f"{D}/{name}.npz",L=w.school.L,fps=10,surface=2.2,**{k:np.asarray([b[k] for b in buf],np.float32) for k in buf[0]})
for seed in map(int,sys.argv[1].split(",")):
    f=f"{D}/kept_{mark}_{seed}.pkl"; t0=time.process_time()
    if os.path.exists(f): w,R=pickle.load(open(f,"rb"))
    else:
        w=O.World(None,seed); R={"st":[],"see":{k:[] for k in EY},"thr":[],"near":[],"mid":[],"tapes":{}}
        while w.t<40: w.step()
    s=w.school; ms=[]; buf=deque(maxlen=90); want=None; k=0
    while time.process_time()-t0<float(sys.argv[2]):
        a=time.thread_time(); w.step(); ms.append(time.thread_time()-a); k+=1
        if k%6==0:
            buf.append(frame(w))
            if want and len(buf)==90 and w.t>=want[1]: save(w,buf,want[0]); R["tapes"][want[0]]=w.t; want=None
        if k%30==0:
            R["st"].append(trial.state(s)); R["mid"].append(np.median(s.p,0)); R["near"].append(np.median(s.near/s.L))
            T=np.mean([abs(x[1]) for x in R["st"][-20:]])
            if not want:
                if T>.6 and "drum" not in " ".join(R["tapes"]): want=(f"drum_{mark}_{seed}",w.t+5)
                elif any(a.rush for a in w.sharks.all) and sum("rush" in x for x in R["tapes"])<3: want=(f"rush_{mark}_{seed}_{int(w.t)}",w.t+6.5)
            for e,P in EY.items(): R["see"][e].append([E.picture(s.p[::8].astype(float),.5*s.L[::8],P[q])[0].mean() for q in ("south-screen","north-screen")])
        if k%900==0: R["thr"].append([trial.through(s.p,s.h,s.L,np.array(EY["1.1/0.3/0.2"][q]["eye"])) for q in ("south-screen","north-screen")])
    pickle.dump((w,R),open(f,"wb"))
    o=np.array(R["st"]);P,T=o[:,0],np.abs(o[:,1]); mill=(T>.6)&(P<.4);pol=(P>.65)&(T<.4);loose=(P<.4)&(T<.4)
    g=lambda m:"%2.0f%%"%(100*m.mean()); mid=np.array(R["mid"])
    print(mark,"seed",seed,"min %.1f"%(len(o)/120),"mill",g(mill),"pol",g(pol),"loose",g(loose),"through %s"%np.mean(R["thr"],0).round(3),"near %.2f"%np.median(R["near"]),"mid 5/95",np.percentile(mid,5,0).round(1),np.percentile(mid,95,0).round(1),dict(w.counts),dict(w.touches),"ms p20 %.1f p50 %.1f"%(1e3*np.percentile(ms,20),1e3*np.median(ms)),list(R["tapes"]))
    for e in EY:
        q=np.array(R["see"][e]); print("   eye",e,"without S %.2f N %.2f both %.2f | share S %.2f N %.2f"%((q[:,0]<.1).mean(),(q[:,1]<.1).mean(),((q<.1).all(1)).mean(),*np.median(q,0)))
    print("   T/5s"," ".join("%.0f"%(10*x) for x in T[::10])); print("   P/5s"," ".join("%.0f"%(10*x) for x in P[::10]),flush=True)
