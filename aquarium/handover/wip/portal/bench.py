"""bench.py <layers folder>: GPU and CPU time, memory, pixels touched, and how steady the steel is under a noisy still."""
import sys, os, time
from _back import FIRST, NOON, REEF
import numpy as np, cupy as cp
from PIL import Image
from stream_service.plugins._lib.portal import Portal
folder = sys.argv[1]
b = np.asarray(Image.open(NOON).convert("RGB").resize((3840, 2160)))
a0 = cp.asarray(np.dstack([b, np.full(b.shape[:2], 255, np.uint8)])); a = a0.copy()
s = cp.cuda.get_current_stream()
for w, h in ((3840, 2160), (2560, 1440), (1920, 1080)):
    t = time.perf_counter(); p = Portal(cp, folder, w, h, 0); t = time.perf_counter() - t
    f = a[:h, :w].copy()
    for _ in range(20): p.apply(f, 1 / 60)
    s.synchronize(); ts = []
    for _ in range(300):
        e0, e1 = cp.cuda.Event(), cp.cuda.Event(); s.record(e0); p.apply(f, 1 / 60); s.record(e1); s.synchronize(); ts.append(cp.cuda.get_elapsed_time(e0, e1))
    c = time.perf_counter()
    for _ in range(200): p.apply(f, 1 / 60)
    c = (time.perf_counter() - c) / 200; s.synchronize()
    print(w, h, "setup %.2f s" % t, "gpu ms med %.3f p95 %.3f" % (np.median(ts), np.percentile(ts, 95)), "MB %.1f" % (p.bytes / 1e6), "cpu us %.0f" % (c * 1e6), "px", p.n, flush=True)
    p.close()
# what is touched, and flicker under a still picture with pixel noise
p = Portal(cp, folder, 3840, 2160, 0); a = a0.copy(); p.apply(a, 1 / 60)
d = (a != a0).any(-1); print("changed %.2f%%" % (100 * float(d.mean())), "outside the 112 px border:", int(d[112:-112, 112:-112].sum()))
rng = np.random.default_rng(1); edge = []
for k in range(40):
    n = cp.asarray(rng.integers(-6, 7, a0.shape[:2] + (1,)), cp.int16); f = cp.clip(a0.astype(cp.int16) + n, 0, 255).astype(cp.uint8)
    p.apply(f, 1 / 60); edge.append(cp.asnumpy(f[1040:1120, :22, :3]).astype(float))
e = np.stack(edge); print("steel, still picture with +-6 noise: max change frame to frame", np.abs(np.diff(e, axis=0)).max(), "codes; mean level", e.mean((0, 1, 2)))
