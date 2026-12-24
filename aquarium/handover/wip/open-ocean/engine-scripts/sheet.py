import sys
from PIL import Image
out, cols, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ims = [Image.open(f).convert("RGB") for f in sys.argv[4:]]
ims = [i.resize((w, round(i.height*w/i.width)), Image.LANCZOS) for i in ims]
h = max(i.height for i in ims); rows = -(-len(ims)//cols)
s = Image.new("RGB", (cols*w, rows*h))
for k, i in enumerate(ims): s.paste(i, (k%cols*w, k//cols*h))
s.save(out, quality=92)
