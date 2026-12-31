"""Two sets of stills of one held moment: how far apart are they, beside how far a set is from itself? python same.py DIR a b"""
import sys,glob,itertools
import numpy as np
from PIL import Image
d,a,b=sys.argv[1:4]; L=lambda n:[(p,np.asarray(Image.open(p).convert('RGB').resize((640,360),Image.BOX),np.float32)) for p in sorted(glob.glob('%s/%s_*.png'%(d,n)))]
A,B=L(a),L(b); D=lambda x,y:np.abs(x-y).mean(-1)
def say(n,ps):
    m=[D(x[1],y[1]) for x,y in ps]; print('%-14s mean of 255: %.2f (%.2f to %.2f); 99%%: %.1f'%(n,np.mean([k.mean() for k in m]),min(k.mean() for k in m),max(k.mean() for k in m),np.mean([np.percentile(k,99) for k in m])))
say(a+' itself',list(itertools.combinations(A,2))); say(b+' itself',list(itertools.combinations(B,2))); say('between',list(itertools.product(A,B)))
ma,mb=np.mean([x[1] for x in A],0),np.mean([x[1] for x in B],0); d=mb-ma; print('means apart: %.2f, by colour'%np.abs(d).mean(),d.mean((0,1)).round(2),'; thirds from the top',[d[i:i+120].mean().round(2) for i in (0,120,240)])
Image.fromarray(np.uint8(np.clip(np.concatenate([ma,mb,128+4*d],1),0,255))).save(sys.argv[1]+'/same_%s_%s.png'%(a,b))
