"""Rays against the boat's mesh: a plain bounding-box tree in numba. Baked light: what each vertex sees of the water, the reef and the ceiling."""
import numpy as np, os
from numba import njit
F=dict(fastmath=True,cache=True)
def _split(lo,hi,c,order,a,b,q):
    """Where to cut: the least area times triangles over sixteen cuts on each axis."""
    best=(np.inf,0,0.0); n=len(q)
    for ax in range(3):
        l,h=c[:,ax].min(),c[:,ax].max()
        if h-l<1e-9: continue
        k=np.minimum((16*(c[:,ax]-l)/(h-l)).astype(int),15); L=np.full((16,3),1e9);H=np.full((16,3),-1e9); np.minimum.at(L,k,lo);np.maximum.at(H,k,hi); N=np.bincount(k,minlength=16)
        area=lambda L,H:(lambda e:e[:,0]*e[:,1]+e[:,1]*e[:,2]+e[:,2]*e[:,0])(np.maximum(H-L,0)); al=area(np.minimum.accumulate(L),np.maximum.accumulate(H));ar=area(np.minimum.accumulate(L[::-1])[::-1],np.maximum.accumulate(H[::-1])[::-1]); nl=np.cumsum(N); cost=al[:-1]*nl[:-1]+ar[1:]*(n-nl[:-1]); cost[(nl[:-1]==0)|(nl[:-1]==n)]=np.inf; i=int(np.argmin(cost))
        if cost[i]<best[0]: best=(cost[i],ax,l+(i+1)*(h-l)/16)
    if best[0]==np.inf: return n//2
    left=np.minimum((16*(c[:,best[1]]-c[:,best[1]].min())/(np.ptp(c[:,best[1]]))).astype(int),15)<round((best[2]-c[:,best[1]].min())/np.ptp(c[:,best[1]])*16); order[a:b]=np.r_[q[left],q[~left]]; return int(left.sum())
def build(V,Fc,leaf=3):
    T=V[Fc]; lo=T.min(1);hi=T.max(1);c=(lo+hi)/2; order=np.arange(len(Fc)); nodes=[]; stack=[(0,len(Fc),-1,0)]
    while stack:
        a,b,par,side=stack.pop(); q=order[a:b]; i=len(nodes); nodes.append([*lo[q].min(0),*hi[q].max(0),a,b,-1])
        if par>=0 and side: nodes[par][8]=i
        if b-a>leaf:
            e=c[q].max(0)-c[q].min(0); m=_split(lo[q],hi[q],c[q],order,a,b,q); nodes[i][7]=-1
            stack.append((a+m,b,i,1)); stack.append((a,a+m,i,0))
    N=np.array(nodes); t=T[order]; return N[:,:6].astype(np.float32),N[:,6:].astype(np.int32),np.concatenate([t[:,0],t[:,1]-t[:,0],t[:,2]-t[:,0]],1).astype(np.float32),order.astype(np.int32)
# node i: left child i+1, right child I[i,2]; leaf when I[i,1] >= 0
@njit(**F)
def hit(N,I,T,ox,oy,oz,dx,dy,dz,tmax,anyhit,st):
    """Nearest triangle: t, number in the tree's own order (-1 none), u, v."""
    ix=1/dx if abs(dx)>1e-9 else 1e9; iy=1/dy if abs(dy)>1e-9 else 1e9; iz=1/dz if abs(dz)>1e-9 else 1e9
    n=1; st[0]=0; best=tmax; k=-1; bu=0.0;bv=0.0
    while n:
        n-=1; i=st[n]
        a=(N[i,0]-ox)*ix;b=(N[i,3]-ox)*ix; t0=min(a,b);t1=max(a,b); a=(N[i,1]-oy)*iy;b=(N[i,4]-oy)*iy; t0=max(t0,min(a,b));t1=min(t1,max(a,b)); a=(N[i,2]-oz)*iz;b=(N[i,5]-oz)*iz; t0=max(t0,min(a,b));t1=min(t1,max(a,b))
        if t1<max(t0,0.0) or t0>best: continue
        if I[i,1]<0: st[n]=I[i,2]; st[n+1]=i+1; n+=2; continue
        for q in range(I[i,0],I[i,1]):
            ax,ay,az,ex,ey,ez,fx,fy,fz=T[q]; px=dy*fz-dz*fy;py=dz*fx-dx*fz;pz=dx*fy-dy*fx; d=ex*px+ey*py+ez*pz
            if abs(d)<1e-12: continue
            d=1/d; sx=ox-ax;sy=oy-ay;sz=oz-az; u=(sx*px+sy*py+sz*pz)*d
            if u<0 or u>1: continue
            qx=sy*ez-sz*ey;qy=sz*ex-sx*ez;qz=sx*ey-sy*ex; v=(dx*qx+dy*qy+dz*qz)*d
            if v<0 or u+v>1: continue
            t=(fx*qx+fy*qy+fz*qz)*d
            if t>1e-5 and t<best:
                best=t;k=q;bu=u;bv=v
                if anyhit: return best,k,bu,bv
    return best,k,bu,bv
