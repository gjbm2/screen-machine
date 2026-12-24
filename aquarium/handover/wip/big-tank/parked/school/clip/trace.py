import numpy as np
# eye x,y ; root of the tail x,y  (pixels of the 320 x 240 frame, read off the grid)
F={1:[(128,82,36,86),(229,116,142,87),(133,48,46,58),(208,58,143,56),(319,88,222,83),(319,35,236,13),(200,156,143,140)],
   2:[(101,43,13,36),(164,76,68,81),(281,69,190,72),(243,129,160,124),(132,156,40,150)],
   3:[(249,32,156,29),(272,57,176,80),(185,69,88,49),(76,77,13,40),(115,20,30,2),(162,103,97,92),(119,153,36,158),(185,150,126,157),(222,174,167,171),(214,202,117,212),(297,205,226,208),(310,127,257,123),(319,165,225,161),(73,195,32,186)]}
rng=np.random.default_rng(0)
def one(fov,noise=0.0):
    f=160/np.tan(np.radians(fov/2)); flat=[];deep=[];ang=[]
    for k,v in F.items():
        v=np.array(v,float); e,t=v[:,:2],v[:,2:]; l=np.linalg.norm(e-t,axis=1)/.75*(1+noise*rng.normal(size=len(v))); u=(e-t)/np.linalg.norm(e-t,axis=1)[:,None]
        m=e-u*.35*l[:,None]; z=f/l; P=np.c_[(m-[160,120])*(z/f)[:,None],z]
        D=np.linalg.norm(P[:,None]-P[None],axis=-1); np.fill_diagonal(D,9); deep+=list(D.min(1))
        same=np.abs(np.log(l[:,None]/l[None]))<.12; d2=np.linalg.norm(m[:,None]-m[None],axis=-1)/np.sqrt(l[:,None]*l[None]); d2=np.where(same,d2,9); np.fill_diagonal(d2,9); flat+=[x for x in d2.min(1) if x<9]
        ang+=list(np.degrees(np.arctan2(-u[:,1],u[:,0])))
    return np.array(flat),np.array(deep),np.array(ang),l
for fov in (40,50,60):
    a,b,g,_=one(fov); print(fov,"flat, same size within 12%%: median %.2f (n %d, quarter to three quarters %.2f..%.2f); with depth: median %.2f (%.2f..%.2f)"%(np.median(a),len(a),*np.percentile(a,[25,75]),np.median(b),*np.percentile(b,[25,75])))
print("what noise of 7%% in size alone adds: ",round(np.mean([np.median(one(50,.07)[1]) for _ in range(200)]),2))
print("heading in the picture: mean %.0f, spread (sd) %.0f, polarisation in the picture %.3f"%(g.mean(),g.std(),np.hypot(np.cos(np.radians(g)).mean(),np.sin(np.radians(g)).mean())))
