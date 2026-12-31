"""The boat for Unreal: one GLB with its own textures, from the mesh and paint of wip/boat (mesh.py, paint.py; our own work, no licence needed).

    ../go.sh <this file> OUT.glb [paint size, 4096]          # in the scratch folder's w/, where boat.npz and the pictures are

As the fish are (docs/AQUARIUM.md): nose -Z, back +Y, right side +X, 1 m long; species scale 5.6. Vertex colour: r the propeller, g how far a weed's
point swings (1 = 8.5 cm), b weed. The propeller is where it belongs, at angle 0; the material turns it."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
sys.path.insert(0,'/home/gjbm2/dev/screen-machine')
from aquarium.tools.assets_gltf import write_glb
z=np.load('boat.npz'); size=int(sys.argv[2]) if len(sys.argv)>2 else 4096
P=[]
for k,mid in (('h',np.zeros(3)),('p',np.array((-2.68,0,-0.37)))):
    v=z[k+'_v']+mid; sw=np.asarray(z[k+'_sway'],float); mt=np.asarray(z[k+'_mat'])
    if len(mt)!=len(v): m_=np.zeros(len(v),int); m_[z[k+'_f'].ravel()]=np.repeat(mt,3); mt=m_
    P.append((v,z[k+'_f'],z[k+'_n'],z[k+'_uv'],np.c_[np.full(len(v),float(k=='p')),np.clip(sw/0.085,0,1),mt==5,np.ones(len(v))]))
n=len(P[0][0]); v,nr,uv,co=[np.concatenate([P[0][i],P[1][i]]) for i in (0,2,3,4)]; f=np.vstack([P[0][1],P[1][1]+n])
g=lambda a:np.stack([a[:,1],a[:,2],-a[:,0]],1)                   # boat (forward, right, up) to glTF: a mirror image, so the triangles turn round too
v=g(v)/5.6; nr=g(nr); f=f[:,::-1]
nr/=np.linalg.norm(nr,axis=1,keepdims=True)+1e-9
face=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); own=(face*nr[f].mean(1)).sum(1); hard=~(co[f[:,0],2]>0)
print('%d vertices, %d triangles; the sides agree with the normals on %.1f%% of the wood and metal'%(len(v),len(f),100*(own[hard]>0).mean()),'; box',v.min(0).round(3),v.max(0).round(3))
im=[Image.open(q+'.png').convert('RGB').resize((size,size//2),Image.LANCZOS) for q in ('boat_colour','boat_normal','boat_orm')]
print('%.1f MB'%(write_glb(Path(sys.argv[1]),'boat',v,f,nr,uv,co,base=im[0],normal=im[1],orm=im[2],quality=95)/1e6))
