"""A manta alone in still water, wings beating at a fixed rate with nothing steering it; then a glide from speed."""
import sys, time
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
mode = sys.argv[1]; hz = float(sys.argv[2]) if len(sys.argv) > 2 else None
p, wg, sw, mo = MS.alone()
L = wg.L[0]; who = np.array([0]); dt = 1 / 60
hz = hz or M.beat_hz(.78 / L)
print("manta %.2f m long, %.2f m across; mass %.0f kg, wing area %.2f m2, aspect %.2f, lift slope mean %.2f; beat %.3f Hz" % (L, 2 * M.HALF * L, wg.mass[0], wg.area_all[0], wg.aspect, wg.slope.mean(), hz))
if mode == "glide":
    sw.start([[0, 0, -.9]]); wg.held[:] = 1; wg.shape(); wg.shape()
T = 40; rows = []
c0 = time.process_time()
for i in range(int(T / dt)):
    t = i * dt
    if mode == "beat": wg.beat(hz, dt)
    else: wg.shape()
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    R = sw.R[0]; fwd = -R[:, 2]
    rows.append((t, sw.xi[0, :3] @ fwd, sw.xi[0, :3] @ R[:, 1], np.degrees(np.arctan2(fwd[0], -fwd[2])), np.degrees(np.arcsin(np.clip(fwd[1], -1, 1))), np.degrees(np.arctan2(-R[1, 0], R[1, 1])),
                 sw.X[0, 1], wg.thrust[0], wg.lift[0], np.degrees(np.abs(wg.alpha).max()), sw.xi[0, 1], -sw.xi[0, 2]))
print("processor %.2f ms a step" % ((time.process_time() - c0) / len(rows) * 1e3))
rows = np.array(rows); per = int(round(1 / hz / dt))
print("    t   fwd  up(body) head  pitch  roll      y  thrust   lift  maxAoA  vy     vfwd(world)")
for a in range(0, len(rows) - per, per):
    m = rows[a:a + per].mean(0); print("%5.1f %5.3f %7.3f %6.1f %6.1f %5.1f %6.2f %7.1f %7.1f %6.1f %6.3f %6.3f" % tuple(m))
if mode == "beat":
    a = len(rows) - 2 * per; q = rows[a:a + per]
    print("within the last beat: speed %.3f..%.3f, pitch %.1f..%.1f deg, height swings %.3f m (%.3f lengths)" % (q[:, 1].min(), q[:, 1].max(), q[:, 4].min(), q[:, 4].max(), np.ptp(q[:, 6] - np.polyval(np.polyfit(q[:, 0], q[:, 6], 1), q[:, 0])), np.ptp(q[:, 6] - np.polyval(np.polyfit(q[:, 0], q[:, 6], 1), q[:, 0])) / L))
