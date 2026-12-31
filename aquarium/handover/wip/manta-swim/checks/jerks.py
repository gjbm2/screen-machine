"""Where a cruising manta's body is jerked: the instants its turning speeds up or slows down most from one step to the next, with what was happening then.
Usage: jerks.py [seconds] [n] [seed]"""
import sys, numpy as np
from aquarium.service.world.bigtank import _on_ring
from aquarium.tools import bigtank_manta_swim as MS, bigtank_tank
T, n, seed = float(sys.argv[1]) if len(sys.argv) > 1 else 150, int(sys.argv[2]) if len(sys.argv) > 2 else 4, int(sys.argv[3]) if len(sys.argv) > 3 else 1
tank = {"floor": bigtank_tank.panes()[1], "surface": 3.35, "glass": [-6, 6]}; rng = np.random.default_rng([seed, 7]); ms = []
for j in range(n):
    sense, span = (1, -1)[j % 2], (3.0, 2.4)[j // 2 % 2]; pos, yaw = _on_ring(MS.LAPS, 1.0, 2 * np.pi * (j * .618 % 1), sense, float(rng.uniform(0, 1)))
    m = MS.SwimManta(pos, yaw, span, sense, pos[1], .78 if span == 3 else .70, "reef"); m.room = (-11.75, 11.75, -22.5); ms.append(m)
w = MS.Water(ms, tank, seed); LOG = [];  N = int(T * 60); W3 = np.zeros((N, n, 3)); K = []
for i in range(N):
    for m in ms: m.step(1 / 60)
    w.step(1 / 60); W3[i] = np.einsum("nij,ni->nj", w.swim.R, w.swim.xi[:, 3:])
    S = w.motor.S
    LOG.append(np.stack([S["hold"], S["ease"], w.wings.held, w.wings.phase % 1, S["size"], S["swing"], w.wings.pitch_trim, w.wings.roll_trim, w.wings.alpha.reshape(n, -1)[:, :MS.STRIPS + 1].max(1), w.wings.alpha.reshape(n, -1)[:, MS.STRIPS + 1:].max(1)], 1).copy())
    K.append([(ms[j].want[0], bool(ms[j].want[4]), float(np.atleast_1d(w.press)[j]) if np.size(w.press) == n else float(np.max(w.press)), S["uq"][j], S["hz"][j], S["bend"][j], S["roll_trim"][j] if "roll_trim" in S.dtype.names else w.wings.roll_trim[j], w.wings.pitch_trim[j], ms[j].walled, np.degrees(ms[j].bank), S["run"][j]) for j in range(n)] if hasattr(S, "dtype") and S.dtype.names else
             [(ms[j].want[0], bool(ms[j].want[4]), float(np.max(w.press)), S["uq"][j], S["hz"][j], S["bend"][j], w.wings.roll_trim[j], w.wings.pitch_trim[j], ms[j].walled, np.degrees(ms[j].bank), S["run"][j]) for j in range(n)])
A = np.diff(W3, axis=0) * 60; J = np.abs(np.diff(A, axis=0)) * 60
for ax, name in enumerate(("pitch", "yaw", "roll")):
    a = J[600:, :, ax]; print("%s: change of the turning's push a second: 50 %% %.1f  99 %% %.1f  99.9 %% %.1f  most %.1f; largest one-step change of rate %.3f rad/s" % (name, *np.percentile(a, [50, 99, 99.9]), a.max(), np.abs(A[600:, :, ax]).max() / 60))
T3 = []
print("the worst yaw instants (one a second at most): t manta | jerk | asked glide press u hz bend twist_apart twist_together wall bank run")
a = J[..., 1].copy(); a[:600] = 0
for _ in range(16):
    i, j = np.unravel_index(a.argmax(), a.shape); v = a[i, j]; a[max(i - 60, 0):i + 60, j] = 0
    T3.append((i, j)); print("%6.2f m%d | %6.1f | %s" % (i / 60, j, v, " ".join("%.3f" % float(x) for x in K[i + 1][j])))
for i, j in T3[1:5]:
    print("--- m%d around %.2f: t | yaw push (rad/s2) pitch roll | hold ease held beat size swing pull twist | steepest section left right" % (j, i / 60))
    for q in range(i - 5, i + 7): print("%7.3f | %6.2f %6.2f %6.2f | %s" % (q / 60, A[q, j, 1], A[q, j, 0], A[q, j, 2], " ".join("%6.3f" % x for x in LOG[q + 1][j])))