SIG=(0.300,0.150,0.130)
@njit(**F)
def sst(a,b,x):
    t=min(max((x-a)/(b-a),0.0),1.0); return t*t*(3-2*t)
@njit(**F)
def around(dz,z,o):
    """Light that comes along direction dz (its height part) to a point z below (z<0) the surface: the reef and sand under it, the water, the ceiling. As surface.hlsl and aq.hlsl have them."""
    VT=(0.0265,0.303,0.493);VM=(0.0133,0.0787,0.217);VL=(0.0071,0.0424,0.129); a=sst(-0.12,0.12,dz);b=sst(0.08,0.50,dz)
    for k in range(3):
        v=VL[k]+(VM[k]-VL[k])*a; v+=(VT[k]-v)*b
        if dz<-0.03:
            far=(3.1+z)/-dz; T=np.exp(-SIG[k]*far); reef=(0.30,0.28,0.225)[k]; v=v+(reef*0.9-v)*T     # under the boat's place: open sand between low rock
        elif dz>0.03:
            far=min(-z/dz,30.0); T=np.exp(-SIG[k]*far); w=sst(0.60,0.72,dz); down=sst(0.02,0.62,dz); m=(VM[k]*1.25*(2.5-2.3*np.sqrt(down)))
            m=m+(0.25*(0.30,0.28,0.225)[k])*down; sky=(0.62,0.85,1.0)[k]*1.7*1.1; v=v+((m+(sky-m)*w)-v)*T
        o[k]=v
@njit(**F)
def bake(P,Nn,N,I,T,n,off):
    """Mean of what comes in over each vertex's half of the world, weighed by the cosine; the hull stops it."""
    E=np.zeros((len(P),3),np.float32); o=np.empty(3); st=np.empty(96,np.int32); ga=2.399963
    for i in range(len(P)):
        nx,ny,nz=Nn[i]; l=np.sqrt(nx*nx+ny*ny+nz*nz)+1e-9; nx/=l;ny/=l;nz/=l
        ux,uy,uz=(0.0,nz,-ny) if abs(nx)<0.9 else (-nz,0.0,nx); l=np.sqrt(ux*ux+uy*uy+uz*uz); ux/=l;uy/=l;uz/=l; wx=ny*uz-nz*uy;wy=nz*ux-nx*uz;wz=nx*uy-ny*ux
        rot=(i*0.7548)%6.283; px,py,pz=P[i,0]+nx*off,P[i,1]+ny*off,P[i,2]+nz*off
        for q in range(n):
            r=np.sqrt((q+0.5)/n); f=q*ga+rot; a=r*np.cos(f);b=r*np.sin(f);c=np.sqrt(1-r*r); dx=ux*a+wx*b+nx*c;dy=uy*a+wy*b+ny*c;dz=uz*a+wz*b+nz*c
            tm=30.0
            if dz>0: tm=min(30.0,max((0.02-pz)/dz,0.0))
            if tm>0.004:
                t,k,u,v=hit(N,I,T,px,py,pz,dx,dy,dz,tm,True,st)
                if k>=0: 
                    for m in range(3): E[i,m]+=0.05*(0.03,0.10,0.2)[m]
                    continue
            around(dz,min(pz,-0.02),o)
            for m in range(3): E[i,m]+=o[m]
    return E/n
def load(name='boat.npz'):
    z=np.load(name); out={}
    for q in 'hp':
        V,Fc,Nv,uv,mat,sw=[z[q+'_'+k] for k in ('v','f','n','uv','mat','sway')]; out[q]=(V.astype(float),Fc.astype(np.int64),Nv.astype(np.float32),uv.astype(np.float32),mat.astype(np.int64),sw.astype(np.float32))
    return out
