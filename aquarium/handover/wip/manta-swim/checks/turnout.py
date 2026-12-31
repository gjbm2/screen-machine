"""What it takes to turn away from a wall, measured: from a settled cruise it is asked for its hardest turn; for a wall it was heading at by
each angle, how far further towards the wall its middle went before it was going away (metres). Then the same upwards from a dive (the sand)
and downwards from a climb (the surface), beating and with the wings held. Usage: turnout.py [turn rad/s]"""
import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
most = .33
dives = [-.2, -.35, -.5, .2, .35, .5, .35]; rest = [False] * 6 + [True]
n = 4 + len(dives); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; t0 = float(sys.argv[1]) if len(sys.argv) > 1 else 24.0; t1 = t0 + 12; log = []
for i in range(int(64 / dt)):
    t = i * dt
    if t >= t0: mo.turn[:4] = most; mo.speed[1] = 1.4 * mo.u0[1]; mo.spin[2] = 1; mo.spin[3] = 1; mo.speed[3] = .0
    if t >= t0 - 12 and t < t0: mo.speed[3] = .0; mo.glide[3] = True
    if t >= t0: mo.glide[3] = False
    for k, d in enumerate(dives):
        mo.climb[4 + k] = d if t0 <= t < t1 else (0 if t < t0 else -.3 * np.sign(d)); mo.glide[4 + k] = rest[k] and t >= t1
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]
    log.append(np.concatenate([sw.X.copy(), np.stack([np.arctan2(fwd[:, 0], -fwd[:, 2]), mo.pitch, mo.u], 1)], 1))
log = np.array(log); i0, i1 = int(t0 / dt), int(t1 / dt)
for j, what in ((0, "at cruise"), (1, "asking 1.4 times its cruise as it turns"), (2, "by one wing (the turn on the spot) from its cruise"), (3, "by one wing from a glide that had nearly stopped")):
    q = log[i0:, j]; h0 = q[0, 3]; f0 = np.array([np.sin(h0), -np.cos(h0)]); side = np.array([-np.cos(h0), -np.sin(h0)])       # ahead, and to its left
    d = (q[:, [0, 2]] - q[0, [0, 2]]); head = np.unwrap(q[:, 3]) - h0
    print("turn asked %.2f rad/s %s (speed %.2f): heading after 2, 4, 6, 8, 12 s: %s deg" % (most, what, q[0, 5], " ".join("%.0f" % np.degrees(head[int(s / dt)]) for s in (2, 4, 6, 8, 12))))
    for ang in (15, 30, 45, 60, 75, 90):
        a = np.radians(ang); nrm = np.sin(a) * f0 + np.cos(a) * side                   # into a wall on its left that it meets at this angle
        dep = d @ nrm; k = int(np.argmax(dep[: int(30 / dt)]))
        print("   wall met at %2d deg: goes %.2f m further in, over %.1f s" % (ang, dep[k], k * dt))
for k, dv in enumerate(dives):
    q = log[i1:, 4 + k]; y = q[:, 1] - q[0, 1]; way = -np.sign(dv)
    kk = int(np.argmax(-way * y[: int(25 / dt)]))
    print("%s at %+.0f deg (it had reached %+.0f, speed %.2f), then asked %+.0f%s: goes %.2f m further %s, over %.1f s" % ("dive" if dv < 0 else "climb", np.degrees(dv), np.degrees(q[0, 4]), q[0, 5],
          np.degrees(.3 * way), " and wings held" if rest[k] else "", abs(y[kk]), "down" if dv < 0 else "up", kk * dt))
