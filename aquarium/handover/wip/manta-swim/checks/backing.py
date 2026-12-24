"""Can it back water? From rest in open water, clean start: (a) its beat run backwards, (b) its own beat with both wings twisted in time with it (`pitch_trim`
= twist x cos(phase - timing)), at eight timings. How far it goes ahead (minus: back) in the first 4, 8 and 12 s, and its attitude. Eased in over 2 s."""
import itertools
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
rows = [(r, s, 0.0, 0, st) for r, s, st in itertools.product((-.3, -.5), (.4, .7), (-.3, 0, .3))]
rows += [(r, s, tw, t, 0.0) for r, s, tw, t in itertools.product((.35, .5), (.4, .7), (.5,), range(8))]
n = len(rows); p, wings, swim, mo = MS.alone(1.59, .78, n)
hz, size, twist, timing, steady = np.array(rows, float).T; timing = timing / 8
wings.left[:] = wings.right[:] = size; wings.phase[:] = .8; wings.shape(); wings.steps = 1
swim.start(np.zeros((n, 3))); X0 = swim.X.copy(); dt = 1 / 60; t = 0.0; out = []
def hands(m):
    g = min(t / 2, 1.0)
    m.hz[:] = hz * g; m.run[:] = 1.0; wings.held[:] = 0.0; wings.left[:] = wings.right[:] = size; wings.roll_trim[:] = 0.0
    wings.pitch_trim[:] = g * (steady + twist * np.cos(2 * np.pi * (wings.phase - timing)))
mo.hands = hands
for i in range(1, 721):
    t = i * dt; mo.sense(swim, np.arange(n), dt); mo.act(dt); push = np.zeros((len(p.owner), 3)); wings.loads(swim, np.arange(n), dt, push); swim.step(dt, push=push)
    if i % 240 == 0:
        d = swim.X - X0; f = -swim.R[:, :, 2]; out.append(np.stack([-d[:, 2], d[:, 1], np.degrees(np.arcsin(np.clip(f[:, 1], -1, 1)))], 1))
print("rate size twist timing steady | ahead up pitch at 4 s | 8 s | 12 s")
for j, r in enumerate(rows): print("%+.2f %.1f %.1f %d/8 %+.1f | " % r + " | ".join("%+.2f %+.2f %+3.0f" % tuple(o[j]) for o in out))
