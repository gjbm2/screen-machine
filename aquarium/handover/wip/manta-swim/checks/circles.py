"""How round its way is, without a body: straights, turns to the other side, whole rounds one way. A row a set of wishes. Coming room (size .5)."""
import itertools, numpy as np
from aquarium.tools import bigtank_open as O
room = (-11.75, 11.75, -22.5); dt = .1; N = 6000
print("cross every - | straight (under .04 rad/s) % | turning over .10 % | changes of side /10 min | rounds one way /10 min | how far across it goes: x, z spread | in a window % | within 3 m of the glass % | nearest a wall")
for hand, wander, far in ((0, 50, 0), (.17, 45, 0), (.17, 25, 0), (.22, 45, 0), (.22, 25, 0)):
    out = []
    for s in range(6):
        r = np.random.default_rng(s); m = O.Mind([s, 1], .14, 2.1, 24, .1, .3, 15., 2.6, hand, wander); p = np.array([r.uniform(-3, 3), 0, -11.]); yaw, w = r.uniform(-3, 3), 0.; T = np.zeros((N, 4))
        for i in range(N):
            w += (m.turn(p, yaw, .75, dt, room, w=w) - w) * dt / 2.6; yaw += w * dt; p += np.array([np.sin(yaw), 0, -np.cos(yaw)]) * .75 * dt; T[i] = p[0], p[2], w, yaw
        k = T[:, 2]; big = np.sign(k[np.abs(k) > .05]); seen = np.zeros(N, bool)
        for x0 in (-1.99, 1.99): seen |= np.abs(T[:, 0] - x0) < .83 * (1.5 - T[:, 1]) / 1.5
        out.append((100 * (np.abs(k) < .04).mean(), 100 * (np.abs(k) > .10).mean(), (np.diff(big) != 0).sum(), abs(T[-1, 3] - T[0, 3]) / 2 / np.pi, T[:, 0].std(), T[:, 1].std(), 100 * seen.mean(), 100 * (T[:, 1] > -3).mean(), min((-T[:, 1]).min(), (T[:, 1] - room[2]).min(), (room[1] - np.abs(T[:, 0])).min())))
    q = np.array(out); print("%.2f %.0f %.0f | %3.0f | %3.0f | %4.1f | %.1f | %.1f %.1f | %3.0f | %3.0f | %.2f" % (hand, wander, far, *q.mean(0)[:8], q[:, 8].min()), flush=True)
