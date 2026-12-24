import sys, numpy as np, importlib.util
A=list(sys.argv); sys.argv=['x']; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/shape')
from look import raster, S, Image
from aquarium.tools import bigtank_shark_skin as K
sp=importlib.util.spec_from_file_location('oldskin','/tmp/claude-1000/s/509632751876/scratchpad/shape/oldskin.py'); O=importlib.util.module_from_spec(sp); sp.loader.exec_module(O)
out=Image.new('RGB',(1800,1200))
for j,kind in enumerate(('sandtiger',)):
    m=S.shape(kind,900,60); P=m['points'].astype(float); F=m['faces']; form=S.Form(kind); sk=m['skin']>=0
    s=(P[sk][:,2]+S.PIVOT)[None]; fl=m['flat'][sk]; side=m['skin'][sk]==0; sg=np.sign(P[sk][:,0])
    x=np.where(side,sg*form.out(fl[:,0],s[0]),fl[:,0])[None]; y=np.where(side,fl[:,0],form.height(fl[:,0],s[0],np.where(m['skin'][sk]==1,-1,1)))[None]
    n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); N=np.zeros_like(P)
    for i in range(3): np.add.at(N,F[:,i],n)
    R=np.array([[0.,0,-1],[0,1,0],[1,0,0]]); p=P@R.T; W,H,k=1800,600,1720
    if (p[:,0][s[0].argmin()]>0)==False: pass
    X=np.stack([p[:,0]*k+W/2-(p[:,0].max()+p[:,0].min())/2*k,(.02-p[:,1])*k+H/2,p[:,2]],1)
    for i,M in enumerate((O,K)):
        C=m['colours'].astype(float).copy(); C[sk]=np.clip(M._paint(kind,form,x,y,s)[0][0],0,1)
        img=np.full((H,W,3),(.10,.30,.50)); zb=np.full((H,W),-9.); raster(X,F,N@R.T,C,W,H,img,zb,np.array([.2,.75,.62]))
        out.paste(Image.fromarray((np.clip(img,0,1)**(1/2.2)*255).astype(np.uint8)),(0,(2*j+i)*H))
out.save('/tmp/claude-1000/s/509632751876/scratchpad/shape/line2.png')
