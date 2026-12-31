"""The table: beating without a pause at several stroke rates (a pitch and heading reflex only), then let go to glide; and the processor cost."""
import sys, time
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
for a in sys.argv[1:]:
    k, v = a.split("="); setattr(TS, k, float(v))
dt = 1 / 60; who = np.array([0])
print("  Hz   m/s  lengths/beat  slowest fastest  pulse  pitch+-  heave+-cm  sink m/s | glide: speed after 5, 10, 20 s; metres to half speed, to 0.1 m/s")
for hz in (.16, .20, 1 / T.BEAT, .30, .36, .45):
    p, b, w, m = TS.alone()
    m.slow = m.quick = hz * T.BEAT                         # the rate is held: the reflex only steers
    n = int(70 / dt); log = np.zeros((n, 6)); cpu = 0.0
    for i in range(n):
        t = i * dt
        m.speed[:] = 5.0 if t < 40 else 0.0
        c0 = time.process_time(); m.sense(w, who, dt); m.act(dt); w.step(dt, push=m.push()); cpu += time.process_time() - c0
        fwd = -w.R[0][:, 2]
        log[i] = (t, w.xi[0, :3] @ fwd, np.degrees(np.arcsin(fwd[1])), w.X[0, 1], -w.X[0, 2], m.beating[0])
    per = int(round(1 / hz / dt)); s = log[int(40 / dt) - 3 * per:int(40 / dt)]; U = s[:, 1].mean()
    off = np.flatnonzero(log[int(40 / dt):, 5] == 0)[0] + int(40 / dt)                 # where the last beat ended
    g = log[off:]; u0 = g[0, 1]
    at = lambda sec: g[min(int(sec / dt), len(g) - 1), 1]
    half = g[np.argmax(g[:, 1] < u0 / 2), 4] - g[0, 4] if (g[:, 1] < u0 / 2).any() else float("nan")
    slow = g[np.argmax(g[:, 1] < .1), 4] - g[0, 4] if (g[:, 1] < .1).any() else float("nan")
    y = s[:per, 3] - np.polyval(np.polyfit(s[:per, 0], s[:per, 3], 1), s[:per, 0])
    print("%.3f %.3f     %.2f       %.3f   %.3f  +-%2.0f%%   %4.1f      %4.1f     %+.3f   | %.3f %.3f %.3f; %.1f m, %.1f m   (%.2f ms a step)"
          % (hz, U, U / hz, s[:, 1].min(), s[:, 1].max(), 100 * np.ptp(s[:, 1]) / 2 / U, np.ptp(s[:per, 2]) / 2, 100 * np.ptp(y) / 2, np.polyfit(s[:, 0], s[:, 3], 1)[0],
             at(5), at(10), at(20), half, slow, cpu / n * 1e3))
