import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
t0s = [24.0, 25.3, 26.6, 27.5]; n = 4; p, wg, sw, mo = MS.alone(n=n); mo.k_in, mo.in_most, mo.turn_bank = (float(v) for v in sys.argv[1:4]); who = np.arange(n); dt = 1 / 60; h0 = [None] * 4
for i in range(int(40 / dt)):
    t = i * dt
    for j in range(n):
        if t >= t0s[j]: mo.turn[j] = .33
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    for j in range(n):
        k = round((t - t0s[j]) / dt)
        if k >= 0 and k % 60 == 0 and k <= 12 * 60:
            f = mo.fwd[j]; h = np.degrees(np.arctan2(f[0], -f[2]))
            if h0[j] is None: h0[j] = h
            print("%d t+%2d head %+5.0f roll %+4.0f pitch %+4.0f u %.2f uq %.2f hz %.2f amp %.2f hold %.0f held %.2f lean %+.2f pull %+.2f trim %+.2f phase %.2f yawrate %+5.1f slip %+.2f" % (j, k // 60, (h - h0[j] + 180) % 360 - 180, np.degrees(mo.roll[j]), np.degrees(mo.pitch[j]), mo.u[j], mo.uq[j], mo.hz[j], mo.amp[j], mo.hold[j], wg.held[j], mo.lean[j], wg.pitch_trim[j], mo.trim[j], wg.phase[j] % 1, np.degrees(-mo.rates[j, 1]), mo.slip[j]))
