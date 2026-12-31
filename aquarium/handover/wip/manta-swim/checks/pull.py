"""What the pull does to the nose, reflex off: from a settled cruise each manta's pull is moved by a different amount over a second and held;
the pitching rate over the next two seconds (before the attitude has gone far) and where the nose is after four."""
import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
steps = [float(v) for v in (sys.argv[1] if len(sys.argv) > 1 else "-.35,-.25,-.18,-.12,-.06,0,.06,.12,.2,.3").split(",")]
n = len(steps); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; t0 = 24.0; ramp = 0.0; trim0 = None; log = []
def hands(m):
    if trim0 is not None:
        m.trim[:] = trim0; m.s.pitch_trim[:] = trim0 + np.array(steps) * ramp; m.s.left[:] = 1; m.s.right[:] = 1; m.s.roll_trim[:] = 0
mo.hands = hands
for i in range(int((t0 + 6) / dt)):
    t = i * dt; ramp = float(np.clip(t - t0, 0, 1))
    if trim0 is None and t >= t0: trim0 = wg.pitch_trim.copy()
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]; log.append(np.stack([np.arcsin(np.clip(fwd[:, 1], -1, 1)), np.einsum("fi,fi->f", sw.xi[:, :3], fwd), np.abs(wg.alpha).max(1)], 1))
log = np.array(log); i0 = int(t0 / dt); beat = int(round(1 / mo.hz[0] / dt)); d = np.degrees
print("cruise pull %.3f, beat %.2f Hz; rates are over whole beats" % (trim0[0], mo.hz[0]))
for j, x in enumerate(steps):
    a = log[i0 + 60 - beat // 2: i0 + 60 + beat // 2, j, 0].mean(); b = log[i0 + 60 + beat - beat // 2: i0 + 60 + beat + beat // 2, j, 0].mean()
    print("pull %+.2f (in all %+.2f): the nose turns %+5.1f deg/s; pitch 4 s on %+5.1f; speed then %.2f; widest angle of a section %.0f deg"
          % (x, trim0[j] + x, d(b - a) * mo.hz[j], d(log[i0 + 240 - beat // 2: i0 + 240 + beat // 2, j, 0].mean()), log[i0 + 240, j, 1], d(log[i0 + 60:, j, 2].max())))
