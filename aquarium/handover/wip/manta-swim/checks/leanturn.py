import itertools, numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
turns=(.06,.10,.14,.18,.24); rows=[(.98,1.6,0),(.7,1.6,0),(.55,1.0,0),(.4,1.0,0),(.25,1.0,0),(.55,1.0,1),(.4,1.0,1)]
cs=list(itertools.product(rows,turns)); n=len(cs)
p,wg,sw,mo=MS.alone(metres=3.0/(2*M.HALF),cruise=.78,n=n); mo.S["pace"]=.9
for j,((b,by,x),t) in enumerate(cs):
    mo.S["turn_bank"][j]=b; mo.S["lean_by"][j]=by
    if x: mo.S["k_slip"][j]=.6; mo.S["round"][j]=4.0
who=np.arange(n); dt=1/60; N=62*60; H=np.zeros((N,n)); B=H.copy(); SL=H.copy(); U=H.copy(); P=H.copy(); Y=H.copy()
for i in range(N):
    t=i*dt; mo.turn[:]=[c[1] if t>25 else 0 for c in cs]
    mo.sense(sw,who,dt); mo.act(dt); push=np.zeros((len(p.owner),3)); wg.loads(sw,who,dt,push); sw.step(dt,push=push)
    R=sw.R; H[i]=np.arctan2(-R[:,0,2],R[:,2,2]); B[i]=mo.roll; P[i]=mo.pitch; U[i]=mo.S["uq"]; Y[i]=sw.X[:,1]
    SL[i]=np.einsum('ij,ij->i',sw.xi[:,:3],R[:,:,0])
H=np.unwrap(H,axis=0)
a,b=37*60,62*60
print("steady start values: push %.3f trim %.3f"%(mo.S["push"][0],mo.S["trim"][0]))
print("turn_bank by extra | asked: yaw rate, 45 deg after s, bank, slide p95, u, pitch, level change")
for j,((k,by,x),t) in enumerate(cs):
    h=H[25*60:,j]-H[25*60,j]; q=np.flatnonzero(abs(h)>np.pi/4)
    print("%.2f %.1f %d | %.2f: %.3f  %5.1f s  bank %3.0f  slide %.2f  u %.2f pitch %+3.0f dy %+.2f"%(k,by,x,t,(H[b-1,j]-H[a,j])/25,q[0]/60 if len(q) else 99,np.degrees(abs(B[a:b,j]).mean()),np.percentile(abs(SL[a:b,j]),95),U[a:b,j].mean(),np.degrees(P[a:b,j].mean()),Y[-1,j]-Y[a,j]))
