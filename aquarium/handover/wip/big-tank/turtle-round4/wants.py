"""The reflex given plain wants in open water: speed, beats, share held, pitch, lengths a beat, bank, slide."""
import numpy as np, sys
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; who=np.array([0])
def go(speed=.46,turn=0.,climb=0.,secs=70,rx={}):
    p,bo,w,m=TS.alone()
    for k,v in rx.items(): m.rx[k]=v
    w.start(np.array([[0,0,-.3]])); rows=[]
    for i in range(int(secs/DT)):
        t=i*DT; m.speed[:]=speed; m.turn[:]=turn(t) if callable(turn) else turn; m.climb[:]=climb; m.room[:]=1
        m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push())
        R=w.R[0]; m.rates; rows.append((m.u[0],bo.phase[0],np.degrees(m.pitch[0]),np.degrees(m.roll[0]),w.xi[0,:3]@R[:,0],bo.held[0],-w.xi[0,4],m.air[0]*TS.LUNGS*bo.mass[0]*9.81,bo.effort[0].max(),w.X[0,1],bo.look[0,1]))
    a=np.array(rows[len(rows)//3:]); s=len(a)*DT; b=(a[-1,1]-a[0,1]); X=a[:,0].mean()
    return "%.2f m/s %.1f beats/min %.2f L/beat held %.0f%% | nose %+.1f sd %.1f | bank %+.0f slide mean %+.2f max %.2f over .1 %.0f%% | turns %.1f deg/s | air %+.1f N stroke %.2f height %+.2f look %+.2f"%(X,b/s*60,X*s/max(b,1e-9),100*(a[:,5]>.5).mean(),a[:,2].mean(),a[:,2].std(),a[:,3].mean(),a[:,4].mean(),abs(a[:,4]).max(),100*(abs(a[:,4])>.1).mean(),np.degrees(a[:,6].mean()),a[:,7].mean(),a[:,8].mean(),a[-1,9]-a[0,9],a[:,10].mean())
def show(names,rx={},tag=""):
    A={"straight .50":dict(speed=.5),"straight .46":{},"straight .30":dict(speed=.3),"straight .21":dict(speed=.21),"climb .2":dict(climb=.2),"dive .2":dict(climb=-.2),"turn .1":dict(turn=.1),"turn .2":dict(turn=.2),"turn .3":dict(turn=.3),"wander":dict(turn=lambda t:.1*np.sin(t/6),secs=90)}
    print("==",tag,rx,flush=True)
    for k in names or A: print("%-13s"%k,go(**A[k],rx=rx),flush=True)
if __name__=="__main__":
    T4=("climb .2","turn .1","turn .2","turn .3","wander"); i=int(sys.argv[1])
    V=(("base",{}),("keen 3",{23:3.}),("pull 3",{28:3.}),("pull 3 keen 2.5 rudder 1",{28:3.,23:2.5,30:1.}),("across 1.6 pull 3",{20:1.6,28:3.}),("bank 2.4 pull 3",{24:2.4,28:3.}),("roll 1.6 pull 3",{26:1.6,28:3.}),("roll 1.6 pull 5 keen 2.5 rudder 1",{26:1.6,28:5.,23:2.5,30:1.}),("roll 1.6 pull 3 across 1.6 keen 2",{26:1.6,28:3.,20:1.6,23:2.}))
    for tag,rx in V[i::3]: show(T4,rx,tag)
    print("done",flush=True)
