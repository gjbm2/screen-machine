from PIL import Image, ImageDraw, ImageFont
import os
A='/mnt/c/Users/Greg/sm-aquarium/assets/goldfish/'; S=A+'shapes/'
W=2560; o=lambda p: Image.open(p).convert('RGB')
def wide(im,w): return im.resize((w,round(im.height*w/im.width)),Image.LANCZOS)
rows=[]
rows.append(("The film above, ours below, the same sides",wide(o(S+'h6_beside.jpg'),W)))
ph=o(A+'references/photos_set.jpg'); k=ph.width/2510
cut=lambda x0,y0,x1,y1: ph.crop([int(v*k) for v in (x0,y0,x1,y1)])
p1,p2=o(S+'p1_close.jpg'),o(S+'p2_close.jpg')
cell=lambda im,i,j: im.crop((760*i,560*j+26,760*i+760,560*j+560))
def fit(im,w=512,h=360):
    r=max(w/im.width,h/im.height); im=im.resize((round(im.width*r),round(im.height*r)),Image.LANCZOS); x=(im.width-w)//2; y=(im.height-h)//2; return im.crop((x,y,x+w,y+h))
def row(ims):
    c=Image.new('RGB',(W,360)); [c.paste(fit(i),(512*n,0)) for n,i in enumerate(ims)]; return c
rows.append(("Photographs: gravel, broad leaves, ribbon grass, a tank's stones and ornament, a goldfish at the gravel",row([cut(1258,76,1878,446),cut(1258,1006,1878,1404),cut(777,986,1107,1426),cut(6,527,626,940),cut(6,55,626,400)])))
rows.append(("Ours: gravel, broad leaves, ribbon grass, castle, stones",row([cell(p2,0,0),cell(p2,2,0),cell(p2,3,0),cell(p1,0,0),cell(p2,1,0)])))
lk=o(S+'looks2.jpg') if os.path.exists(S+'looks2.jpg') else o(S+'h6_looks.jpg')
c=Image.new('RGB',(W,round(500*W/5/620)))
for i in range(5): c.paste(wide(lk.crop((0,500*i,620,500*i+500)),W//5),(W//5*i,0))
rows.append(("The five paints",c))
rows.append(("Both TVs at life size",wide(o(S+'tv2.jpg') if os.path.exists(S+'tv2.jpg') else o(S+'tv1.jpg'),W)))
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',22)
H=sum(r[1].height+34 for r in rows); out=Image.new('RGB',(W,H),(20,20,22)); y=0; d=ImageDraw.Draw(out)
for t,im in rows: d.text((8,y+4),t,fill=(255,226,150),font=f); out.paste(im,(0,y+34)); y+=im.height+34
os.makedirs('/mnt/c/Users/Greg/sm-aquarium/review/goldfish-shapes',exist_ok=True); out.save('/mnt/c/Users/Greg/sm-aquarium/review/goldfish-shapes/shapes.jpg',quality=88); print(out.size)
