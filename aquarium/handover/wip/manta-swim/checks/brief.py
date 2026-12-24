"""Manoeuvres in brief: asked against got, over the settled part."""
import sys, numpy as np
from aquarium.tools import bigtank_manta_swim as MS
asks = sys.argv[1].split(","); T = float(sys.argv[2]) if len(sys.argv) > 2 else 26
n = len(asks); p, wg, sw, mo = MS.alone(n=n); who = np.arange(n); dt = 1 / 60; t0 = 22; log = []; hold = len(sys.argv) > 3; y0 = np.zeros(n)
for i in range(int((t0 + T) / dt)):
    t = i * dt
    for j, a in enumerate(asks):
        on = t >= t0; v = float(a[4:])
        if a.startswith("bout"): mo.bank[j] = np.radians(v) if t0 <= t < t0 + T * .6 else np.nan
        if a.startswith("both"): mo.bank[j], mo.turn[j] = (np.radians(v), np.radians(10)) if on else (np.nan, 0)
        if hold: mo.climb[j] = np.clip(.35 * (y0[j] - sw.X[j, 1]), -.4, .4) if on else 0
        if not on: y0[j] = sw.X[j, 1]
        if a.startswith("bank"): mo.bank[j] = np.radians(v) if on else np.nan
        if a.startswith("turn"): mo.turn[j] = np.radians(v) if on else 0
        if a.startswith("loop"): mo.loop[j] = v if on else 0
        if a.startswith("clim"): mo.climb[j] = np.radians(v) if on else 0
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]
    log.append(np.stack([np.arctan2(fwd[:, 0], -fwd[:, 2]), mo.roll, np.arcsin(np.clip(fwd[:, 1], -1, 1)), mo.slip, mo.u, sw.X[:, 1], mo.lean, wg.pitch_trim, wg.roll_trim, mo.rates[:, 0], sw.X[:, 0], sw.X[:, 2], mo.hz], 1))
log = np.array(log); a0 = int((t0 + T * .4) / dt); d = np.degrees
for j, a in enumerate(asks):
    q = log[a0:, j]; tt = np.arange(len(q)) * dt; head = np.unwrap(q[:, 0]); rate = np.polyfit(tt, head, 1)[0]
    full = log[int(t0 / dt):, j]
    print("%-7s turn %+5.1f deg/s radius %5.2f m | bank %5.1f (%.0f..%.0f) | pitch %+5.1f (%.0f..%.0f) | height %+.2f m/s | slip %+.2f | speed %.2f at %.2f Hz | lean %+.2f pull %+.2f roll twist %+.2f | pitch rate %+.2f, most %.2f rad/s | time to bank 30: %.1f s" % (
        a, d(rate), q[:, 4].mean() / max(abs(rate), 1e-6), d(q[:, 1].mean()), d(q[:, 1].min()), d(q[:, 1].max()), d(q[:, 2].mean()), d(q[:, 2].min()), d(q[:, 2].max()),
        np.polyfit(tt, q[:, 5], 1)[0], q[:, 3].mean(), q[:, 4].mean(), q[:, 12].mean(), q[:, 6].mean(), q[:, 7].mean(), q[:, 8].mean(), q[:, 9].mean(), np.abs(full[:, 9]).max(),
        (np.argmax(np.abs(full[:, 1]) > np.radians(30)) * dt) if (np.abs(full[:, 1]) > np.radians(30)).any() else np.nan))
    print("        bank every 2 s from the ask: " + " ".join("%+.0f" % d(full[min(int(k * 2 / dt), len(full) - 1), 1]) for k in range(int(T / 2) + 1)) + "; height then, mid, end: %+.2f %+.2f %+.2f m" % (full[0, 5], full[len(full) // 2, 5], full[-1, 5]))
    if a.startswith("loop"):
        print("        loop: height %+.2f..%+.2f m from its start, speed %.2f..%.2f, upside down at %s s, level again by %s" % (full[:, 5].min() - full[0, 5], full[:, 5].max() - full[0, 5], full[:, 4].min(), full[:, 4].max(),
              "%.1f" % (np.argmax(np.cos(full[:, 1]) < -.5) * dt) if (np.cos(full[:, 1]) < -.5).any() else "never", "-"))
