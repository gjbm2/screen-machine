"""follow.py <layers folder> <out.png>: 11 s of a made-up cloud, sun shaft and big shadow; how the steel follows."""
import sys, os
from _back import FIRST, NOON, REEF
import numpy as np, cupy as cp
from PIL import Image
from stream_service.plugins._lib.portal import Portal
folder, out = sys.argv[1:3]
W, H = 3840, 2160
noon = cp.asarray(np.asarray(Image.open(NOON).convert("RGB").resize((W, H), Image.LANCZOS)))
L = (noon.astype(cp.float32) / 255) ** 2.2
y, x = cp.mgrid[0:H, 0:W].astype(cp.float32)
def frame(t):                                   # 12 s: a cloud comes and goes, a shaft of sun crosses, a manta-sized shadow swims past the left side
    sun = cp.exp(-(((x - (0.35 * y - 700 + 460 * t)) / 330) ** 2)) * cp.exp(-y / 1500)
    cloud = 0.22 + 0.55 * (0.5 + 0.5 * np.cos(t / 12 * 2 * np.pi))
    fx, fy = 1500 - 260 * t, 1000 + 40 * np.sin(t)
    fish = cp.clip(1.6 - ((x - fx) / 620) ** 2 - ((y - fy) / 260) ** 2, 0, 1)
    l = L * cloud + sun[..., None] * cp.asarray([0.25, 0.75, 0.80], cp.float32) * (0.25 + 0.6 * L)
    l = l * (1 - 0.93 * fish[..., None])
    v = cp.clip(l, 0, 1) ** (1 / 2.2) * 255 + 0.5
    return cp.dstack([v.astype(cp.uint8), cp.full((H, W, 1), 255, cp.uint8)])
p = Portal(cp, folder, W, H, 0); want, tiles, track = [0.5, 2.5, 4.5, 6.5, 8.5, 10.5], [], []
for k in range(int(11 * 30)):
    f = frame(k / 30); p.apply(f, 1 / 30)
    track.append([float(f[900:1200, 4:22, :3].mean()), float(f[900:1200, -22:-4, :3].mean()), float(f[4:10, 1700:2100, :3].mean()), float(f[-10:-4, 1700:2100, :3].mean())])
    if any(abs(k / 30 - w) < 1e-6 for w in want):
        o = cp.asnumpy(f)[..., :3]
        print('t',k/30,'top steel by x', ['/'.join(str(int(round(v))) for v in o[4:10,c-60:c+60].mean((0,1))) for c in range(400,3600,480)], 'water there', o[60:120,2200:2400].mean((0,1)).round(0))
        z = lambda a, s: Image.fromarray(a).resize((a.shape[1] * s, a.shape[0] * s), Image.NEAREST)
        t = Image.new("RGB", (1260, 960), (40, 40, 40)); t.paste(Image.fromarray(o).resize((1260, 709), Image.LANCZOS), (0, 0))
        for i, c in enumerate([o[950:1010, :77], o[-60:, 1500:1577], o[:60, 2300:2377], o[950:1010, -77:]]): t.paste(z(c, 4), (i * 317, 720))
        tiles.append(t)
s = Image.new("RGB", (1260 * 3 + 40, 960 * 2 + 20), (40, 40, 40))
for i, t in enumerate(tiles): s.paste(t, ((i % 3) * 1280, (i // 3) * 980))
s.save(out); tr = np.array(track)
print("steel level (left, right, top, bottom): min", tr.min(0).round(1), "max", tr.max(0).round(1), "biggest step a frame", np.abs(np.diff(tr, axis=0)).max(0).round(2))
