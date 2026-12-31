"""How many of the drawn fish show at all (at the drawn 1536 x 864), leader and follower, and whether the light above (Shade) or the distance tells which are hidden."""
import numpy as np
from aquarium.service import panes
from aquarium.tools import open_ocean_fish as F, open_ocean_engine as E, scene_glb as G
f=panes.panes(**G.eye(G.scene_file("open-ocean"))); kept=E.kept(); W,H=1536,864
for mo in "bcd":
    r=np.array([a["row"] for a in kept[mo] if E.FISH.search(a["mesh"])]); p=np.stack([r[:,1],r[:,2],-r[:,0]],1)/100; n=len(r); k=5
    q=F.followers(p,F.axes(*np.radians([r[:,4],r[:,3],r[:,5]])),r[:,6]*.18,r[:,17],r[:,11],20.,k,phase=r[:,7],place=np.stack([r[:,21],r[:,23],-r[:,19]],1)*.16,alone=r[:,15],amp=r[:,9],shade=r[:,15])
    P,ax,sz=q["p"],q["ax"],q["size"]; sh=np.tile(r[:,15],k); copy=np.repeat(np.arange(k),n)
    for s in ("north-screen","south-screen"):
        v=f[s]; eye=np.asarray(v["eye"],float); g=eye[2]-v["mid"][2]; th=v["width"]/2/g; shf=((v["mid"][0]-eye[0])/g,(v["mid"][1]-eye[1])/g)
        zb,who,sk=np.full((H,W),1e9),np.full((H,W),-1,np.int64),np.zeros((H,W,4)); m=F.mesh("middle"); i=np.flatnonzero(sz>.01)
        x,_=F.moved(m["points"],q["phase"][i],q["amp"][i],q["bend"][i]); x=P[i][:,None]+sz[i][:,None,None]*(x[...,0:1]*ax[i][:,None,1]+x[...,1:2]*ax[i][:,None,2]-x[...,2:3]*ax[i][:,None,0])
        d=x-eye; z=-d[...,2]; c=W/2/th/np.maximum(z,.05); xy=np.stack([W/2+d[...,0]*c-shf[0]*W/2/th,H/2-d[...,1]*c+shf[1]*W/2/th],-1)
        F._raster(xy,z,m["faces"],np.hstack([m["uv0"],m["uv1"]]),W,H,zb,who,sk)
        px=np.bincount(i[who[who>=0]],minlength=n*k); mid=xy.mean(1); inn=np.zeros(n*k,bool); inn[i]=(mid[:,0]>0)&(mid[:,0]<W)&(mid[:,1]>0)&(mid[:,1]<H)&(z.min(1)>.1)
        far=np.linalg.norm(P-eye,axis=1); full=np.zeros(n*k); 
        print(mo,s[:5],"in the window",inn.sum(),"hidden wholly %.0f %%, under 5 points %.0f %%, of followers %.0f and %.0f %%"%(100*(px[inn]==0).mean(),100*(px[inn]<5).mean(),100*(px[inn&(copy>0)]==0).mean(),100*(px[inn&(copy>0)]<5).mean()),"points covered %.0f %%"%(100*(who>=0).mean()))
        for nm,val,ed in (("shade",sh,(0,.1,.3,.5,.7,.85,1.01)),("metres",far,(0,4,5,6,7,8,9,10,20))):
            print("   ",nm," ".join("%g-%g: %d, %.0f%% hidden;"%(a,b,(inn&(val>=a)&(val<b)).sum(),100*(px[inn&(val>=a)&(val<b)]<5).mean() if (inn&(val>=a)&(val<b)).any() else 0) for a,b in zip(ed,ed[1:])))
