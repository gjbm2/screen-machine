"""Second by second, three worlds: how much of the school and which shark each TV shows, and when a shark rushes."""
import sys, numpy as np
sys.path.insert(0, "/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine")
import pinned; from pinned import E
from aquarium.service import panes; from aquarium.tools import scene_glb as G
W = panes.panes(**G.eye(G.scene_file("open-ocean")))
def inside(p, f):
    eye, mid = np.array(f["eye"]), np.array(f["mid"]); d = p - eye; k = (mid[2] - eye[2]) / np.minimum(d[:, 2], -.01)
    q = eye + d * k[:, None] - mid
    return (np.abs(q[:, 0]) < f["width"] / 2) & (np.abs(q[:, 1]) < f["width"] * 9 / 32) & (d[:, 2] < -.5)
for seed in (1, 2, 3):
    w = E.world(seed); s = 0
    while w.t < 200:
        w.step()
        if w.t >= s:
            s += 1
            r = w.report()["school"]; sh = np.array([a.pos for a in w.sharks.all])
            print(seed, "%3d" % s, *("%s %.2f %s" % (n[0], inside(w.school.p, f).mean(), "".join("S" if x else "." for x in inside(sh, f))) for n, f in W.items()),
                  "order %.2f turning %.2f" % (r["order"], r["turning"]), "sharks", *("%s%.1f/%.1f" % ("RUSH " if a.rush else "", np.linalg.norm(a.pos - w.school.p, axis=1).min(), -a.pos[2]) for a in w.sharks.all), flush=True)
