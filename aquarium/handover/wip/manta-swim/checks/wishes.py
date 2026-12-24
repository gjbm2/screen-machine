"""The manta's way through open water without a body: how calm it is, in the coming room and the old one. A row a set of wishes."""
import sys, types, itertools, numpy as np
src = open('aquarium/tools/bigtank_open.py').read().split('if __name__')[0].replace("cache=True", "")
def mod(easy, later=.15):
    m = types.ModuleType('o'); exec(compile(src.replace("GENTLE, EASY = .08, .05", "GENTLE, EASY = .08, %g" % easy).replace("LATER = .15", "LATER = %g" % later), 'o', 'exec'), m.__dict__); return m
rooms = {"coming": (-11.75, 11.75, -22.5), "old": (-10.5, 10.5, -15.0)}
print("room   easy sharp sight keen wander | turn rad/s: median, 75%, 95% | under .06 (near straight) % | over .14 % | nearest a wall | in a window % | passes within 3 m /10 min | within 4 m of the glass %")
for easy, sharp, sight, keen, wander in ((.1, .26, 20, .1, .3), (.2, .26, 20, .1, .3), (.4, .26, 20, .1, .3), (.2, .26, 16, .1, .3), (.2, .22, 20, .1, .5), (.4, .22, 16, .3, .3)):
    O = mod(easy)
    for name, room in rooms.items():
        W, near, win, close, front = [], 9, [], [], []
        for s in range(5):
            r = np.random.default_rng(s); m = O.Mind([s, 1], sharp, 2.2, sight, keen, wander, 15., 2.6); p = np.array([r.uniform(-3, 3), 0, room[2] / 2]); yaw, w, dt = r.uniform(-3, 3), 0., .1; T = np.zeros((6000, 3))
            for i in range(6000):
                w += (m.turn(p, yaw, .75, dt, room, w=w) - w) * dt / 1.8; yaw += w * dt; p += np.array([np.sin(yaw), 0, -np.cos(yaw)]) * .75 * dt; T[i] = p[0], p[2], w
            W.append(np.abs(T[:, 2])); near = min(near, (-T[:, 1]).min(), (T[:, 1] - room[2]).min(), (room[1] - np.abs(T[:, 0])).min()); q = np.zeros(6000, bool)
            for x0 in (-1.99, 1.99): q |= np.abs(T[:, 0] - x0) < .83 * (1.5 - T[:, 1]) / 1.5
            win.append(q.mean()); c = q & (T[:, 1] > -3); close.append((np.diff(c.astype(int)) == 1).sum()); front.append((T[:, 1] > -4).mean())
        W = np.concatenate(W); print("%-6s %4.1f %5.2f %5.0f %4.1f %6.1f | %.3f %.3f %.3f | %3.0f | %3.0f | %.2f | %3.0f | %.1f | %3.0f" % (name, easy, sharp, sight, keen, wander, *np.percentile(W, [50, 75, 95]), 100 * (W < .06).mean(), 100 * (W > .14).mean(), near, 100 * np.mean(win), np.mean(close), 100 * np.mean(front)), flush=True)
