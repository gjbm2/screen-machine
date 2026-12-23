"""A 5.6 m wooden displacement boat. Its own axes: s forward, r to the right, z up, metres; 0 is the middle, on the waterline."""
import numpy as np
from numba import njit
F=dict(fastmath=True,cache=True)
@njit(**F)
def halfbeam(s):
    u=(s+2.8)/5.6
    if u<0 or u>=1: return 0.0
    if u<0.42: return 0.93*(1-0.36*((0.42-u)/0.42)**2)
    return 0.93*(1-((u-0.42)/0.58)**2.1)
@njit(**F)
def draught(s):
    u=(s+2.8)/5.6
    if u<0 or u>=1: return 0.0
    if u<0.45: return 0.09+0.25*(1-((0.45-u)/0.45)**2)
    return 0.34*(1-((u-0.45)/0.55)**3)**0.6
@njit(**F)
def bottom(s,r):
    """How far the hull's skin lies under the waterline, 0 outside it."""
    b=halfbeam(s)
    if b<=1e-3: return 0.0
    q=abs(r)/b
    if q>=1: return 0.0
    return draught(s)*(1-q**2.3)**0.62
_s=np.linspace(-2.8,2.8,449);_r=np.linspace(0,0.95,96)
def _tab():
    t=np.zeros((449,96),np.float32);b=np.zeros(449,np.float32)
    for i in range(449):
        b[i]=halfbeam(min(_s[i],2.799))
        for j in range(96): t[i,j]=bottom(min(_s[i],2.799),_r[j])
    return t,b
TAB,BEAM=_tab()
@njit(**F)
def fast(s,r):
    u=(s+2.8)*80; v=abs(r)*100
    if u<0 or u>=448 or v>=95: return 0.0
    i=int(u);j=int(v);f=u-i;g=v-j
    return (TAB[i,j]*(1-g)+TAB[i,j+1]*g)*(1-f)+(TAB[i+1,j]*(1-g)+TAB[i+1,j+1]*g)*f
@njit(**F)
def solid(s,r,z,prop):
    """What is there: 0 water, 1 skin, 2 keel, 3 rudder, 4 propeller."""
    if z>0.5 or z<-0.72 or s<-3.2 or s>2.85 or abs(r)>0.98: return 0
    if s>-2.8 and s<2.8:
        if z<=0:
            d=fast(s,r)
            if d>0 and z>-d: return 1
        else:
            if abs(r)<BEAM[int((s+2.8)*80)]*(1+0.12*z): return 1
        if abs(r)<0.045 and s<2.3:
            k=0.30+0.30*(2.3-s)/4.85
            if s>-2.52 and z>-k: return 2
            if s<=-2.52 and z>-0.62 and z<-0.575: return 2
            if s<=-2.52 and z>-0.15-0.9*max(0.0,s+2.62): return 2
            if s<=-2.52 and s>-2.60 and z<-0.50 and z>-0.62: return 2
            if s<-2.755 and z>-0.62: return 2
    if s<=-2.80 and s>-3.14+0.10*(z+0.6) and abs(r)<0.022 and z>-0.58 and z<0.3: return 3
    if s<-2.62 and s>-2.74:
        a=r; b=z+0.37; q=np.sqrt(a*a+b*b)
        if q<0.045: return 4
        if q<0.19:
            t=np.arctan2(b,a)*3-prop*3; w=abs(((t+np.pi)%(2*np.pi))-np.pi)
            if w<1.25 and abs((s+2.68)-0.045*np.sin(t))<0.02: return 4
    return 0
@njit(**F)
def bottoms(s,r):
    o=np.zeros(s.shape)
    for i in range(s.shape[0]):
        for j in range(s.shape[1]): o[i,j]=bottom(s[i,j],r[i,j])
    return o
