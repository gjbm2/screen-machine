import sys
from PIL import Image,ImageDraw
d,out,h=sys.argv[1],sys.argv[2],int(sys.argv[3]); fs=sys.argv[4:]; w=Image.open('%s/%s.png'%(d,fs[0])).width
S=Image.new('RGB',(w*2,(h+2)*(-(-len(fs)//2))))
for i,f in enumerate(fs):
    a=Image.open('%s/%s.png'%(d,f)).convert('RGB').crop((0,0,w,h)); S.paste(a,(w*(i%2),(h+2)*(i//2))); ImageDraw.Draw(S).text((w*(i%2)+5,(h+2)*(i//2)+5),f)
S.save(out,quality=93)
