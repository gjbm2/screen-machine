"""The engine's clip beside a real film, each 0.25 s for 6 s: python beside.py ENGINE_DIR REAL_DIR OUT.jpg     (f01.png .. f24.png in each)"""
import sys
from PIL import Image,ImageDraw
a,b,out=sys.argv[1:4]; s=Image.new('RGB',(8*400+20,6*225))
for i in range(24):
    for d,x0,box in ((a,0,(960,0,2560,900)),(b,1620,None)):
        im=Image.open('%s/f%02d.png'%(d,i+1)).convert('RGB'); im=(im.crop(box) if box else im).resize((400,225),1); ImageDraw.Draw(im).text((5,210),'%.2f s'%(i*.25),fill=(255,255,0)); s.paste(im,(x0+i%4*400,i//4*225))
s.save(out,quality=88)
