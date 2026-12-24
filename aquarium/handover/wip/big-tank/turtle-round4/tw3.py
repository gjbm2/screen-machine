import numpy as np, sys
from budget import *
K=TS._K[3]; L_=slice(S+1,S+1+N)
def go(turn,hold,secs=36,right=1.,rx={}):
    p,bo,w,m=TS.alone(); w.righting*=right
    for k,v in rx.items(): m.rx[k]=v
    up=0.
    w.start(np.array([[0,0,-.45]])); st=[]
    for i in range(int(secs/DT)):
        m.speed[:]=.46; m.turn[:]=turn; m.climb[:]=0
        if hold: m.beating[:]=True
        m.sense(w,who,DT); was=p.r.copy(); m.act(DT); own=(p.r-was)/DT; R=w.R[0]
        if i*DT>secs/3:
            if i%3==0: F=loads(p,w,own)[0]; up=(F[L_]@R)[:,1].sum()
            st.append((m.now[0],bo.phase[0],np.degrees(np.arcsin(-R[1,2])),np.degrees(np.arcsin(-R[1,0])),np.degrees(-w.xi[0,4]),w.xi[0,:3]@R[:,0],up))
        w.step(DT,push=m.push())
    a=np.array(st); d=(len(a)*DT); b=max(a[-1,1]-a[0,1],1e-9)
    return "u %.2f %4.1f/min %.2f L/b nose %+.1f sd %.1f lean %+5.1f yaw %+4.1f side %+.2f flipperL up %+.1f"%(a[:,0].mean(),60*b/d,a[:,0].mean()*d/b,a[:,2].mean(),a[:,2].std(),a[:,3].mean(),a[:,4].mean(),a[:,5].mean(),a[:,6].mean())
def show(tag,**k): print("%-34s"%tag,"| beating:",go(0.,1,**k),"\n%35s| turn .2:"%"",go(.2,0,**k),"\n%35s| turn .1:"%"",go(.1,0,**k),flush=True)
i=int(sys.argv[1]); TOP=(44,52,60)[i]
if __name__=="__main__":
    for low in (-14,-22,-30):
        K[16],K[17]=TOP,TOP-low; show("top %d low %d"%(TOP,low),rx={26:.8})
    K[16],K[17]=TOP,TOP+22; show("top %d low -22 metacentre x.4"%TOP,right=.4,rx={26:.8}); K[8]=.7; show("top %d low -22 mc x.4 trimA .7"%TOP,right=.4,rx={26:.8})
    print("done")
