"""comp.py <layers folder> <out folder> [noon,dusk,side,first,reef]: the window over stills, through the real kernels."""
import sys, os, time
from _back import FIRST, NOON, REEF
import numpy as np, cupy as cp
from PIL import Image
from stream_service.plugins._lib.portal import Portal
folder, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
def img(p): return np.asarray(Image.open(p).convert("RGB").resize((3840, 2160), Image.LANCZOS))
lin = lambda v: (v / 255.0) ** 2.2
enc = lambda v: (np.clip(v, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
def backs():
    noon = img(NOON); yield "noon", noon
    l = lin(noon.astype(np.float32))
    yield "dusk", enc(l * np.array([0.05, 0.075, 0.11], np.float32))
    y, x = np.mgrid[0:2160, 0:3840].astype(np.float32); g = np.exp(-(((x - 3300) / 700) ** 2 + ((y - 700) / 800) ** 2))[..., None]
    yield "side", enc(l * (0.12 + 0 * g) + g * np.array([0.35, 0.75, 0.8], np.float32) * (0.35 + l * 1.6))
    if FIRST: yield "first", img(FIRST)
    yield "reef", img(REEF)
want = sys.argv[3].split(",") if len(sys.argv) > 3 else None
for name, b in backs():
    if want and name not in want: continue
    a = cp.asarray(np.dstack([b, np.full(b.shape[:2], 255, np.uint8)]))
    p = Portal(cp, folder, 3840, 2160, 0); p.apply(a, 1 / 60); o = cp.asnumpy(a)[..., :3]; p.close()
    Image.fromarray(o).save(f"{out}/{name}.png")
    Image.fromarray(o).resize((1640, 922), Image.LANCZOS).save(f"{out}/{name}_3m.png")
    c = [o[:330, :600], o[:330, -600:], o[-330:, :600], o[-330:, -600:]]
    Image.fromarray(np.vstack([np.hstack(c[:2]), np.hstack(c[2:])])).save(f"{out}/{name}_corners.png")
    z = [o[60:200, 60:220], o[900:1040, :160], o[:140, 1800:1960], o[-140:, 1800:1960], o[900:1040, -160:]]
    Image.fromarray(np.hstack(z)).resize((1600, 280 * 1), Image.NEAREST).save(f"{out}/{name}_zoom.png")
