"""The reflex's tour: cruise with its own beats and glides, a turn each way (beating and gliding), a climb and a dive, a stop."""
import sys, time
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
for a in sys.argv[1:]:
    k, v = a.split("="); setattr(TS, k, float(v))
p, b, w, m = TS.alone(); dt = 1 / 60; who = np.array([0]); n = int(230 / dt); log = np.zeros((n, 12))
for i in range(n):
    t = i * dt
    m.speed[:] = .36; m.turn[:] = 0; m.climb[:] = 0; m.hang[:] = False
    if 60 <= t < 75: m.turn[:] = np.radians(15)
    if 90 <= t < 100: m.turn[:] = -np.radians(35)
    if 115 <= t < 130: m.climb[:] = np.radians(20)
    if 140 <= t < 150: m.climb[:] = -np.radians(20)
    if 160 <= t < 175: m.speed[:] = .55
    if 175 <= t < 200: m.speed[:] = .12; m.turn[:] = np.radians(10) if t >= 180 and t < 190 else 0
    if t >= 200: m.hang[:] = True
    m.sense(w, who, dt); m.act(dt); w.step(dt, push=m.push())
    R = w.R[0]; fwd = -R[:, 2]
    log[i] = (t, w.xi[0, :3] @ fwd, w.xi[0, :3] @ R[:, 0], w.xi[0, 1], np.degrees(np.arctan2(fwd[0], -fwd[2])), np.degrees(np.arcsin(fwd[1])), np.degrees(np.arcsin(R[1, 0])),
              w.X[0, 1], b.phase[0], m.beating[0], m.hz[0], m.air[0])
print("     t   fwd    side   rise   head  pitch  roll      y  beats  beating  Hz    air")
for a in range(0, n, int(5 / dt)):
    q = log[a:a + int(5 / dt)]; mq = q.mean(0)
    print("%6.0f %5.3f %6.3f %6.3f %6.1f %6.1f %5.1f %6.2f %6.2f %5.2f %6.3f %5.2f" % (q[-1, 0], mq[1], mq[2], mq[3], q[-1, 4], mq[5], mq[6], q[-1, 7], q[-1, 8] - T.GLIDE_AT, mq[9], mq[10], mq[11]))
def rate(a, b_):
    q = log[int(a / dt):int(b_ / dt)]; return np.polyfit(q[:, 0], np.degrees(np.unwrap(np.radians(q[:, 4]))), 1)[0]
print("turn asked 15 deg/s (65-75 s): %.1f; asked -35 (93-100): %.1f; gliding, asked 10 (182-190): %.1f; straight 30-58 s: %.2f deg/s" % (rate(65, 75), rate(93, 100), rate(182, 190), rate(30, 58)))
q = log[int(20 / dt):int(58 / dt)]
run = np.diff(np.flatnonzero(np.diff(q[:, 9]) != 0)) * dt
print("cruise 20-58 s: mean %.3f m/s, from %.3f to %.3f; stretches of beating and gliding, seconds:" % (q[:, 1].mean(), q[:, 1].min(), q[:, 1].max()), np.round(run, 1))
print("climb asked 20 deg (120-130): pitch %.1f, rises %.3f m/s; dive asked -20 (143-150): pitch %.1f, %.3f m/s" % (log[int(120 / dt):int(130 / dt), 5].mean(), log[int(120 / dt):int(130 / dt), 3].mean(),
      log[int(143 / dt):int(150 / dt), 5].mean(), log[int(143 / dt):int(150 / dt), 3].mean()))
print("asked 0.55 (165-175): %.3f m/s at %.3f Hz" % (log[int(165 / dt):int(175 / dt), 1].mean(), log[int(165 / dt):int(175 / dt), 10].mean()))
print("hang from 200 s: speed at 205 %.3f, 215 %.3f, 229 %.3f; rise %.3f" % (log[int(205 / dt), 1], log[int(215 / dt), 1], log[-1, 1], log[int(220 / dt):, 3].mean()))
