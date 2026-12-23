"""plot the refused: red dot = tightest bend; colour by height"""
import numpy as np, nextreef, sys
from plans import *
from aquarium.service.world import streams
from PIL import Image,ImageDraw
kind=sys.argv[1]; which=sys.argv[2]
T=Terrain.load(config.built_scene()); w=World('',1,sets[which],terrain=T); rng=np.random.default_rng(3); size=float(w.animals.L[w.cast.slots(KINDS[kind]['species'])].max())
log=[]; orig=streams.tightest
def spy(p):
    r=orig(p); log.append((p,r)); return r
streams.tightest=spy
x=np.arange(-15,15,.1); z=np.arange(-14,0,.1); g=np.stack(np.meshgrid(x,[0.7],z,indexing='ij'),-1)[:,0]; d=T.distance(g)
im=np.zeros((len(x),len(z),3)); 
for lim,c in ((-9,(60,40,30)),(0,(150,60,50)),(.35,(200,140,60)),(.62,(60,120,180)),(1.0,(120,190,240))): im[d>lim]=c
s=w.windows.sees(g.reshape(-1,3),0).reshape(d.shape); im[s]=im[s]*.6+100
base=Image.fromarray(np.kron(im.transpose(1,0,2),np.ones((3,3,1))).astype(np.uint8)); tiles=[]
for _ in range(int(sys.argv[3])):
    log.clear(); m=KINDS[kind].get('pause',(None,0))[0] if len(sys.argv)>4 else None
    g_=planning(rng,kind,T,w.windows,size,m)
    try:
        while True: next(g_)
    except StopIteration as e: v=e.value
    b=base.copy(); pen=ImageDraw.Draw(b)
    for p,r in log:
        pen.line([(30*(q[0]+15),30*(q[2]+14)) for q in p],fill=(0,120,0) if isinstance(v,Route) else (0,0,0),width=2)
        t=p[5:]-p[:-5]; t/=np.linalg.norm(t,axis=1,keepdims=True); a=np.arccos(np.clip((t[5:]*t[:-5]).sum(1),-1,1)); i=a.argmax()+5; q=p[i]
        pen.ellipse([30*(q[0]+15)-5,30*(q[2]+14)-5,30*(q[0]+15)+5,30*(q[2]+14)+5],fill=(255,0,0)); pen.text((30*(q[0]+15)+8,30*(q[2]+14)),'%.2f y%.1f room %.2f'%(r,q[1],T.distance(p).min()),fill=(255,255,255))
    pen.text((4,4),v if isinstance(v,str) else 'found',fill=(255,255,0)); tiles.append(b)
W,H=tiles[0].size; sh=Image.new('RGB',(2*W,(len(tiles)+1)//2*H))
for i,b in enumerate(tiles): sh.paste(b,(i%2*W,i//2*H))
sh.thumbnail((1800,2400)); sh.save(S+'/bends.png') if (S:='/tmp/claude-1000/s/275215689325/scratchpad/schools2') else 0