AX=(-2.68,0.0,-0.37)           # the propeller's place
def scene(size=2):
    """Everything the renderer needs, as one tuple. size: how many times the texture is made smaller first."""
    m=load(); c=np.load('boat_tex.npz')['c']; H,W=c.shape[:2]; c=c[:H//size*size,:W//size*size].reshape(H//size,size,W//size,size,3).mean((1,3)).astype(np.float32); out=[]
    for q in 'hp':
        V,Fc,Nv,uv,mat,sw=m[q]; N,I,T,o=build(V,Fc); f=Fc[o]
        E=None
        cache='bake_%s.npy'%q
        if os.path.exists(cache) and os.path.getmtime(cache)>os.path.getmtime('boat.npz'): E=np.load(cache)
        if E is None:
            solidf=Fc if q=='h' else m['h'][1]; Vb=V if q=='h' else m['h'][0]; mb=mat if q=='h' else m['h'][4]; Fb=solidf[mb[solidf[:,0]]!=5]; bN,bI,bT,_=build(Vb,Fb)
            P=V if q=='h' else V+AX; E=bake(P,Nv,bN,bI,bT,192,0.004); np.save(cache,E)
        out+=[N,I,T,np.concatenate([Nv[f].reshape(-1,9),uv[f].reshape(-1,6),E[f].reshape(-1,9)],1).astype(np.float32),mat[f[:,0]].astype(np.int32)]
    return tuple(out)+(c,)
if __name__=='__main__':
    # dry look: no water between, plain light
    import sys; from PIL import Image
    M=scene(1); N,I,T,A,mt,pN,pI,pT,pA,pm,tex=M
    @njit(**F)
    def look(W,H,eye,at_,fov,M_N,M_I,M_T,A,pN,pI,pT,pA,tex,flat):
        st=np.empty(96,np.int32); img=np.zeros((H,W,3)); f=at_-eye;f=f/np.sqrt((f*f).sum()); r=np.array((f[1],-f[0],0.0));r/=np.sqrt((r*r).sum()); u=np.cross(r,f); k=np.tan(fov/2)
        for y in range(H):
            for x in range(W):
                for s in range(4):
                    a=(2*(x+(s%2)*.5+.25)/W-1)*k;b=(1-2*(y+(s//2)*.5+.25)/H)*k*H/W; d=f+r*a+u*b; d=d/np.sqrt((d*d).sum()); t,q,uu,vv=hit(M_N,M_I,M_T,eye[0],eye[1],eye[2],d[0],d[1],d[2],50.,False,st); B=A
                    t2,q2,u2,v2=hit(pN,pI,pT,eye[0]+2.68,eye[1],eye[2]+.37,d[0],d[1],d[2],t,False,st)
                    if q2>=0: q=q2;uu=u2;vv=v2;B=pA
                    if q<0:
                        for c in range(3): img[y,x,c]+=(.10,.28,.42)[c]/4
                        continue
                    w=1-uu-vv; p=B[q]; U=p[9]*w+p[11]*uu+p[13]*vv;V=p[10]*w+p[12]*uu+p[14]*vv; n=np.array((p[0]*w+p[3]*uu+p[6]*vv,p[1]*w+p[4]*uu+p[7]*vv,p[2]*w+p[5]*uu+p[8]*vv)); n/=np.sqrt((n*n).sum())+1e-9; c=tex[min(int(V*tex.shape[0]),tex.shape[0]-1),min(int(U*tex.shape[1]),tex.shape[1]-1)]
                    if flat: l=0.5+0.5*max(-(n*d).sum(),0)+0.5*n[2]
                    for j in range(3): img[y,x,j]+=c[j]*((2.0*l) if flat else 6*(p[15+j]*w+p[18+j]*uu+p[21+j]*vv))/4
        return img
    def shot(name,eye,at_,fov,W=1600,H=600,flat=True):
        c=look(W,H,np.array(eye,float),np.array(at_,float),np.radians(fov),N,I,T,A,pN,pI,pT,pA,tex,flat); c=np.clip(c,0,1); Image.fromarray(np.uint8(np.where(c<.0031308,12.92*c,1.055*c**(1/2.4)-.055)*255)).save(name)
    shot('../d1.png',(-0.2,10,-1.6),(-0.1,0,-.1),36); shot('../d2.png',(-5.2,2.2,-1.0),(-2.2,0,-.25),36); shot('../d3.png',(-0.2,10,-1.6),(-.1,0,-.1),36,flat=False)
