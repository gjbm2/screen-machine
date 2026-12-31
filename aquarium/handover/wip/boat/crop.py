import sys
from PIL import Image
f,o,x0,y0,x1,y1,k=sys.argv[1],sys.argv[2],*map(int,sys.argv[3:8]); a=Image.open(f).convert('RGB').crop((x0,y0,x1,y1)); a.resize((a.width*k,a.height*k),Image.LANCZOS).save(o)
