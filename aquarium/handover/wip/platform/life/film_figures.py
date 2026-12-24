"""The figures the notes took from film, measured on ours. python film_figures.py cast SECONDS [seed]"""
import sys
sys.path.insert(0, "aquarium/handover/wip/platform/life")
import numpy as np, real
cast, secs = sys.argv[1], float(sys.argv[2])
w = real.World(cast, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
l = w.life
for _ in range(60 * 15):
    w.step()
rows = []
for k in range(int(secs * 10)):
    for _ in range(6):
        w.step()
    room = l.room_at(0, np.array([l.snout(i) for i in range(l.n)]))
    rows.append(np.stack([np.degrees(np.arcsin(l.fwd[:, 1])), room, np.linalg.norm(l.vel, axis=1) / l.L, l.X[:, 1], l.room_at(0, w.b.X), np.array([o in ("browse", "graze") for o in l.on]), l.work > 0], 1))
R = np.array(rows)                                                        # time, animal, (nose, mouth's room, speed, height, room, at it, working)
at = R[:, :, 6] > 0
q = lambda v: np.percentile(v, [10, 50, 90]).round(2) if len(v) else None                                                        # noqa: E731
print(cast, f"{secs:.0f} s, {l.n} animals")
print(" at a surface, share of time", at.mean().round(2), " nose, degrees (10, 50, 90%)", q(R[at][:, 0]), " mouth off it, cm", q(R[at][:, 1] * 100))
runs = []
for i in range(l.n):
    e = np.flatnonzero(np.diff(np.r_[0, at[:, i], 0]))
    runs += list((e[1::2] - e[::2]) / 10)
print(" one spell there, s", q(np.array(runs)), len(runs))
off = ~at
print(" speed when not there, lengths a second", q(R[off][:, 2]), " still (under 0.15)", (R[:, :, 2] < .15).mean().round(2), " under 0.3", (R[:, :, 2] < .3).mean().round(2))
b = w.S.box[0]
print(" height, share of the water", q((R[:, :, 3].ravel() - b[2]) / (b[3] - b[2])), " within 10 cm of something", (R[:, :, 4] < .10).mean().round(2), " nose while hanging", q(R[off & (R[:, :, 2] < .2)][:, 0]))
