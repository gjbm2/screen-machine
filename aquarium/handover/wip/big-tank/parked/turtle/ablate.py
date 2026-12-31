import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; who=np.arange(1)
def start(rx):
    p,b,w,m=TS.alone(); g=[]
    for k,v in rx.items(): m.rx[k]=v
    m.speed[:]=TS.SwimTurtle.CRUISE
    for i in range(int(9/DT)): m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push()); g.append(np.degrees(np.arcsin(-w.R[0][1,2])))
    return min(g),max(g),m.u[0]
def turn(rx,smooth=False):
    p,b,w,m=TS.alone(); g=[]; a=np.zeros(2)
    for k,v in rx.items(): m.rx[k]=v
    m.speed[:]=TS.SwimTurtle.CRUISE
    for i in range(int(49/DT)):
        m.turn[:]=np.radians(35) if 25<=i*DT<37 else 0
        m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push()); g.append((np.degrees(-w.xi[0,4]),*b.look[0]))
    g=np.array(g); return g[int(30/DT):int(37/DT),0].mean(),g[-240:,0].mean(),m.u[0],np.percentile(abs(np.diff(g[1500:2220,1:],2,axis=0))*3600,99)
for n,rx in (("as is",{}),("look .20",{41:.20}),("look .15",{41:.15}),("look .10",{41:.10}),("swing .15",{40:.15}),("rate .3",{39:.3}),("rate .3 look .15",{39:.3,41:.15}),("all quick",{39:.2,40:.1,41:.1}),("still .998",{42:.998}),("look .15 swing .15",{41:.15,40:.15})):
    print("%-20s start: nose %.2f..%+.2f, %.2f m/s | turn %.2f after %+.2f %.2f m/s | look's hardest %.1f rad/s2"%(n,*start(rx),*turn(rx)),flush=True)
