"""dart.py FOLDER: a startled trevally in open water: bend as far as it can to one side, then one hard stroke back, then beat away. How far round, how
soon, how fast, for a few shapes of it"""
import sys, numpy as np
from load import load
load(sys.argv[1]); from aquarium.tools import bigtank_jack_swim as JS
from aquarium.service.world import swim as W
def go(v0, hold, back, rate, most, hz, sweep=1.0, stroke=None):
    p, sp, w, m = JS.alone(speed=v0); DT = 1 / 60; who = np.arange(1); log = []; m.speed[:] = v0
    for i in range(int(6 / DT)):                                    # settle at v0
        m.sense(w, who, DT); m.act(DT); w.step(DT)
    y0 = None; m.bend_rate, m.bend_most = rate, most
    for i in range(int(2.0 / DT)):
        t = i * DT; m.sense(w, who, DT); v = m.vel[0]; yaw = np.arctan2(v[0], -v[2]); f = m.fwd[0]; nose = np.arctan2(f[0], -f[2])
        if y0 is None: y0, n0 = yaw, nose
        log.append((t, np.degrees((yaw - y0 + np.pi) % (2 * np.pi) - np.pi), np.degrees((nose - n0 + np.pi) % (2 * np.pi) - np.pi), float(m.u[0]), float(sp.bend[0]), *w.X[0]))
        m.speed[:] = 1.8 * .5; m.urgent[:] = 1.0
        want = most if t < hold else -back if t < hold + .12 else 0.0
        m.turn[:] = 0; m.act(DT)
        # the bend itself, eased by its own inertia, in place of the motor's
        go.s = 0.0 if i == 0 else go.s; b = getattr(go, "b", 0.0) if i else float(sp.bend[0]); soft = .035
        go.s = np.clip(go.s + ((want - b) / soft ** 2 - 2 * go.s / soft) * DT, -rate, rate); go.b = b + go.s * DT; sp.bend[:] = go.b
        sp.amp[:] = sweep if t > hold else .3; sp.shape(); w.step(DT)
    a = np.array(log); k = lambda t: a[int(t / DT)]
    turned = np.abs(np.degrees(np.unwrap(np.radians(a[:, 1])))); half = a[np.argmax(turned > 45), 0]
    X = a[:, 5:8]; e = np.linalg.norm(X - X[0], axis=1)
    return f"v0 {v0:.1f} hold {hold:.2f} back {back:.1f} rate {rate:4.1f} most {most:.1f}: path turned at .2/.4/.6/.8/1.2 s " + " ".join(f"{k(t)[1]:4.0f}" for t in (.2, .4, .6, .8, 1.2)) + "  nose " + " ".join(f"{k(t)[2]:4.0f}" for t in (.2, .4, .6, .8, 1.2)) + "  speed " + " ".join(f"{k(t)[3]:.2f}" for t in (.2, .4, .6, .8, 1.2)) + f"  45 degrees after {half:.2f} s; gone {e[int(.6 / DT)]:.2f} m in .6 s"
for v0 in (.3, .6, .9):
    for hold, back in ((2.0, 0.), (.2, 0.), (.3, 0.), (.3, .6), (.4, .3)):
        print(go(v0, hold, back, 9., 1.3, 6.), flush=True)
    print(go(v0, .3, .3, 16., 1.3, 6.), flush=True)
    print(go(v0, .3, .3, 16., 2.2, 6.), flush=True)
