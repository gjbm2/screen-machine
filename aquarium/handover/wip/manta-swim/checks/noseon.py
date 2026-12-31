"""Mantas stopped at the glass, nose on, in every bad attitude: how long each takes to be swimming again 3 m off, and how long the walls pressed.
Usage: noseon.py [seconds] [trace,trace..]"""
import itertools, json, os, sys
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_behave as B, bigtank_tank
for k, v in json.loads(os.environ.get("SET", "{}")).items(): setattr(MS, k, v)
if os.environ.get("GAINS"): MS._GAINS.update(json.load(open(os.environ["GAINS"])))
T = float(sys.argv[1]) if len(sys.argv) > 1 else 45
tr = [int(v) for v in sys.argv[2].split(",")] if len(sys.argv) > 2 else []
floor = bigtank_tank.panes()[1]; tank = {"floor": floor, "surface": 3.35}
poses = list(itertools.product((180, 148, 115), (0, -40), (0, 45, -45), (floor + .7, .8)))
ms = []
for j, (yaw, pitch, bank, y) in enumerate(poses):
    m = MS.SwimManta(np.array([1.0, y, -1.0]), np.radians(yaw), 3.0, 1, .6, .78, "reef"); m.A = B.turn(np.radians(yaw), np.radians(pitch), np.radians(bank)); m.speed = .1
    m.room = (-11.75, 11.75, -22.5); ms.append(m)
w = MS.Water(ms, tank, 5); dt = 1 / 60; N = int(T / dt); free = [None] * len(ms); through = np.zeros(len(ms)); press = np.zeros(len(ms))
for i in range(N):
    for m in ms: m.step(dt)
    w.step(dt); press += (w.press > 1) * dt
    ends = w.swim.X[:, None, 2] + np.einsum("fj,fsj->fs", w.swim.R[:, 2], w.wings.tip.reshape(len(ms), -1, 3)); through = np.maximum(through, ends.max(1))
    for j, m in enumerate(ms):
        if free[j] is None and m.pos[2] < -3.0 and m.speed > .4: free[j] = i * dt
    for t in tr if i % 60 == 0 else ():
        m = ms[t]; s = w.motor.S[t]
        print("#%d %3d at %+.1f %+.2f %+.2f head %+4.0f u %.2f pitch %+3.0f bank %+4.0f off %.1f want %s | hz %.2f size %.2f lean %+.2f twist %+.2f pull %+.2f press %.0f" % (t, i / 60, *m.pos, np.degrees(m.yaw), m.speed,
              np.degrees(m.pitch), np.degrees(m.bank), m.off, " ".join("%+.2f" % float(v) for v in m.want), s["hz"], s["size"], s["lean"], w.wings.roll_trim[t], w.wings.pitch_trim[t], w.press[t]))
print("free %d of %d, half of them by %.0f s; pressed %.0f s each" % (sum(f is not None for f in free), len(ms), np.median([f if f is not None else 99 for f in free]), press.mean())); print("head pitch bank height | 3 m off and swimming after s | pressed s in all | a wing's end past the glass, m")
for q, f, p, t in zip(poses, free, press, through): print("%4d %4d %4d %+.1f | %s | %.1f | %+.2f" % (*q, "%.0f" % f if f is not None else "never", p, t))
