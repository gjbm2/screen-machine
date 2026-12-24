"""film.py sim_dir out_dir [w=1280 spp=2 a=0 b=99999 step=1 hull=1 win=l]"""
import sys,os,glob,time;sys.path.insert(0,'.')
import numpy as np
from sea import *; import draw as D
from PIL import Image
A=dict(x.split('=') for x in sys.argv[3:]); src,out=sys.argv[1:3]; os.makedirs(out,exist_ok=True); g=lambda k,d:type(d)(A.get(k,d))
W=g('w',1280); R=None if not g('reef',0) else np.asarray(Image.open('reef_%s.png'%g('win','r')).resize((W,int(W*9/16)),Image.LANCZOS)).astype(float)
if R is not None: R[...,3]/=255
class B: pass
b=B();sea=Sea(wind=5.2);wk=Wake(n=384);ws=D.Wash(np.random.default_rng(0)); fs=sorted(glob.glob(src+'/*.npz'))[g('a',0):g('b',99999):g('step',1)]; t0=time.time()
for i,f in enumerate(fs):
    o=out+'/'+os.path.basename(f)[:4]+'.png'
    if os.path.exists(o): continue
    z=np.load(f); b.x,b.y,b.yaw,b.v,b.h,b.p,b.r,b.prop,b.rps,b.mx,b.my=(list(z['b'])+[z['b'][0],z['b'][1]])[:11]; wk.eta=z['eta'].astype(float);wk.calm=z['calm'].astype(np.float32)
    ws.p,ws.a,ws.c,ws.w,ws.up=[z[k].astype(float) if k!='c' else z[k].astype(int) for k in ('p','a','c','w','up')]; t=float(z['t'])
    im=D.draw(sea,wk,b,sea.maps(t),t,W,g('spp',2),bool(g('hull',1)),ws,g('win','r'))
    if g('reef',0): im=np.uint8(im*(1-R[...,3:])+R[...,:3]*R[...,3:]+0.5)
    Image.fromarray(im).save(o,compress_level=1)
    if i%30==0: print(i,len(fs),'%.0fs'%(time.time()-t0),flush=True)
