import sys, numpy as np
from PIL import Image, ImageDraw
from aquarium.tools import bigtank_shark as S
im=Image.new('RGB',(1600,1500),'white'); d=ImageDraw.Draw(im)
for j,kind in enumerate(('sandtiger','blacktip')):
    for i,name in enumerate(('pectoral','pelvic')):
        f,h=S.EDGES[kind][name]; at,_,u,v=S._fin(f,h,np.random.default_rng(1),90 if i==0 else 60,40,.13,.08,.15)
        k=4200 if i==0 else 6500; o=np.array([40+i*800,40+j*740]); q=lambda p:tuple(map(tuple,(np.asarray(p)*k+o)))
        d.line(q(at[:,0]),'blue',2); d.line(q(at[:,-1]),'red',2)
        for r in at[::4]: d.line(q(r),'grey',1)
        for p in list(f)+list(h): x,y=np.array(p)*k+o; d.ellipse((x-4,y-4,x+4,y+4),outline='black')
im.save(sys.argv[1])
