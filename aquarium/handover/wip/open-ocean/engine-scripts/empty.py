"""The scene's own world, six seeds of 200 s: what share of the school each TV has in its picture, how it turns, and every shark's rush."""
import numpy as np
from aquarium.tools import open_ocean_engine as E, scene_glb as G
from aquarium.service import panes
W = {k: v for k, v in panes.panes(**G.eye(G.scene_file("open-ocean"))).items() if k in ("north-screen", "south-screen")}
def inside(p, f):
    eye, mid = np.array(f["eye"]), np.array(f["mid"]); d = p - eye; k = (mid[2] - eye[2]) / np.minimum(d[:, 2], -.01); q = eye + d * k[:, None] - mid
    return (np.abs(q[:, 0]) < f["width"] / 2) & (np.abs(q[:, 1]) < f["width"] * 9 / 32) & (d[:, 2] < -.5)
tot = []
for seed in range(2, 6):
    w = E.world(seed); s = 0; a = []
    while w.t < 200:
        w.step()
        if w.t >= s:
            s += 1; t = w.report()["school"]["turning"]; sh = w.sharks.all; pos = np.array([x.pos for x in sh]); sees = [inside(pos, f) for f in W.values()]
            a.append([inside(w.school.p, f).mean() for f in W.values()] + [abs(t) > .5])
            for i, x in enumerate(sh):
                if x.rush: print("  rush seed %d s %3d" % (seed, s), "shark", i, "north %.2f south %.2f" % tuple(a[-1][:2]), "seen", *("NS"[j] for j in (0, 1) if sees[j][i]), "turning %.2f" % t, "from the school %.1f, deep in %.1f" % (np.linalg.norm(w.school.p - x.pos, axis=1).min(), -x.pos[2]), flush=True)
    a = np.array(a, float); tot.append(a)
    print("seed", seed, w.school.n, *("%s under a tenth %.0f %%, under a third %.0f %%, middle %.2f;" % (k, 100 * (a[:, j] < .1).mean(), 100 * (a[:, j] < .33).mean(), np.median(a[:, j])) for j, k in enumerate(W)), "both under a tenth %.0f %%, milling %.0f %%" % (100 * (a[:, :2] < .1).all(1).mean(), 100 * a[:, 2].mean()), flush=True)
a = np.concatenate(tot); print("ALL", *("%s %.1f %% under a tenth, %.1f %% under a third;" % (k, 100 * (a[:, j] < .1).mean(), 100 * (a[:, j] < .33).mean()) for j, k in enumerate(W)), "both %.1f %%" % (100 * (a[:, :2] < .1).all(1).mean()))
