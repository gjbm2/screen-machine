import time, numpy as np
from aquarium.service.world import swim as W
from aquarium.tools import bigtank_turtle_swim as TS
from aquarium.service.tests import turtle_plain as P

def pair(Body, Rx):
    p = W.Pieces(np.repeat(np.arange(2), TS.PER))
    b = Body(p, slice(0, 2 * TS.PER), 2, [1.0, .8])
    yaw = np.radians(200)
    A = np.array([[np.cos(yaw), 0, np.sin(yaw)], [0, 1, 0], [-np.sin(yaw), 0, np.cos(yaw)]])
    w = W.Swim(p, [[0, -1.4, -3.0], [2.0, 3.0, -.9]], [np.eye(3), A], sink=np.zeros(2), righting=b.mass * W.G * TS.METACENTRE * b.L)
    w.start(np.array([[0, 0, -.3], -A[:, 2] * .3]))
    return p, b, w, Rx(b)

def script(m, k):
    t = k / 60
    m.turn[:] = (.3 * np.sin(t * .9), -.5 if 3 < t < 6 else .1)
    m.climb[:] = (-.3 if t < 2 else .2, .35 * np.cos(t * .7))
    m.speed[:] = (.36, .30)
    m.fold[0] = (0, .8) if 4 < t < 7 else (0, 0)
    m.settle[0] = t > 7.5
    m.breathe[1] = 6.5 < t < 8.5
    m.hang[1] = t > 9
    m.calm[0] = t > 9
    m.gaze[0] = (.3 * np.sin(t), .1)
    m.lift[1] = .4 if t < 1 else 0

a, b = pair(TS.Turtle, TS.Reflex), pair(P.Turtle, P.Reflex)
worst, touched = {}, [0, 0, 0]
who = np.arange(2)
for k in range(600):
    for (p, body, w, m) in (a, b):
        script(m, k)
        m.sense(w, who, 1 / 60)
        m.act(1 / 60)
    pa, pb = a[3].push(-1.665, 3.35, -.10), b[3].push(-1.665, 3.35, -.10)
    for name, x, y in [("push", pa, pb), ("r", a[0].r, b[0].r), ("t", a[0].t, b[0].t), ("n", a[0].n, b[0].n), ("b", a[0].b, b[0].b), ("ln", a[0].ln, b[0].ln),
                       ("X", a[2].X, b[2].X), ("R", a[2].R, b[2].R), ("xi", a[2].xi, b[2].xi), ("look", a[1].look, b[1].look), ("phase", a[1].phase, b[1].phase)]:
        worst[name] = max(worst.get(name, 0), float(np.abs(x - y).max()))
    touched[0] += bool(np.abs(pb[:TS.PER, 0]).max() > 0); touched[1] += bool(pb[TS.PER:, 2].min() < 0)
    a[2].step(1 / 60, push=pa); b[2].step(1 / 60, push=pb)
print({k: f"{v:.1e}" for k, v in worst.items()}); print("sand steps, glass steps", touched, "X", a[2].X.round(3), "low", a[3].low.round(3))
p, body, w, m = TS.alone()
for k in range(300):
    m.sense(w, [0], 1 / 60); m.act(1 / 60); w.step(1 / 60, push=m.push(-9, 9, 9))
t0 = time.perf_counter(); n = 3000; ts = np.zeros(4)
for k in range(n):
    t = time.perf_counter(); m.sense(w, who[:1], 1 / 60); t1 = time.perf_counter(); m.act(1 / 60); t2 = time.perf_counter(); f = m.push(-9, 9, 9); t3 = time.perf_counter(); w.step(1 / 60, push=f); t4 = time.perf_counter()
    ts += (t1 - t, t2 - t1, t3 - t2, t4 - t3)
print("ms a step: sense %.4f act+shape %.4f push %.4f core %.4f total %.4f" % (*(ts / n * 1e3), (time.perf_counter() - t0) / n * 1e3), "u", m.u)
