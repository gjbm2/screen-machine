"""pan.py <layers folder> <out.png>: the reef sliding past, 0.33 and 1.3 px a frame. Does the rim change more than the bare picture does?"""
import sys, os
from _back import FIRST, NOON, REEF
import numpy as np, cupy as cp
from PIL import Image
from cupyx.scipy.ndimage import map_coordinates
from stream_service.plugins._lib.portal import Portal
W, H = 3840, 2160
im = cp.asarray(np.asarray(Image.open(REEF).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32))
p = Portal(cp, sys.argv[1], W, H, 0); rows = []; res = []
# columns (left mid), and the lower right corner's diagonal
at = np.array([[1300, x] for x in range(0, 60)] + [[H - 1 - k, W - 1 - k] for k in range(40, 100)])
seq = []
for v in (0.33, 1.3):
    q = cp.asarray(at); a = []; b = []
    for k in range(240):
        dx = v * k; i = int(dx); f = dx - i
        s = im[:, cp.arange(i, W + i) % W] * (1 - f) + im[:, cp.arange(i + 1, W + i + 1) % W] * f
        fr = cp.dstack([cp.clip(s + 0.5, 0, 255).astype(cp.uint8), cp.full((H, W, 1), 255, cp.uint8)])
        a.append(cp.asnumpy(fr[q[:, 0], q[:, 1], :3])); p.apply(fr, 1 / 60); b.append(cp.asnumpy(fr[q[:, 0], q[:, 1], :3]))
    a, b = np.stack(a), np.stack(b); seq.append(b)
    d = lambda z: np.abs(np.diff(z.astype(float), axis=0)).mean((0, 2))
    print(f"{v} px a frame: mean change a frame, left mid x=0..59: with", d(b)[:60].round(1)[20:46], "\n   without", d(a)[:60].round(1)[20:46])
    print("   corner: with", d(b)[60:].round(1), "\n   without", d(a)[60:].round(1))
o = np.concatenate(seq, 0)
Image.fromarray(np.hstack([o[:, :60], o[:, 60:]])).resize((960, 1920), Image.NEAREST).save(sys.argv[2])
