"""Second by second through a manoeuvre: what was asked of the wings and what the body did."""
import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
asks = sys.argv[1].split(",")            # e.g. bank70,turn18
n = len(asks); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60
t0 = 22
for i in range(int(48 / dt)):
    t = i * dt
    for j, a in enumerate(asks):
        on = t >= t0
        if a.startswith("bank"): mo.bank[j] = np.radians(float(a[4:])) if on else np.nan
        if a.startswith("turn"): mo.turn[j] = np.radians(float(a[4:])) if on else 0
        if a.startswith("loop"): mo.loop[j] = float(a[4:]) if on else 0
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    if t >= t0 - 1 and i % 60 == 0:
        fwd = -sw.R[:, :, 2]; v = sw.xi[:, :3]
        for j, a in enumerate(asks):
            vb = sw.R[j].T @ v[j]
            print("%s %5.1f s roll %6.1f pitch %6.1f head %7.1f | u %.2f slip %+.2f plunge %+.2f | rolltrim %+.2f pitchtrim %+.2f L %.2f R %.2f hz %.2f held %.1f | rates r %+.2f p %+.2f y %+.2f | y %.2f" % (
                a, t, np.degrees(mo.roll[j]), np.degrees(np.arcsin(fwd[j, 1])), np.degrees(np.arctan2(fwd[j, 0], -fwd[j, 2])), -vb[2], vb[0], vb[1],
                wg.roll_trim[j], wg.pitch_trim[j], wg.left[j], wg.right[j], mo.hz[j], wg.held[j], -mo.rates[j, 2], mo.rates[j, 0], -mo.rates[j, 1], sw.X[j, 1]))
