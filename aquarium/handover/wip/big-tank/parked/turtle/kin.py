import numpy as np
from aquarium.tools import bigtank_turtle as T
ph = np.linspace(0, 1, 25)[:-1]
d, e, tw = T.beat(ph)
dn = d / np.linalg.norm(d, axis=1, keepdims=True)
print("phase  out    up    aft   |d|  elev(deg) sweep(deg) twist(deg)   tip y   tip z")
for p, q, n, t in zip(ph, dn, np.linalg.norm(d, axis=1), tw):
    line, C, N = T._flipper(p, 1.0, 0.0)
    print("%.3f %5.2f %5.2f %5.2f %5.2f %7.1f %7.1f %7.1f     %6.3f %6.3f" % (p, q[0], q[1], q[2], n, np.degrees(np.arcsin(q[1])), np.degrees(np.arctan2(q[2], q[0])), np.degrees(t), line[-1, 1], line[-1, 2]))
# speeds of the flipper at 0.7 reach
dt = 1e-3
for p in (0.05, .1, .15, .2, .25, .3, .4, .5, .6, .7, .8, .9):
    a = T._flipper(p, 1, 0); b = T._flipper(p + dt, 1, 0)
    i = 22
    v = (b[0][i] - a[0][i]) / (dt * T.BEAT)
    print("phase %.2f  R=%.2f  vel out %.2f up %.2f aft %.2f m/s | chord dir (toward hind edge) %s  normal %s" % (p, T.R[i], *v, np.round(a[1][i], 2), np.round(a[2][i], 2)))
