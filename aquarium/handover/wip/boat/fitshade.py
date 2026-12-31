import sys; sys.path.insert(0,'.')
import numpy as np
from draw import shade_table
from scipy.optimize import least_squares
O=shade_table(); S,R,Z=np.meshgrid(np.arange(41)/4-5,np.arange(17)/4,np.arange(20)/5,indexing='ij')
m=Z>0.25; s,r,z,o=S[m],R[m],Z[m],O[m]
sg=lambda x:0.5*(1+np.tanh(x))
def f(p,s=s,r=r,z=z):
    # half the light is the sun straight down, a box that softens slowly; half the sky's window, a box that softens fast
    q=0
    for a,b,c,d,L,B in (p[:6],p[6:12]):
        wl=0.05+b*z; q=q+a*sg((L-np.abs(s+0.15))/wl)*sg((B-r)/(0.05+c*z))/(1+d*z*z)
    return q
r_=least_squares(lambda p:f(p)-o,[0.5,0.12,0.12,0.02,2.5,0.75,0.5,0.6,0.6,0.5,2.5,0.75])
e=f(r_.x)-o; print(np.round(r_.x,3),'rms',e.std(),'max',abs(e).max(),'table max',o.max())
for zz in (2,5,10,17): print(zz/5,[round(float(O[20,j,zz]),3) for j in (0,2,4,8,12)],[round(float(f(r_.x,0*R[0,j,zz],R[0,j,zz],zz/5)),3) for j in (0,2,4,8,12)])
