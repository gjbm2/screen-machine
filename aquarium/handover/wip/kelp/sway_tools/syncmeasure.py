"""How much of a picture moves together: optical flow on a grid of cells, then the correlation of cells' sideways velocity by their distance apart,
and each cell's dominant period. Usage: syncmeasure.py VIDEO [--crop l,t,r,b shares] [--start s] [--secs s] [--label name]"""
import argparse
import json

import cv2
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--crop", default="0,0,1,1")
ap.add_argument("--start", type=float, default=0)
ap.add_argument("--secs", type=float, default=40)
ap.add_argument("--fps", type=float, default=10)
ap.add_argument("--label", default="")
ap.add_argument("--grid", default="12,8")
a = ap.parse_args()
cap = cv2.VideoCapture(a.video)
vf = cap.get(cv2.CAP_PROP_FPS)
cap.set(cv2.CAP_PROP_POS_MSEC, a.start * 1000)
l, t, r, b = map(float, a.crop.split(","))
gx, gy = map(int, a.grid.split(","))
frames, k, step = [], 0, vf / a.fps
nxt = 0.0
while len(frames) < a.secs * a.fps:
    ok, f = cap.read()
    if not ok:
        break
    if k >= nxt:
        H, W = f.shape[:2]
        f = f[int(t * H):int(b * H), int(l * W):int(r * W)]
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        g = cv2.resize(g, (320, int(320 * g.shape[0] / g.shape[1])), interpolation=cv2.INTER_AREA)
        frames.append(g)
        nxt += step
    k += 1
n = len(frames)
h, w = frames[0].shape
U = np.zeros((n - 1, gy, gx))
V = np.zeros((n - 1, gy, gx))
for i in range(n - 1):
    fl = cv2.calcOpticalFlowFarneback(frames[i], frames[i + 1], None, 0.5, 3, 15, 3, 5, 1.2, 0)
    for y in range(gy):
        for x in range(gx):
            c = fl[y * h // gy:(y + 1) * h // gy, x * w // gx:(x + 1) * w // gx]
            U[i, y, x], V[i, y, x] = c[..., 0].mean(), c[..., 1].mean()
# use the dominant motion axis per film (sideways or up-down), the one with more energy
E = (U ** 2).mean(), (V ** 2).mean()
M = U if E[0] >= E[1] else V
X = M.reshape(n - 1, -1)
act = X.std(0)
keep = act > 0.25 * np.median(act[act > 0]) if (act > 0).any() else act > 0
X = X[:, keep] - X[:, keep].mean(0)
pos = np.array([(x / gx, y / gy * h / w) for y in range(gy) for x in range(gx)])[keep]
C = np.corrcoef(X.T)
iu = np.triu_indices(len(X.T), 1)
d = np.linalg.norm(pos[iu[0]] - pos[iu[1]], axis=1)
bins = [0, 0.12, 0.25, 0.4, 0.6, 1.5]
by = {f"{bins[j]:.2f}-{bins[j + 1]:.2f}": round(float(np.mean(C[iu][(d >= bins[j]) & (d < bins[j + 1])])), 3) if ((d >= bins[j]) & (d < bins[j + 1])).any() else None for j in range(len(bins) - 1)}
# dominant period per cell
F = np.abs(np.fft.rfft(X * np.hanning(len(X))[:, None], axis=0))
fr = np.fft.rfftfreq(len(X), 1 / a.fps)
okf = (fr > 0.05) & (fr < 2.0)
dom = 1 / fr[okf][np.argmax(F[okf], axis=0)]
# high-frequency share: energy above 0.5 Hz (flutter) over all
hi = (F[fr > 0.5] ** 2).sum(0) / np.maximum((F[fr > 0.05] ** 2).sum(0), 1e-9)
# lag of each cell vs the mean signal, by cross-correlation peak within +-3 s
m = X.mean(1)
lags = []
for j in range(X.shape[1]):
    cc = np.correlate(X[:, j], m, "full")[len(m) - 1 - int(3 * a.fps):len(m) + int(3 * a.fps)]
    lags.append((np.argmax(cc) - int(3 * a.fps)) / a.fps)
out = dict(label=a.label, axis="x" if E[0] >= E[1] else "y", frames=n, cells=int(keep.sum()), corr_mean=round(float(C[iu].mean()), 3),
           corr_by_distance=by, period_s_median=round(float(np.median(dom)), 2), period_s_iqr=[round(float(np.percentile(dom, 25)), 2), round(float(np.percentile(dom, 75)), 2)],
           flutter_share=round(float(np.median(hi)), 3), lag_s_sd=round(float(np.std(lags)), 2))
print(json.dumps(out))
