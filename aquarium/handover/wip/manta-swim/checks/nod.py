"""The nod of each beat against how hard the pitch reflex works, at one beat rate."""
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS
ks = np.array([1.6, 3.0, 5.0, 8.0]); n = len(ks); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60
mo.k_pitch = (ks, np.array([.5, .5, .5, .5])); mo.fixed[:] = .28; log = []
for i in range(int(44 / dt)):
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]; log.append(np.stack([np.einsum("fi,fi->f", sw.xi[:, :3], fwd), np.degrees(np.arcsin(np.clip(fwd[:, 1], -1, 1))), sw.X[:, 1], wg.pitch_trim], 1))
log = np.array(log)[int(30 / dt):]; tt = np.arange(len(log)) * dt
for j in range(n):
    q = log[:, j]; y = q[:, 2] - np.polyval(np.polyfit(tt, q[:, 2], 1), tt)
    print("reflex %.1f: speed %.2f (%.2f..%.2f), pitch mean %+.1f swing %.1f deg, heave %.3f lengths peak to peak, height drift %+.3f m/s, twist used %.2f..%.2f" % (
        ks[j], q[:, 0].mean(), q[:, 0].min(), q[:, 0].max(), q[:, 1].mean(), np.ptp(q[:, 1]), np.ptp(y) / wg.L[j], np.polyfit(tt, q[:, 2], 1)[0], q[:, 3].min(), q[:, 3].max()))
