"""What each control does by itself: from a settled cruise, one control is held off its reflex and the body's answer is read."""
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
tests = [("lean +0.2 (left wing wider), eased in over 2 s", "lean", .2), ("lean +0.1", "lean", .1), ("roll twist +0.15", "roll", .15), ("roll twist +0.15 with lean +0.15", "both", .15), ("pitch twist +0.15 on its trim", "pitch", .15)]
n = len(tests); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; t0 = 24.0; ramp = 0.0
def hands(m):
    s = m.s
    for j, (_, what, v) in enumerate(tests):
        v = v * ramp
        s.left[j], s.right[j] = (1 + v, 1 - v) if what in ("lean", "both") else (1, 1)
        s.roll_trim[j] = v if what in ("roll", "both") else 0
        if what == "pitch": s.pitch_trim[j] = m.trim[j] + v
mo.hands = hands
rows = []
for i in range(int((t0 + 14) / dt)):
    t = i * dt; ramp = float(np.clip((t - t0) / 2, 0, 1))
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]
    rows.append(np.stack([np.degrees(np.arctan2(fwd[:, 0], -fwd[:, 2])), np.degrees(mo.roll), np.degrees(np.arcsin(np.clip(fwd[:, 1], -1, 1))), np.einsum("fi,fi->f", sw.xi[:, :3], sw.R[:, :, 0]), np.einsum("fi,fi->f", sw.xi[:, :3], fwd)], 1))
rows = np.array(rows); i0 = int(t0 / dt)
for j, (name, _, _) in enumerate(tests):
    print(name)
    for s in (0, 2, 4, 6, 8, 10, 12, 13.9):
        k = i0 + int(s / dt); r = rows[k, j] - rows[i0, j] * [1, 1, 1, 0, 0]
        print("   %4.1f s: heading %+7.1f  roll %+6.1f  pitch %+6.1f  slip %+.2f  speed %.2f" % (s, *r))
