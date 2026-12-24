import sys, numpy as np; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/shape')
from look import raster, S, Image
from aquarium.tools import bigtank_shark_skin as K
kind=sys.argv[2]; m=S.shape(kind,900,60); P=m['points'].astype(float); F=m['faces']; form=S.Form(kind); sk=m['skin']>=0
C=m['colours'].astype(float).copy(); fl=P[sk]; s=(P[sk][:,2]+S.PIVOT)[None]; fl=m['flat'][sk]; side=m['skin'][sk]==0; sg=np.sign(P[sk][:,0]); x=np.where(side,sg*form.out(fl[:,0],s[0]),fl[:,0])[None]; y=np.where(side,fl[:,0],form.height(fl[:,0],s[0],np.where(m['skin'][sk]==1,-1,1)))[None]
C[sk]=np.clip(K._paint(kind,form,x,y,s)[0][0],0,1)
n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); N=np.zeros_like(P)
for i in range(3): np.add.at(N,F[:,i],n)
out=Image.new('RGB',(1800,1500))
for j,(yaw,pitch,cx,cy,w) in enumerate(((-np.pi/2,0,.29,-.01,.17),(-np.pi+.80,.05,None,None,.17),(-np.pi+.15,.12,None,None,.16),(-np.pi/2-.0,-.6,None,None,.20))):
    c,sn,cp,sp=np.cos(yaw),np.sin(yaw),np.cos(pitch),np.sin(pitch)
    R=np.array([[1,0,0],[0,cp,-sp],[0,sp,cp]])@np.array([[c,0,sn],[0,1,0],[-sn,0,c]])
    q=R@np.array([0,-.015,.066-S.PIVOT]); W,H=900,750; k=W/w
    p=P@R.T; X=np.stack([(p[:,0]-q[0])*k+W/2,(q[1]-p[:,1])*k+H/2,p[:,2]],1)
    img=np.full((H,W,3),(.10,.30,.50)); zb=np.full((H,W),-9.); raster(X,F,N@R.T,C,W,H,img,zb,np.array([.2,.75,.62]))
    out.paste(Image.fromarray((np.clip(img,0,1)**(1/2.2)*255).astype(np.uint8)),((j%2)*W,(j//2)*H))
out.save(sys.argv[1])
