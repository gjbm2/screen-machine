"""How smoothly the wings go into and out of a rest, a change of speed and of size: the largest change in beat rate a second, and the largest
acceleration of a wing's end (in the body's own axes) through each, against that of a plain stroke. And the slip sideways through a turn."""
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
what = ("plain stroke", "rest begins", "rest ends", "slower, .8 to .4", "faster, .4 to .8", "hard turn"); n = 24; which = np.repeat(np.arange(6), 4)
p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; N = int(48 / dt); tip, rate, at, slip = np.zeros((N, n, 3)), np.zeros((N, n)), np.zeros((N, n)), np.zeros((N, n))
T = np.tile([30, 30.6, 31.2, 31.8], 6)
for i in range(N):
    t = i * dt; on = t >= T
    mo.glide[:] = np.where(which == 1, on, np.where(which == 2, (t >= T - 5) & ~on, 0)); mo.speed[:] = np.where(which == 3, np.where(on, .4, .8), np.where(which == 4, np.where(on, .8, .4), .78)); mo.turn[:] = np.where((which == 5) & on, .33, 0)
    mo.sense(sw, who, dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    tip[i] = wg.tip[:, 0]; rate[i] = mo.hz * mo.run; slip[i] = np.einsum("fi,fi->f", sw.xi[:, :3], sw.R[:, :, 0])
acc = np.linalg.norm(np.diff(tip, 2, axis=0), axis=2) / dt ** 2; dr = np.abs(np.diff(rate, axis=0)) / dt
print("%-18s %14s %22s %30s" % ("", "rate Hz/s most", "wing end m/s2 most", "slip: over .10 m/s % | most"))
for k, w in enumerate(what):
    c = [slice(int(T[j] / dt) - 30, int(T[j] / dt) + 480) for j in range(4 * k, 4 * k + 4)]; J = range(4 * k, 4 * k + 4)
    print("%-18s %14.3f %22.2f %18.0f | %.2f" % (w, max(dr[a, j].max() for a, j in zip(c, J)), max(acc[a, j].max() for a, j in zip(c, J)), 100 * np.mean([(np.abs(slip[a, j]) > .1).mean() for a, j in zip(c, J)]), max(np.abs(slip[a, j]).max() for a, j in zip(c, J))))
