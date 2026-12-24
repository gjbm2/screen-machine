"""In a life: when it cruises and asks for little turn, what do its strokes go on?"""
import numpy as np, sys
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; rows=[]; V=[((.18,.20),1.6),((.18,.20),1.0),((.18,.20),.6),((.12,.15),1.0)][int(sys.argv[1])]; TS.SwimTurtle.SLOPES=V[0]; print(V)
for seed in (1,2,3):
    r=np.random.default_rng([seed,9]); t=TS.SwimTurtle([r.uniform(-8,8),r.uniform(-.8,1.5),r.uniform(-13,-2)],r.uniform(-np.pi,np.pi),seed=seed); w=TS.Water([t],{"floor":t.floor,"surface":t.surface}); m=w.reflex; m.rx[31]=V[1]; b=w.body
    for i in range(int(700/DT)):
        t.step(DT); w.step(DT); R=w.swim.R[0]
        if t.do=="cruise": rows.append((seed,i,m.speed[0],m.now[0],m.turn[0],m.climb[0],m.path[0],m.room[0],b.held[0],b.effort[0].max(),b.effort[0].min(),b.phase[0],np.degrees(np.arcsin(-R[1,0])),b.look[0,0],b.look[0,1],b.rudder[0],-w.swim.xi[0,4],m.hz[0],t.pos[1]))
a=np.array(rows); np.save("/tmp/claude-1000/s/509632751876/scratchpad/turtle/why.npy",a)
ph=np.diff(a[:,11],prepend=a[0,11])%1; ph[(np.diff(a[:,1],prepend=a[0,1])!=1)]=0
def show(tag,on): print("%-26s %5.1f min want %.2f u %.2f L/b %.2f held %.0f%% beats/min %.1f lean|%.0f| look|%.2f %.2f| rud|%.2f| room %.2f eff %.2f"%(tag,on.sum()*DT/60,a[on,2].mean(),a[on,3].mean(),a[on,3].sum()*DT/max(ph[on].sum(),1e-9),100*(a[on,8]>.5).mean(),ph[on].sum()/(on.sum()*DT)*60,np.abs(a[on,12]).mean(),np.abs(a[on,13]).mean(),np.abs(a[on,14]).mean(),np.abs(a[on,15]).mean(),a[on,7].mean(),a[on,9].mean()),flush=True)
q=np.abs(a[:,4]); c=np.abs(a[:,5])
for lo,hi in ((0,.03),(.03,.06),(.06,.1),(.1,.15),(.15,.2),(.2,.4)): show("turn asked %.2f-%.2f"%(lo,hi),(q>=lo)&(q<hi))
for lo,hi in ((0,.05),(.05,.12),(.12,.2),(.2,.3)): show("climb |%.2f-%.2f| turn<.06"%(lo,hi),(c>=lo)&(c<hi)&(q<.06))
show("room<1, turn<.06",(a[:,7]<.99)&(q<.06)); show("room 1, turn<.06",(a[:,7]>=.99)&(q<.06)); show("up, turn<.06",(a[:,5]>.1)&(q<.06)); show("down, turn<.06",(a[:,5]<-.1)&(q<.06)); print("done")
