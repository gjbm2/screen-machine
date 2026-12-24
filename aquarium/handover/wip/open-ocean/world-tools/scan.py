"""scan.py CONFIGS.json WALL_EACH SEEDS: the scene's school and sharks with some numbers changed, at 30 ticks a second (half the price), the time in each state."""
import sys,json,time,numpy as np,pickle,os,hashlib
from aquarium.service.world import open_ocean_school as M
from aquarium.tools.open_ocean_sharks import Sharks
from aquarium.tools import open_ocean_sharks as SH
WAS=(SH.HUNGRY_S,SH.CONTENT)
import trial
D=os.path.dirname(os.path.abspath(__file__))
sc=json.load(open('aquarium/scene/open-ocean.json')); n=[x for x in sc["species"] if "sardine" in json.dumps(x).lower()][0]["count"]
code=hashlib.sha1(open(M.__file__,'rb').read()).hexdigest()[:6]
def one(c0,seed,wall):
    c=dict(c0); ns=c.pop("sharks",3); hz=c.pop("hz",60); SH.HUNGRY_S,SH.CONTENT=c.pop("hungry",sc["sharks"]["hungry"]),c.pop("content",sc["sharks"]["content"]); row={**sc["school"],"count":n,**c}
    f=f"{D}/scan_{hashlib.sha1((code+json.dumps(row,sort_keys=True)+str((hz,ns,SH.HUNGRY_S,SH.CONTENT))+str(seed)).encode()).hexdigest()[:10]}.pkl"
    if os.path.exists(f): s,k,o,mid,thr,near=pickle.load(open(f,"rb"))
    else:
        s=M.School(row,seed,every=hz//6); k=Sharks(ns,seed+100,2.2,row["water"],depth=tuple(sc["sharks"]["depth"]),seed=seed) if ns else None; o=[];mid=[];thr=[];near=[]
    t0=time.process_time()
    while time.process_time()-t0<wall:
        H=None
        if k:
            for _ in range(60//hz): k.step(1/60,s)
            H=k.hunters()
        s.step(1/hz,H)
        if s.t<25: continue
        if s.tick%(hz//2)==0: o.append(trial.state(s)); mid.append(s.middle); near.append(np.median(s.near/s.L))
        if s.tick%(15*hz)==0: thr.append(trial.through(s.p,s.h,s.L,np.array([-1.0,-.1,1.0])))
    pickle.dump((s,k,o,mid,thr,near),open(f,"wb"))
    a=np.array(o);P=a[:,0];S=np.convolve(a[:,1],np.ones(5)/5,'same');T=abs(S)
    mill=(T>.55)&(P<.45);pol=(P>.65)&(T<.45);loose=(P<.4)&(T<.4)
    runs=[];r=0
    for x in list(T>.5)+[False]:
        if x:r+=1
        else:
            if r>16:runs.append(r//2)
            r=0
    m=np.array(mid); sz=s.report()["size"]
    print(json.dumps(c0),"seed",seed,"min %.1f mill %2.0f pol %2.0f loose %2.0f other %2.0f"%(len(o)/120,100*mill.mean(),100*pol.mean(),100*loose.mean(),100*(1-mill.mean()-pol.mean()-loose.mean())),"drums s",runs,"through %.3f near %.2f"%(np.mean(thr) if thr else -1,np.median(near)),"size",sz,"mid",m.min(0).round(1).tolist(),m.max(0).round(1).tolist(),"rushes",sum(x.rushes for x in k.all) if k else 0,"touched",s.touched)
    print("   T"," ".join("%.0f"%(10*x) for x in T[::12])); print("   P"," ".join("%.0f"%(10*x) for x in P[::12]),flush=True)
for c in json.load(open(sys.argv[1])):
    for sd in sys.argv[3].split(","): one(c,int(sd),float(sys.argv[2]))
