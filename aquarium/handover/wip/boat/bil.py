import numpy as np
from numba import njit,prange
F=dict(fastmath=True,cache=True)
@njit(**F)
def bil(m,u,v):
    n=m.shape[0]; o=np.empty((u.size,m.shape[2]),np.float32)
    for i in range(u.size):
        a=int(u[i]);b=int(v[i]);fx=u[i]-a;fy=v[i]-b;a%=n;b%=n;a1=(a+1)%n;b1=(b+1)%n
        for c in range(m.shape[2]): o[i,c]=(m[b,a,c]*(1-fx)+m[b,a1,c]*fx)*(1-fy)+(m[b1,a,c]*(1-fx)+m[b1,a1,c]*fx)*fy
    return o
