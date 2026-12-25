"""Is it steered smoothly? Lone mantas cruising in the coming room, no dodging: what each asks of its body and what its wings' steering does, every step. The most
each changes in a second, the most that change itself changes (the second derivative: a jump from one step to the next shows as thousands), how often a wing's
control runs flat out at its rate limit, and how far a turn goes past the one asked for.
Usage: smooth.py [seconds] [n] [seed]       DODGE=1: with stress.py's dodges"""
import os, sys, numpy as np
from aquarium.service.world.bigtank import _on_ring
from aquarium.tools import bigtank_manta_swim as MS, bigtank_tank
T, n, seed = float(sys.argv[1]) if len(sys.argv) > 1 else 150, int(sys.argv[2]) if len(sys.argv) > 2 else 4, int(sys.argv[3]) if len(sys.argv) > 3 else 1
tank = {"floor": bigtank_tank.panes()[1], "surface": 3.35, "glass": [-6, 6]}; rng = np.random.default_rng([seed, 7]); ms = []
for j in range(n):
    sense, span = (1, -1)[j % 2], (3.0, 2.4)[j // 2 % 2]; pos, yaw = _on_ring(MS.LAPS, 1.0, 2 * np.pi * (j * .618 % 1), sense, float(rng.uniform(0, 1)))
    m = MS.SwimManta(pos, yaw, span, sense, pos[1], .78 if span == 3 else .70, "reef"); m.room = (-11.75, 11.75, -22.5); ms.append(m)
w = MS.Water(ms, tank, seed); wg = w.wings; N = int(T * 60)
names = ["asks: turn", "asks: climb", "asks: roll", "wings: one wider than the other", "wings: twist together (pull)", "wings: twist apart (roll)", "beat Hz", "stroke's size", "body: turns, rad/s", "body: climbs, rad/s"]
D = np.zeros((N, n, len(names)))
for i in range(N):
    for m in ms: m.step(1 / 60)
    w.step(1 / 60); X = w.swim.xi
    for j, m in enumerate(ms):
        R = w.swim.R[j]
        D[i, j] = m.want[0], m.want[2], m.want[3], .5 * (wg.left[j] - wg.right[j]), wg.pitch_trim[j], wg.roll_trim[j], w.motor.S["hz"][j], .5 * (wg.left[j] + wg.right[j]), -X[j, 4], X[j, 3:] @ R[:, 0]
D = D[600:]; d1 = np.diff(D, axis=0) * 60; d2 = np.diff(d1, axis=0) * 60
print("%d mantas x %.0f s, seed %d. Largest: value | change a second | change of that a second (99.9 %% of the time under)" % (n, T, seed))
for k, name in enumerate(names):
    v, a, b = np.abs(D[..., k]), np.abs(d1[..., k]), np.abs(d2[..., k]); lim = a.max()
    print("  %-32s %5.2f | %7.2f | %8.1f (%7.2f) | at its fastest %.2f%% of the time" % (name, v.max(), lim, b.max(), np.percentile(b, 99.9), 100 * (a > .98 * lim).mean() if lim else 0))
