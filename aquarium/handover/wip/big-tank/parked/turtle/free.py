"""One green turtle alone in still open water, by its own flippers: from rest, cruise, glide, turn, climb."""
import sys, time
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
from aquarium.service.world import swim as W
for a in sys.argv[2:]:
    k, v = a.split("="); setattr(TS, k, float(v))
mode = sys.argv[1] if len(sys.argv) > 1 else "tour"
p, b, w, m = TS.alone()
dt = 1 / 60; who = np.array([0])
Tend = 150 if mode == "tour" else 90
n = int(Tend / dt); log = np.zeros((n, 14))
c0 = time.process_time()
for i in range(n):
    t = i * dt
    if mode == "tour":
        m.speed[:] = .45 if t < 60 or t >= 100 else (0.0 if t < 80 else .45)
        m.turn[:] = np.radians(15) if 100 <= t < 115 else 0.0
        m.climb[:] = np.radians(17) if 125 <= t < 135 else 0.0
    elif mode == "steady":                       # never glides: asks for more than it can do
        m.speed[:] = 5.0
    m.sense(w, who, dt); m.act(dt); w.step(dt)
    R = w.R[0]; fwd = -R[:, 2]
    log[i] = (t, w.xi[0, :3] @ fwd, w.xi[0, :3] @ R[:, 0], w.xi[0, :3] @ R[:, 1], np.degrees(np.arctan2(fwd[0], -fwd[2])), np.degrees(np.arcsin(fwd[1])), np.degrees(np.arcsin(R[1, 0])),
              w.X[0, 1], b.phase[0], b.held[0], b.look[0, 1], w.X[0, 0], w.X[0, 2], m.beating[0])
print("mass %.0f kg; pieces %d; processor %.2f ms a step" % (b.mass[0], TS.PER, (time.process_time() - c0) / n * 1e3))
print("     t   fwd    side     up   head  pitch  roll      y  phase held  lookup beating")
for a in range(0, n, int(5 / dt)):
    q = log[a:a + int(5 / dt)].mean(0); print("%6.0f %5.3f %6.3f %6.3f %6.1f %6.1f %5.1f %6.2f %6.2f %4.2f %6.2f %4.2f" % (*q[:11], q[13]))
if mode == "steady":
    i0 = int(50 / dt); per = int(round(T.BEAT / dt)); seg = log[i0:i0 + 4 * per]
    U = seg[:, 1].mean()
    print("beating without a pause: mean %.3f m/s = %.2f shell lengths a beat; within a beat the speed runs from %.3f to %.3f (+-%.0f%%); pitch swings +-%.1f deg; height swings +-%.1f cm"
          % (U, U * T.BEAT, seg[:, 1].min(), seg[:, 1].max(), 100 * (seg[:, 1].max() - seg[:, 1].min()) / 2 / U, np.ptp(seg[:per, 5]) / 2,
             100 * np.ptp(seg[:per, 7] - np.polyval(np.polyfit(seg[:per, 0], seg[:per, 7], 1), seg[:per, 0])) / 2))
    print("through one beat (phase, speed, pitch):")
    for j in range(0, per, per // 14):
        print("   %.2f  %.3f  %5.1f" % (seg[j, 8] % 1, seg[j, 1], seg[j, 5]))
np.save("/tmp/claude-1000/s/509632751876/scratchpad/turtle/log_%s.npy" % mode, log)
