import numpy as np, sys
W=lambda v: np.interp(v,(0,.5,1),(1,7,11))
def wander(c,base,a=(.42,.26,.20,.12),r=(1,.618,1.759,.387),ph=(.7,2.9,4.4,1.8)):
    x=sum(A*np.sin(2*np.pi*(c/(base*R)%1.0)+p) for A,R,p in zip(a,r,ph)); return np.clip(.3+.3*x+.5*x**3,0,1)
t=1.8e9+10*np.arange(2000000)
for base in (2400,14400,21600,28800):
    v=wander(t,base); w=W(v)
    d=lambda n: np.abs(w[n:]-w[:-n])
    print(base,"wind mean %.1f sd %.1f 5-95%% %.1f..%.1f"%(w.mean(),w.std(),*np.percentile(w,[5,95])),"change m/s, typical/95%%: 1min %.2f/%.2f 10min %.2f/%.2f 30min %.1f/%.1f 1h %.1f/%.1f 3h %.1f/%.1f"%tuple(x for n in (6,60,180,360,1080) for x in (np.median(d(n)),np.percentile(d(n),95))), "max level 10 s %.4f"%np.abs(np.diff(v)).max(), "calm<1.5 %.3f >8.5 %.3f 2-7 %.2f"%((w<1.5).mean(),(w>8.5).mean(),((w>2)&(w<7)).mean()))
