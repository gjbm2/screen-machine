import glob
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS=None
S='/tmp/claude-1000/s/509632751876/scratchpad/'
def ph(k,n): return Image.open(sorted(glob.glob(f'{S}realref/{k}/*{n}*'))[0]).convert('RGB')
def fit(i,w): return i.resize((w,int(i.height*w/i.width)))
def sheet(out,rows,w=1800):
    rows=[(t,fit(i,w)) for t,i in rows]; H=sum(i.height+34 for _,i in rows); s=Image.new('RGB',(w,H),(20,20,20)); d=ImageDraw.Draw(s); y=0
    for t,i in rows: d.text((10,y+8),t,fill=(240,240,240),font_size=18); s.paste(i,(0,y+34)); y+=i.height+34
    s.save(out,quality=90)
l=Image.open(S+'shape/line2.png').convert('RGB')
sheet(S+'shape/sh_side.jpg',[('photograph (iNaturalist 234346103)',(lambda p: p.crop((0,int(.30*p.height),int(.97*p.width),int(.66*p.height))))(ph('sandtiger','015'))),('processor picture, before',l.crop((0,60,1800,560))),('processor picture, new',l.crop((0,660,1800,1160)))])
