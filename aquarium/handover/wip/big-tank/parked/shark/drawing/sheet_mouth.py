import glob
from PIL import Image, ImageDraw
S='/tmp/claude-1000/s/509632751876/scratchpad/'
def ph(n,b):
    i=Image.open(f'{S}realref/sandtiger/{n}.jpg').convert('RGB'); return i.crop((int(b[0]*i.width),int(b[1]*i.height),int(b[2]*i.width),int(b[3]*i.height)))
n=Image.open(S+'shape/n3.png').convert('RGB'); W=1000
rows=[('photograph (iNaturalist 150646864)',ph('056',(.55,.38,.97,.70))),('photograph (iNaturalist 68481348)',ph('054',(0,0,1,1))),
('processor picture, from the side',n.crop((0,150,820,600))),('processor picture, from in front of the side',n.crop((900,120,1720,600))),
('processor picture, from in front',n.crop((0,900,820,1350))),('processor picture, from below',n.crop((900,850,1720,1330)))]
cells=[(t,i.resize((W,int(i.height*W/i.width)))) for t,i in rows]; hs=[max(cells[k][1].height,cells[k+1][1].height)+34 for k in (0,2,4)]
s=Image.new('RGB',(2*W+10,sum(hs)),(20,20,20)); d=ImageDraw.Draw(s)
for k,(t,i) in enumerate(cells):
    x=(k%2)*(W+10); y=sum(hs[:k//2]); d.text((x+10,y+7),t,fill=(240,240,240),font_size=18); s.paste(i,(x,y+34))
s.save(S+'shape/sh_mouth.jpg',quality=90); print(s.size)
