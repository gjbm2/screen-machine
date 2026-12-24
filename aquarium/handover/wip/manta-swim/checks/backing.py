"""Can it back water? From rest in open water, its beat run backwards: how far it goes back (and up, and round), and its attitude, after 3, 6 and 10 s.
Usage: backing.py            rate x size x pull (both wings' twist) x lean (one wing the wider)"""
import itertools
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
rows = list(itertools.product((-.3, -.45, -.65), (.5, .8, 1.0), (-.4, 0.0, .4), (0.0, .3)))
n = len(rows); p, wings, swim, mo = MS.alone(1.59, .78, n)
hz, size, pull, lean = np.array(rows).T
swim.start(np.zeros((n, 3))); X0 = swim.X.copy(); dt = 1 / 60; grow = [0.0]
def hands(m):
    g = min(grow[0] / 1.5, 1.0)                                    # eased in
    m.hz[:] = hz * g; m.run[:] = 1.0; wings.held[:] = 0.0
    wings.left[:] = size + lean * g; wings.right[:] = size - lean * g
    wings.pitch_trim[:] = pull * g; wings.roll_trim[:] = 0.0
mo.hands = hands; wings.left[:] = wings.right[:] = size; out = []
R0 = swim.R.copy()
for i in range(601):
    grow[0] += dt
    mo.sense(swim, np.arange(n), dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wings.loads(swim, np.arange(n), dt, push); swim.step(dt, push=push)
    if i in (180, 360, 600):
        d = swim.X - X0; f = -swim.R[:, :, 2]
        out.append(np.stack([d[:, 2], d[:, 1], d[:, 0], np.degrees(np.arctan2(f[:, 0], -f[:, 2])), np.degrees(np.arcsin(np.clip(f[:, 1], -1, 1))), np.degrees(np.arctan2(-swim.R[:, 1, 0], swim.R[:, 1, 1]))], 1))
print("rate size pull lean | back up right (m) head pitch bank at 3 s | 6 s | 10 s")
for j, r in enumerate(rows): print("%+.2f %.1f %+.1f %.1f | " % r + " | ".join("%+.2f %+.2f %+.2f %+4.0f %+3.0f %+4.0f" % tuple(o[j]) for o in out))
