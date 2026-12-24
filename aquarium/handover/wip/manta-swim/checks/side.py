"""The manta side on. 1: how deep the drawn body is along its length, trunk and fin, from the mesh. 2: what a slip does to it: from a level cruise put
at each angle to its way, how it begins to turn (rad/s2, positive: back into its way, as an arrow) and to stop sliding, wings beating (evened over a
beat's eight places) and held; without the trunk and fin, and with. Usage: side.py"""
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M, bigtank_behave as B
P = np.asarray(B._coarse())[:, :3]; print("points", len(P), "x", P[:, 0].min().round(2), P[:, 0].max().round(2), "z", P[:, 2].min().round(2), P[:, 2].max().round(2)); near = np.abs(P[:, 0]) < .14
for z in np.arange(-.6, .75, .1):
    q = P[near & (np.abs(P[:, 2] - z) < .06)]
    if len(q): print("  %+.1f lengths behind the middle: %.3f deep (%+.3f to %+.3f)" % (z, np.ptp(q[:, 1]), q[:, 1].min(), q[:, 1].max()))
beta = np.radians([5, 10, 20, 30, 45]); n = len(beta) * 9; dt = 1 / 60
for what, keel, fin in (("wings only", 0, 0), ("trunk", 1, 0), ("trunk and fin", 1, 1), ("trunk and a fin half as high again", 1, 1.5)):
    p, wg, sw, mo = MS.alone(n=n); wg.keel = wg.keel * [1, keel]; wg.fin = wg.fin * [1, fin]; b = np.repeat(beta, 9); held = np.tile(np.r_[np.zeros(8), 1.], len(beta))
    wg.phase[:] = np.tile(np.r_[np.arange(8) / 8, 0], len(beta)); wg.held[:] = held; wg.left[:] = wg.right[:] = .85; wg.shape(); wg.steps = 1
    sw.start(np.stack([.78 * np.sin(b), 0 * b, -.78 * np.cos(b)], 1)); who = np.arange(n); v0 = sw.xi.copy()
    for _ in range(6):
        wg.beat(.33 * (1 - held), dt); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    a = -(sw.xi[:, 4] - v0[:, 4]) / (6 * dt); s = (sw.xi[:, 0] - v0[:, 0]) / (6 * dt); a, s = a.reshape(-1, 9), s.reshape(-1, 9)
    print("%-36s" % what, " | ".join("%2.0f deg: beating %+.2f held %+.2f, slide %+.2f m/s2" % (np.degrees(beta[k]), a[k, :8].mean(), a[k, 8], s[k, :8].mean()) for k in range(len(beta))))
