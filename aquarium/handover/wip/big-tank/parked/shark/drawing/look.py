"""look.py: the shape alone, side on (tail left), from the front quarter and from above, plain lit; with the traced photograph's grid on request."""
import sys, numpy as np, numba as nb
from PIL import Image
from aquarium.tools import bigtank_shark as S
@nb.njit
def raster(P,F,N,C,W,H,img,zb,L):
    for f in range(len(F)):
        a,b,c=P[F[f,0]],P[F[f,1]],P[F[f,2]]
        x0=max(int(min(a[0],b[0],c[0])),0); x1=min(int(max(a[0],b[0],c[0]))+1,W-1); y0=max(int(min(a[1],b[1],c[1])),0); y1=min(int(max(a[1],b[1],c[1]))+1,H-1)
        d=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(d)<1e-12: continue
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                u=((x-a[0])*(c[1]-a[1])-(y-a[1])*(c[0]-a[0]))/d; v=((b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0]))/d
                if u<0 or v<0 or u+v>1: continue
                z=a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])
                if z>zb[y,x]:
                    zb[y,x]=z; l=0.
                    n=N[F[f,0]]*(1-u-v)+N[F[f,1]]*u+N[F[f,2]]*v
                    m=np.sqrt((n*n).sum())+1e-12; l=abs(n[2])/m*.35+max((n*L).sum()/m,0)*.75+.18
                    for q in range(3): img[y,x,q]=(C[F[f,0],q]*(1-u-v)+C[F[f,1],q]*u+C[F[f,2],q]*v)*l
def draw(m,yaw,pitch,W,H,box,Q=None,roll=0):
    P=(m['points'] if Q is None else Q).astype(float); F=m['faces']; C=np.where((m['skin']>=0)[:,None],.42,m['colours']).astype(float).copy()
    under=(m['skin']==1); C[under]=.62
    cy,sy,cp,sp=np.cos(yaw),np.sin(yaw),np.cos(pitch),np.sin(pitch)
    R=np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]]); R=np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]])@R
    n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); N=np.zeros_like(P)
    for i in range(3): np.add.at(N,F[:,i],n)
    P=P@R.T; N=N@R.T; k=W/(box[2]-box[0]); X=np.stack([(P[:,0]-box[0])*k,(box[3]-P[:,1])*k,P[:,2]],1)
    # normals outward: flip those whose face the eye sees from behind is left to abs()
    img=np.full((H,W,3),(.10,.30,.50)); zb=np.full((H,W),-9.); L=np.array([.2,.93,.3]); raster(X,F,N,C,W,H,img,zb,L)
    return Image.fromarray((np.clip(img,0,1)**(1/2.2)*255).astype(np.uint8))
if __name__=='__main__':
    for kind in sys.argv[2:] or ('sandtiger','blacktip'):
        m=S.shape(kind); print(kind,len(m['points']),len(m['faces']))
        W=1800; a=draw(m,-np.pi/2,0,W*2,1000,(-.63,-.17,.39,.17)) if 0 else None
        # side: tail left -> body +z (tail) to screen -x
        side=draw(m,-np.pi/2,0,1800,640,(-.64,-.17,.40,.19)); q=draw(m,-np.pi+.80,.05,900,640,(-.40,-.24,.44,.36)); t=draw(m,-np.pi/2,np.pi/2,900,640,(-.64,-.36,.40,.36))
        s=Image.new('RGB',(1800,1280)); s.paste(side,(0,0)); s.paste(q,(0,640)); s.paste(t,(900,640)); s.save(f'{sys.argv[1]}_{kind}.png')
