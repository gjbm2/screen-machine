"""Four or five drawn for each of the 9,000: does a family show? The kept moments; then the near fish of moment b, still, for both."""
import numpy as np
from scipy.spatial import cKDTree
from PIL import Image
from aquarium.service import panes
from aquarium.tools import open_ocean_fish as F, open_ocean_engine as E, scene_glb as G
O="/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/"; W=panes.panes(**G.eye(G.scene_file("open-ocean"))); kept=E.kept()
def drawn(m,k,t=20.):
    r=np.array([a["row"] for a in kept[m] if "Sardine" in a["mesh"] or "_Shoal" in a["mesh"]]); p=np.stack([r[:,1],r[:,2],-r[:,0]],1)/100
    return len(r),F.followers(p,F.axes(*np.radians([r[:,4],r[:,3],r[:,5]])),r[:,6]*.18,r[:,17],r[:,11],t,k,phase=r[:,7],place=np.stack([r[:,21],r[:,23],-r[:,19]],1)*.16,alone=r[:,15],amp=r[:,9],shade=1-(1-r[:,15])**(1+.5*(k-1)))
for m in kept:
    for k in (3,4,5):
        n,q=drawn(m,k); p=q["p"]; fam=np.tile(np.arange(n),k); d,i=cKDTree(p).query(p,k=3); L=q["size"]
        near1=fam[i[:,1]]==fam; both=near1&(fam[i[:,2]]==fam); lone=d[:,1]>np.percentile(d[:,1],90)
        eye=np.asarray(W["south-screen"]["eye"]); front=np.linalg.norm(p-eye,axis=1); fr=front<np.percentile(front,5)
        print(m,k,"nearest is family %.1f %% (random %.2f), nearest two %.1f %%; the loneliest tenth %.1f %%, the front twentieth %.1f %%; closer than .25 length %.1f %%; middle distance %.2f lengths"%(100*near1.mean(),100*(k-1)/(n*k),100*both.mean(),100*near1[lone].mean(),100*near1[fr].mean(),100*(d[:,1]<.25*L).mean(),np.median(d[:,1]/L)),flush=True)
def pic(m,s,k,half=.13,size=(960,640)):
    f=W[s]; eye,glass=f["eye"],f["eye"][2]-f["mid"][2]; _,q=drawn(m,k); a,x,z=q.pop("p"),q.pop("ax"),q.pop("size")
    base=drawn(m,1)[1]["p"]; v=base-eye; u=(v[:,:2]*(glass/-v[:,2])[:,None]-(np.asarray(f["mid"])[:2]-np.asarray(eye)[:2]))/f["width"]
    seen=(np.abs(u[:,0])<.45)&(np.abs(u[:,1])<.25); i=np.argsort(np.where(seen,np.linalg.norm(v,axis=1),9e9))[:60]; c=np.median(u[i],0)
    return Image.fromarray(F.srgb(F.picture(a,x,z,eye,size,tan_half=half*f["width"]/glass,shift=((f["mid"][0]-eye[0]+c[0]*f["width"])/glass,(f["mid"][1]-eye[1]+c[1]*f["width"])/glass),light=F.Sea("open-ocean"),glass=glass,**q)))
S=Image.new("RGB",(1920,1280))
for j,m in enumerate(("a","b")):
    for n,k in enumerate((4,5)): S.paste(pic(m,"south-screen",k),(960*n,640*j))
S.save(O+"family.png")
