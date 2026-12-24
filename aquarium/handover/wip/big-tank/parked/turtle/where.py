import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
p, b, w, m = TS.alone()
at = b.at[0] if hasattr(b, "at") and np.ndim(b.at) > 1 else np.arange(TS.PER)
names = ["shell"] * 7 + ["head"] + ["foreL"] * 8 + ["foreR"] * 8 + ["hind"] * 4
for ph, held in ((T.GLIDE_AT, 1.0), (.1, 0.0), (.25, 0.0), (.5, 0.0), (.8, 0.0)):
    b.phase[:] = ph; b.held[:] = held; b.look[:] = 0; b.shape()
    r = p.r[at]; mu = p.mu[at]; cm = (r * mu[:, None]).sum(0) / mu.sum()
    print("phase %.2f held %.0f: mass centre z %+.3f y %+.3f | fore strips z (root to tip):" % (ph, held, cm[2], cm[1]), np.round(r[16:24, 2], 2), "x", np.round(r[16:24, 0], 2), "y", np.round(r[16:24, 1], 2))
print("head z", np.round(p.r[at][7], 2), "hind z", np.round(p.r[at][24:, 2], 2), "shell z", np.round(p.r[at][:7, 2], 2))
print("mu", np.round(p.mu[at], 1)); print("ln", np.round(p.ln[at], 1))
