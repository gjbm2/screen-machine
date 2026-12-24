"""pair.py OUT  PHOTO[:x0,y0,x1,y1]  STILL[:x0,y0,x1,y1]  -> photograph | engine, same height (boxes as fractions of each picture)"""
import sys
from PIL import Image
def get(a):
    p, _, box = a.partition('@')
    im = Image.open(p).convert('RGB')
    if box:
        x0, y0, x1, y1 = (float(v) for v in box.split(','))
        im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    return im
H = 1080
ims = [get(a) for a in sys.argv[2:]]
ims = [i.resize((max(1, round(i.width * H / i.height)), H), Image.LANCZOS) for i in ims]
s = Image.new('RGB', (sum(i.width for i in ims) + 12 * (len(ims) - 1), H), (0, 0, 0))
x = 0
for i in ims:
    s.paste(i, (x, 0)); x += i.width + 12
s.save(sys.argv[1], quality=92)
print(sys.argv[1], s.size)
