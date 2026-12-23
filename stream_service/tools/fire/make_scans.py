"""The log fire's scanned surfaces, packed from Poly Haven's and ambientCG's downloads (both CC0).

    python -I make_scans.py <folder of downloads> <out>

Each scan <name>/ has diff.jpg, nor.jpg (OpenGL), disp.png, rough.jpg; out come <key>.webp (colour) and <key>_n.webp
(grey, four panels down: the normal's x, its y, the height, the roughness), and scans.json: the size in metres it
covers, its height's range in metres (fitted so its slopes are the normal map's), its mean colour (linear)."""
import json, os, sys
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
#      key            scan                     metres
SCANS = {"hearth": ("medieval_red_brick", 2.00), "brick": ("red_brick_03", 1.00),
         "firebrick": ("factory_brick", 1.50), "floor": ("double_brick_floor", 2.16), "ashlar": ("floor_tiles_02", 4.00),
         "flags": ("monastery_stone_floor", 1.80), "plaster": ("plastered_wall", 2.00), "burnt": ("burned_ground_01", 1.00),
         "stone": ("rock_boulder_dry", 1.80),
         "travertine": ("Travertine004", 1.20), "walnut": ("walnut_veneer", 1.80)}
DEEPER = {"ashlar": 3.0}     # (worn smooth in the scan; its joints and tooling as a mason leaves them)
root, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
meta = {}
N = 2048
def ld(d, n, mode=None):
    p = next(os.path.join(d, n + x) for x in (".jpg", ".png") if os.path.exists(os.path.join(d, n + x)))
    im = Image.open(p)
    return im.convert(mode) if mode else im
only = sys.argv[3].split(',') if len(sys.argv) > 3 else [*SCANS]      # (just these: the rest of scans.json stays)
if len(sys.argv) > 3: meta = json.load(open(os.path.join(out, 'scans.json')))
for key, (name, size) in SCANS.items():
    if key not in only: continue
    d = os.path.join(root, name)
    c = ld(d, "diff", "RGB").resize((N, N), Image.LANCZOS)
    n = np.asarray(ld(d, "nor", "RGB").resize((N, N), Image.LANCZOS), np.float32) / 127.5 - 1.0
    if key in DEEPER:
        q = np.maximum(n[..., 2:], 0.2); n = np.concatenate([n[..., :2] / q * DEEPER[key], np.ones_like(q)], 2); n /= np.sqrt((n * n).sum(2, keepdims=True))
    h = np.asarray(ld(d, "disp").resize((N, N), Image.BICUBIC) if ld(d, "disp").mode in ("L", "F", "I") else ld(d, "disp"), np.float32)
    if h.ndim == 3: h = h[..., 0]
    if h.shape[0] != N: h = np.asarray(Image.fromarray(h).resize((N, N), Image.BICUBIC))
    lo, hi = np.percentile(h, 0.05), np.percentile(h, 99.95)
    h = np.clip((h - lo) / (hi - lo), 0, 1)
    r = np.asarray(ld(d, "rough", "L").resize((N, N), Image.LANCZOS), np.uint8)
    # slopes: -dh/dx = nx / nz (x right), -dh/dy_up = ny / nz (OpenGL: y up the picture)
    b = lambda a, k=8: a.reshape(N // k, k, N // k, k).mean((1, 3))
    H = b(h); px = size / H.shape[0]
    gx = -(np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * px); gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * px)
    nz = np.maximum(n[..., 2], 0.2); sx, sy = b(n[..., 0] / nz), b(n[..., 1] / nz)
    k = float((gx * sx + gy * sy).sum() / (gx * gx + gy * gy).sum())
    cc = float(np.corrcoef(np.r_[gx.ravel(), gy.ravel()], np.r_[sx.ravel(), sy.ravel()])[0, 1])
    L = (np.asarray(c, np.float32) / 255.0); L = np.where(L <= 0.04045, L / 12.92, ((L + 0.055) / 1.055) ** 2.4)
    c.save(os.path.join(out, key + ".webp"), quality=86, method=6)
    u = lambda a: np.clip(a * 127.5 + 128.0, 0, 255).astype(np.uint8)
    Image.fromarray(np.vstack([u(n[..., 0]), u(n[..., 1]), (h * 255 + 0.5).astype(np.uint8), r])).save(os.path.join(out, key + "_n.webp"), quality=84, method=6)
    meta[key] = {"of": ("ambientcg.com/a/" if name[0].isupper() else "polyhaven.com/a/") + name + " (CC0)", "size": size, "relief": round(k, 5), "mean": [round(float(v), 4) for v in L.mean((0, 1))]}
    print(key, meta[key], "fit", round(cc, 2), [os.path.getsize(os.path.join(out, key + s)) // 1024 for s in (".webp", "_n.webp")], flush=True)
json.dump(meta, open(os.path.join(out, "scans.json"), "w"), indent=1)
