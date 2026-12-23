"""room.py <out.png> <a comp's *_3m.png> ...: the four corners of each on a rough mock-up of a dim room."""
import sys
from PIL import Image, ImageDraw
import numpy as np
def one(f):
    i=Image.open(f)
    y,x=np.mgrid[0:1180,0:1980]; g=np.exp(-((x-300)**2+(y-50)**2)/900**2)[...,None]*np.array([34,27,20])+np.array([15,13,12])
    r=Image.fromarray(g.astype('uint8')); d=ImageDraw.Draw(r); d.rectangle((163,111,163+1653,111+935),fill=(4,4,4)); r.paste(i,(170,118)); return r
a=[one(f) for f in sys.argv[2:]]
o=Image.new('RGB',(1000*len(a),1080))
for k,i in enumerate(a):
    o.paste(i.crop((120,80,620,620)),(k*1000,0)); o.paste(i.crop((1360,80,1860,620)),(k*1000+500,0))
    o.paste(i.crop((120,540,620,1080)),(k*1000,540)); o.paste(i.crop((1360,540,1860,1080)),(k*1000+500,540))
o.save(sys.argv[1])
