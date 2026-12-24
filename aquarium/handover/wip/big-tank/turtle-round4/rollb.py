import numpy as np
from budget import *
Q={"shell":slice(0,S),"head":slice(S,S+1),"front L":slice(S+1,S+1+N),"front R":slice(S+1+N,S+1+2*N),"hind":slice(S+1+2*N,S+1+2*N+4)}
def go(turn,hold,secs=40,trimA=None,**rx):
    K=TS._K[3]; keep=K[8]
    if trimA is not None: K[8]=trimA
    p,bo,w,m=TS.alone()
    for k,v in rx.items(): m.rx[int(k[1:])]=v
    w.start(np.array([[0,0,-.45]])); G={k:np.zeros(5) for k in Q}; n=0; st=[]
    for i in range(int(secs/DT)):
        m.speed[:]=.46; m.turn[:]=turn; m.climb[:]=0
        if hold: m.beating[:]=True
        m.sense(w,who,DT); was=p.r.copy(); m.act(DT); own=(p.r-was)/DT; R=w.R[0]
        if i*DT>secs/2:
            F,_,a,s=loads(p,w,own); B=F@R; M=np.cross(p.r,B)
            for k,q in Q.items(): G[k]+=[-M[q][:,2].sum(),-M[q][:,1].sum(),M[q][:,0].sum(),B[q][:,1].sum(),B[q][:,0].sum()]
            n+=1; st.append((np.degrees(np.arcsin(-R[1,0])),np.degrees(-w.xi[0,4]),w.xi[0,:3]@R[:,0],m.now[0],bo.look[0,0],bo.look[0,1],bo.rudder[0],np.degrees(np.arcsin(-R[1,2])),w.righting[0]*R[1,0]))
        w.step(DT,push=m.push())
    K[8]=keep; a=np.mean(st,0); print("turn %.2f hold %d %s trimA %s: leanR %+.1f yawR %+.1f slide %+.2f u %.2f look %+.2f %+.2f rud %+.2f nose %+.1f righting %+.2f"%(turn,hold,rx,trimA,*a))
    for k,g in G.items(): print("   %-8s rolls R %+6.2f  yaws R %+6.2f  noses up %+6.2f Nm | up %+6.2f  right %+6.2f N"%(k,*(g/n)),flush=True)
go(.2,1); go(0.,1); go(.2,1,r20=0.,r26=0.,r27=0.); go(.2,1,trimA=.9); go(.2,1,trimA=-.45)
print("done")
