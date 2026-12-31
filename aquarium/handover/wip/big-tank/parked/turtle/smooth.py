"""How smoothly the turtle wants, turns and strokes: python smooth.py TREE [LIVES] [MINUTES] [SCENE]. Four lives with the scene's rocks to look out for."""
import sys; sys.path.insert(0,sys.argv[1])
import json, numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
from aquarium.tools.bigtank_ahead import Ahead
assert TS.__file__.startswith(sys.argv[1]), TS.__file__
lives=int(sys.argv[2]) if len(sys.argv)>2 else 4; mins=float(sys.argv[3]) if len(sys.argv)>3 else 15
rocks=json.load(open("/tmp/claude-1000/s/509632751876/scratchpad/ledges/big-tank.json"))["tank"]["rocks"]
DT=1/60; tank={"floor":-1.665,"surface":3.35}; h=len(TS.SHELL)+1; S=TS.STRIPS; deg=np.degrees
def d(x): return np.diff(x,axis=0)*60
def top(x,q=(50,99,100)): return " ".join("%7.1f"%v for v in np.percentile(x,q)) if len(x) else "-"
W=[];Q=[];K={}; steady=[]; jump=[]
for seed in range(1,lives+1):
    r=np.random.default_rng([seed,9]); t=TS.SwimTurtle([r.uniform(-9.5,9.5),r.uniform(-.8,1.5),r.uniform(-20,-2)],r.uniform(-np.pi,np.pi),seed=seed); t.room=(-11.75,11.75,-22.5)
    t.ahead=Ahead([t],-1.665,3.35,rocks); w=TS.Water([t],tank); m,b,p=w.reflex,w.body,w.p; n=int(mins*3600); L=np.zeros((n,8)); X=np.zeros((n,3)); F=np.zeros((n,2,6)); B=np.zeros((n,6),bool); H=np.zeros((n,2))
    for i in range(n):
        t.step(DT); w.step(DT); R=w.swim.R[0]; x=w.swim.xi[0,3:]
        L[i]=*t.steering,t.want["turn"],t.want["climb"],t.want["speed"],*b.look[0],b.held[0]
        X[i]=-x[1],x@R[:,0],x@R[:,2]
        for s in (0,1):
            a,z=h+s*S,h+(s+1)*S-1; v=p.r[z]-p.r[a]; F[i,s]=*(v/np.linalg.norm(v)),*p.t[(a+z)//2]
        B[i]=m.beating[0],m.plunge[0],m.breathe[0],m.settle[0],m.calm[0],False
    L,X,F,B=(q[600:] for q in (L,X,F,B)); W.append(L); Q.append(deg(d(X)))
    fa=np.zeros((len(F),2,2)); fa[1:-1,:,0]=deg(np.linalg.norm(F[2:,:,:3]-2*F[1:-1,:,:3]+F[:-2,:,:3],axis=2)*3600); fa[1:-1,:,1]=deg(np.linalg.norm(F[2:,:,3:]-2*F[1:-1,:,3:]+F[:-2,:,3:],axis=2)*3600)
    fa=fa.max(1); near=np.zeros(len(F),bool)
    for c,name in enumerate(("beat","dive strokes","breath","settling","looking about")):
        e=np.diff(B[:,c].astype(int)); 
        for sign,word in ((1,"begins"),(-1,"ends")):
            for k in np.nonzero(e==sign)[0]:
                a,z=max(k-6,0),min(k+90,len(F)); near[a:z]=True
                K.setdefault(name+" "+word,[]).append((*fa[a:z].max(0),*abs(Q[-1][a:z]).max(0)))
    steady.append(fa[~near&(L[:,7]<.02)]); jump.append(fa)
w_=np.concatenate(W); q=np.concatenate(Q); mn=len(w_)/3600
print("wishes (turn rad/s, climb rad, speed m/s): jumps over .05 in a step, a minute")
for k,name in enumerate(("raw turn","raw climb","asked turn","asked climb","asked speed")):
    dd=np.concatenate([np.diff(L[:,k]) for L in W]); aa=np.concatenate([np.diff(L[:,k],2)*3600 for L in W])
    print("  %-12s %5.2f   over .02: %6.2f   hardest acceleration of it 99%% %.2f, most %.2f /s2"%(name,(abs(dd)>.05).sum()/mn,(abs(dd)>.02).sum()/mn,np.percentile(abs(aa),99),abs(aa).max()))
print("body, deg/s2 (50%, 99%, most):  heading",top(abs(q[:,0])),"| pitch",top(abs(q[:,1])),"| roll",top(abs(q[:,2])))
s=np.concatenate(steady); a=np.concatenate(jump)
print("front flipper, deg/s2: steady beat, its line",top(s[:,0]),"| its blade's turn",top(s[:,1]),"| all the time: line",top(a[:,0]),"blade",top(a[:,1]))
for k,v in K.items():
    v=np.array(v); print("  %-22s %4d times   line median %6.0f most %6.0f | blade %6.0f %6.0f | heading %4.0f %4.0f  pitch %4.0f %4.0f  roll %4.0f %4.0f"%(k,len(v),*[g for c in range(5) for g in (np.median(v[:,c]),v[:,c].max())]))
print("done",flush=True)
