"""Does the flippers' trim change the default world? The test's own run, its first 45 s, with the trim and without."""
import sys
import numpy as np
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_turtle as T
VIEWS = [{"eye": [x - .9, -.07, 2.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]
if sys.argv[1] == "none": T.TRIM = (0.0, 0.0)
w = B.World(None, 5, VIEWS); touch = (9.0, None)
for n in range(45 * 60):
    w.step()
    if n % 15 == 0:
        hulls = [a.hull()[:, :3] for a in w.animals]
        for i in range(len(hulls)):
            for j in range(i + 1, len(hulls)):
                if np.linalg.norm(w.animals[i].pos - w.animals[j].pos) < 4.5:
                    d = cKDTree(hulls[i]).query(hulls[j])[0].min()
                    if d < touch[0]: touch = (d, (w.kind[i]["name"], w.kind[j]["name"], round(w.t, 1)))
t = [a for a in w.animals if getattr(a, "kind", "") == "turtle"][0]
print(sys.argv[1], "trim: nearest %.4f m %s; turtle at %s yaw %.6f" % (touch[0], touch[1], np.round(t.pos, 5), t.yaw))
