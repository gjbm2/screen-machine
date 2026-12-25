"""A rise to breathe filmed from the side: a still camera 3 m to the side of the rise, level with its middle, 12 frames at 4 a second (mend.md, Round 2).
The film to put it beside: its 0:44.9, a glide up at a few degrees.

    SCENE_FILM_SS=1 aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_rise_side SEED AT SECONDS OUT.jpg [N]       # the Nth rise after 1.5 s under, 0.8 s up
"""
import sys
import numpy as np
from aquarium.service.world.penguins import World
from aquarium.tools import kept, penguins_film as PF
seed, at, secs, out = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
want = int(sys.argv[5]) if len(sys.argv) > 5 else 0
w = kept.world_at(World, at, seed)
tp = PF.record(w, secs, 30)
mode = np.array([[int(d.rsplit("/", 1)[1]) for d in row] for row in tp.does])
found = []
for i in range(mode.shape[1]):
    up, k = mode[:, i] == 2, 0
    while k < len(up):
        if up[k]:
            j = k
            while j < len(up) and up[j]:
                j += 1
            if j - k >= 24 and k > 45 and (mode[k - 45:k, i] == 1).all() and j + 30 < len(up):
                found.append((i, k, j))
            k = j
        else:
            k += 1
if len(found) <= want:
    raise SystemExit(f"only {len(found)} rises")
i, k, j = found[want]
b = tp.b
t0 = tp.t[k] - tp.t[0]
mid = (b.X[k, i] + b.X[j, i]) / 2
along = (b.X[j, i] - b.X[k, i]) * [1, 0, 1]
along /= max(np.linalg.norm(along), 1e-6)
right = np.array([-along[2], 0, along[0]])
n = PF.Near(tp, i, k)
cam_at = mid + right * 3.0
cam_at[1] = mid[1]
old = n.cam
n.cam = PF.M.Camera(cam_at, (480, 270), np.radians(50), old.floor, old.top)
n.cam.skin = old.skin
n.cam.pane(mid)
tiles = []
for q in range(12):
    f = int(np.argmin(np.abs(tp.t - tp.t[k] + .5 - q / 4)))
    tiles.append(PF.label(n.picture(f), f"bird {i}  {tp.t[f] - tp.t[0]:.2f} s  {tp.does[f][i]}  y {b.X[f, i, 1]:+.2f}"))
PF.M.sheet(tiles, 4, out)
print(f"bird {i}: rise {t0:.2f} s for {(j - k) / 30:.2f} s, from y {b.X[k, i, 1]:+.2f} to {b.X[j, i, 1]:+.2f} over {np.linalg.norm((b.X[j, i] - b.X[k, i]) * [1, 0, 1]):.2f} m; {out}")
