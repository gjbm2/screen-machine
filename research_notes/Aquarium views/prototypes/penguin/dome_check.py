"""Independent check: 3D vector Snell, no shared code. eye at x=-2.75 (TV plane x=0), pane rim plane at x=rec."""
import numpy as np
from scipy.optimize import brentq
N=1.333;TV=2.75;PX=1.65/3840
def fwd(tan,rec,a,s):
    d=np.array([1,tan])/np.hypot(1,tan)
    if s==0: p=np.array([rec,(TV+rec)*tan]); n=np.array([1.,0])
    else:
        R=(a*a+s*s)/(2*s); c=np.array([rec+s-R,0]); o=np.array([-TV,0.])
        A=1;B=2*d@(o-c);C=(o-c)@(o-c)-R*R; t=(-B+np.sqrt(B*B-4*C))/2; p=o+t*d; n=(p-c)/R
    cr=d-(d@n)*n; st=cr/N; w=st+n*np.sqrt(1-st@st); return p,w
def tanof(x,y,rec,a,s):       # x measured from rim plane
    f=lambda t:(lambda p,w:p[1]+w[1]/w[0]*(x+rec-p[0])-y)(*fwd(t,rec,a,s))
    m=a/(TV+rec)*.99999
    return brentq(f,0,m) if f(m)>0 else None
def rep(rec,a,ss,ds):
    for s in ss:
        m=a/(TV+rec)*.995;p,w=fwd(m,rec,a,s);e=np.degrees(np.arctan2(w[1],w[0]))
        p0,w0=fwd(.003,rec,a,s);ve=p0[1]/(w0[1]/w0[0])-(p0[0]-rec)
        cm=[None if (t:=tanof(d,.325,rec,a,s)) is None else round(200*TV*t,1) for d in ds]
        sl=w[1]/w[0]; g=lambda z:3.98-2*(p[1]+sl*(z+rec-p[0]))
        meet=(1.99-p[1])/sl+p[0]-rec
        surf=(1.0-p[1])/sl+p[0]-rec
        print(f"rec {rec} a {a} s {s:.3f}: edge {e:.1f} deg; eye {ve:.2f} m k {ve/(TV+rec):.2f}; 65cm on TV cm {cm} px {[None if c is None else round(c/100/PX) for c in cm]}; gap1.5 {g(1.5):.2f} gap2.5 {g(2.5):.2f} meet {meet:.1f}; surface +1m seen from {surf:.1f}")
print('window.md');rep(.45,.56,(0,.2,.3,.37,.45,.56),(.7,1,1.5,2,3,4,6))
print('engine.md');rep(.4,.42,(0,.105,.21,.42),(1,2,4))
crit=np.degrees(np.arcsin(1/N));print('critical',crit,'tilt at 20deg',90-crit-20)
print('--- what a vertical line through the pane shows; surface 0.8 above centre, floor 0.7 below, far wall 13 m')
def share(rec,a,s,up,dn,far=13):
    n=4000;m=a/(TV+rec)*.9995;ys=np.linspace(1e-5,m,n);S=F=0
    for t in ys:
        p,w=fwd(t,rec,a,s);sl=w[1]/w[0]
        S+= p[1]+sl*(far+rec-p[0])>up; F+= p[1]+sl*(far+rec-p[0])>dn
    return S/n/2,F/n/2
for rec,a in ((.45,.56),(.4,.42),(.45,.65)):
  for s in (0,.25*a,.5*a,.66*a,a):
    for up,dn in ((.8,.7),(1,1)):
        S,F=share(rec,a,s,up,dn); print(f"a {a} bulge {s:.2f} surf+{up} floor-{dn}: surface {S*100:.0f}% floor {F*100:.0f}% wall/midwater {100*(1-S-F):.0f}% of pane height")
print('--- walking closer: growth of content when the pane grows 1.44x (eye E -> E/1.44), a=.65')
def onpane(z,y,E,a,s):
    global TV
    old=TV; TV=E; t=tanof(z,y,0,a,s); TV=old; return t
for E in (3,4,5):
  for s in (0,.3,.5,.65):
    row=[]
    for z in (.5,1,2,3,6,10):
        t1=onpane(z,.15,E,.65,s);t2=onpane(z,.15,E/1.44,.65,s); row.append(None if not(t1 and t2) else round(t2/t1,2))
    print('E',E,'bulge',s,'growth at .5/1/2/3/6/10 m',row)
