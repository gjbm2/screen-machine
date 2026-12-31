"""How much the pull can do to the nose, reflex off, from a level cruise and from slow with its nose up (a climb asked for 6 s before).
Each row: a pull held from t0 with the whole stroke; the nose's rate over the first beat after a second, where it is 3 s on, the speed then.
Usage: pullslow.py [pulls]"""
import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
steps = [float(v) for v in (sys.argv[1] if len(sys.argv) > 1 else "-.8,-.6,-.4,-.2,0,.2").split(",")]
cases = [(c, x) for c in ("cruise", "slow nose up") for x in steps]; n = len(cases)
p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; t0 = 26.0; trim0 = None; log = []
pulls = np.array([x for _, x in cases]); slow = np.array([c != "cruise" for c, _ in cases])
def hands(m):
    if trim0 is not None:
        m.s.pitch_trim[:] = pulls; m.s.roll_trim[:] = 0; m.s.left[:] = 1; m.s.right[:] = 1
mo.hands = hands
for i in range(int((t0 + 4) / dt)):
    t = i * dt
    mo.climb[:] = np.where(slow & (t > t0 - 6) & (t < t0), .6, 0.0)
    if trim0 is None and t >= t0: trim0 = wg.pitch_trim.copy()
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]; log.append(np.stack([np.arcsin(np.clip(fwd[:, 1], -1, 1)), np.einsum("fi,fi->f", sw.xi[:, :3], fwd), np.abs(wg.alpha).max(1)], 1))
log = np.array(log); i0 = int(t0 / dt); beat = int(round(1 / mo.hz[0] / dt)); d = np.degrees
for j, (c, x) in enumerate(cases):
    a = log[i0 + 60 - beat // 2: i0 + 60 + beat // 2, j, 0].mean(); b = log[i0 + 60 + beat - beat // 2: i0 + 60 + beat + beat // 2, j, 0].mean()
    print("%-13s at t0: pitch %+5.1f speed %.2f | pull %+.2f: nose %+6.1f deg/s; pitch 3 s on %+6.1f; speed then %.2f; widest section %3.0f deg"
          % (c, d(log[i0, j, 0]), log[i0, j, 1], x, d(b - a) * mo.hz[j], d(log[i0 + 180, j, 0]), log[i0 + 180, j, 1], d(log[i0 + 30:, j, 2].max())))
