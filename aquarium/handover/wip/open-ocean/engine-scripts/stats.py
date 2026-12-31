"""Brightness of parts of a picture, sRGB 0..255: rows of (name, x0, y0, x1, y1) as shares."""
import sys, numpy as np
from PIL import Image
im = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(float)
h, w = im.shape[:2]
def s(n, x0, y0, x1, y1):
    q = im[int(y0*h):int(y1*h), int(x0*w):int(x1*w)].reshape(-1, 3)
    l = q @ [.2126, .7152, .0722]
    print(f"{n:22s} mean {q.mean(0).round().astype(int)}  dark 5% {np.percentile(l,5):.0f}  mid {np.percentile(l,50):.0f}  bright 95% {np.percentile(l,95):.0f}")
for a in sys.argv[2:]:
    n, *v = a.split(","); s(n, *map(float, v))
