"""Free water, five minutes of a wandering wish with harder turns in it: slide, how well it turns as asked, speed, height lost. rx: 5 STEER, 6 SLIP, 20 LEAD, 21 PULL, 23 KEEN."""
import numpy as np, itertools
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; who=np.array([0]); n=int(300/DT); r=np.random.default_rng(4); W=np.zeros(n); a=b=hard=0.
for i in range(n):
    a+=-a*DT/13+.1*np.sqrt(2*DT/13)*r.standard_normal()
    if i%1500==0: hard=r.choice([-.3,.3])
    if i%1500==400: hard=0.
    b+=((hard or a)-b)*DT/.5; W[i]=b
print("lead pull keen slip steer | slide>.10 max mean | turn error rms | speed | climb rate mean, bank max | nose rms | straight on: slide>.10")
for lead,pull,keen,slip,steer in itertools.product((2.2,),(2,3),(.3,.7,1.2),(.4,.8,1.3,2.0),(1.27,)):
    p,bo,w,m=TS.alone(); m.rx[[20,21,23,6,5]]=lead,pull,keen,slip,steer; L=np.zeros((n,6))
    for i in range(n):
        m.turn[:]=W[i]; m.climb[:]=min(max(-.3*w.X[0,1],-.26),.26); m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push())
        R=w.R[0]; v=w.xi[0,:3]; L[i]=-w.xi[0,4],m.u[0],v@R[:,0],m.roll[0],m.pitch[0],w.X[0,1]
    L,q=L[600:],W[600:]; s=np.abs(L[:,2])
    print("%.1f %.1f %.1f %.1f %.2f | %4.0f%% %.2f %.3f | %.3f | %.2f | y %.2f..%.2f bank %.0f | %.1f | %.0f%%"%(lead,pull,keen,slip,steer,100*(s>.1).mean(),s.max(),s.mean(),np.sqrt(((L[:,0]-q)**2).mean()),L[:,1].mean(),L[:,5].min(),L[:,5].max(),np.degrees(np.abs(L[:,3]).max()),np.degrees(L[:,4].std()),100*(s[np.abs(q)<.06]>.1).mean()),flush=True)
