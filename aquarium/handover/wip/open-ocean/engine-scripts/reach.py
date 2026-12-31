"""How far the shaders move a point of the mesh of five from where the mesh has it, cm: for the row's wpo_cm. The world's own rows, and the worst that can be."""
import numpy as np
from aquarium.tools import open_ocean_fish as F, open_ocean_engine as E
from aquarium.tools.shader_run import compiled, text
mv=compiled(text("open_ocean_fish_move",**F.MOVE),{"LP":3,"S":1,"Phase":1,"Amp":1,"Bend":1},{"Turn":1})
fo=compiled(text("open_ocean_fish_follow",**F.MOVE,**F.FOLLOW),{"D":3,"Turn":1,"LP":3,"S":1,"Copy":1,"Seed":1,"Bend":1,"Time":1,"K":3,"Shade":1},{"Turned":1,"Apart":3})
m=F.mesh("far" if False else "near",5); U=F.to_unreal(m["points"])*18; S=m["uv0"][:,0]; C=m["uv1"][:,1]; rng=np.random.default_rng(1)
def far(phase,amp,bend,seed,shade,K,scale,t):
    d=mv(LP=U,S=S,Phase=phase,Amp=amp,Bend=bend); g=fo(D=d["return"],Turn=d["Turn"][:,0],LP=U,S=S,Copy=C,Seed=seed,Bend=bend,Time=t,K=tuple(map(float,K)),Shade=shade)
    return np.linalg.norm(g["return"]*scale+g["Apart"],axis=1).max()
k=E.kept(); r=np.concatenate([[a["row"] for a in k[m_] if "Sardine" in a["mesh"] or "_Shoal" in a["mesh"]] for m_ in "abcd"]); print("scale",r[:,6].min(),r[:,6].max(),"bend",np.abs(r[:,11]).max(),"amp",r[:,9].max(),"|k| cm",16*np.linalg.norm(r[:,[19,21,23]],axis=1).max())
q=r[rng.permutation(len(r))[:40]]; w=[far(a[7],a[9],a[11],a[17],a[15],a[[19,21,23]],a[6],float(rng.uniform(0,500))) for a in q]; print("the world's: median %.1f, 99 in 100 %.1f, most %.1f cm"%(np.median(w),np.percentile(w,99),max(w)))
b=r[:,6].max(); w=[far(rng.random(),1.,rng.choice([-1.,1.]),rng.random(),float(rng.random()),np.zeros(3),b,float(rng.uniform(0,500))) for _ in range(40)]; print("full bend and beat, the largest fish: most %.1f cm"%max(w))
