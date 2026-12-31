"""A manta alone, steering itself: cruise, glide, turns, a climb, a loop. Prints what it did against what was asked."""
import sys, time
import numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
drag = float(sys.argv[1]) if len(sys.argv) > 1 else MS.DRAG
asks = [("turn", np.radians(v)) for v in (6, 12, 20, 35)] + [("climb", np.radians(v)) for v in (10, 25, 70)] + [("glide", 0), ("loop", .25), ("slow", .4), ("fast", 1.4)]
n = len(asks)
p, wg, sw, mo = MS.alone(n=n, drag=drag)
L = wg.L[0]; who = np.arange(n); dt = 1 / 60; T = 75; N = int(T / dt)
log = np.zeros((N, n, 9))
for i in range(N):
    t = i * dt
    for j, (what, v) in enumerate(asks):
        on = 35 <= t < 60
        if what == "turn": mo.turn[j] = v if on else 0
        if what == "climb": mo.climb[j] = v if on else 0
        if what == "bank": mo.bank[j] = v if on else np.nan
        if what == "glide": mo.glide[j] = on
        if what == "loop": mo.loop[j] = v if 35 <= t < 35 + 2 * np.pi / v else 0
        if what in ("slow", "fast"): mo.speed[j] = v if on else .78
    mo.sense(sw, who, dt); mo.act(dt)
    push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
    fwd = -sw.R[:, :, 2]
    log[i, :, 0] = np.einsum("fi,fi->f", sw.xi[:, :3], fwd); log[i, :, 1] = np.degrees(np.arctan2(fwd[:, 0], -fwd[:, 2])); log[i, :, 2] = np.degrees(mo.pitch)
    log[i, :, 3] = np.degrees(mo.roll); log[i, :, 4] = sw.X[:, 1]; log[i, :, 5] = mo.hz; log[i, :, 6] = wg.held; log[i, :, 7] = sw.X[:, 0]; log[i, :, 8] = sw.X[:, 2]
ix = lambda a, b: slice(int(a / dt), int(b / dt))
print("drag %.3f, mass %.0f kg" % (drag, wg.mass[0]))
print("cruise (20-34 s) of the first: %.2f m/s at %.3f Hz (fit for that speed %.3f), pitch %.1f, height drift %.2f m" % (log[ix(20, 34), 0, 0].mean(), log[ix(20, 34), 0, 5].mean(), M.beat_hz(log[ix(20, 34), 0, 0].mean() / L), log[ix(20, 34), 0, 2].mean(), log[int(34 / dt), 0, 4] - log[int(20 / dt), 0, 4]))
for j, (what, v) in enumerate(asks):
    q = log[ix(45, 60), j]; head = np.unwrap(np.radians(log[ix(45, 60), j, 1])); rate = np.degrees(np.polyfit(np.arange(len(head)) * dt, head, 1)[0]); U = q[:, 0].mean()
    rise = np.polyfit(np.arange(len(q)) * dt, q[:, 4], 1)[0]
    if what == "turn":
        print("turn asked %4.0f deg/s: got %5.1f, bank %5.1f, speed %.2f, radius %.2f m (%.2f lengths), pitch %.1f, height %+.2f m/s" % (np.degrees(v), rate, q[:, 3].mean(), U, U / max(abs(np.radians(rate)), 1e-6), U / max(abs(np.radians(rate)), 1e-6) / L, q[:, 2].mean(), rise))
    elif what == "climb":
        print("climb asked %2.0f deg: pitch %5.1f, rises %.3f m/s at %.2f m/s (path %.1f deg), beat %.2f Hz" % (np.degrees(v), q[:, 2].mean(), rise, U, np.degrees(np.arcsin(np.clip(rise / max(U, .01), -1, 1))), q[:, 5].mean()))
    elif what == "bank":
        print("bank asked 70 deg, no turn asked: bank %5.1f, turns %5.1f deg/s, speed %.2f, pitch %.1f, height %+.2f m/s" % (q[:, 3].mean(), rate, U, q[:, 2].mean(), rise))
    elif what == "glide":
        g = log[:, j]; i0 = int(np.argmax(g[int(35 / dt):, 6] > .9)) + int(35 / dt)
        print("glide: wings held from %.1f s; speed then and 2, 5, 10, 20 s on: %s; sinks %.3f m/s over the last 10 s; pitch %.1f; path slope %.1f deg" % (i0 * dt, " ".join("%.2f" % g[min(i0 + int(s / dt), N - 1), 0] for s in (0, 2, 5, 10, 20)),
              -(g[int(60 / dt) - 1, 4] - g[int(50 / dt), 4]) / 10, g[ix(50, 60), 2].mean(), np.degrees(np.arctan2(g[int(60 / dt) - 1, 4] - g[int(50 / dt), 4], np.hypot(g[int(60 / dt) - 1, 7] - g[int(50 / dt), 7], g[int(60 / dt) - 1, 8] - g[int(50 / dt), 8])))))
    elif what == "loop":
        g = log[ix(35, 35 + 2 * np.pi / v + 3), j]
        print("loop asked %.1f rad/s: height gained at most %.2f m, pitch went through %.0f..%.0f, speed %.2f..%.2f, ends %.2f m from where it began in height" % (v, g[:, 4].max() - g[0, 4], g[:, 2].min(), g[:, 2].max(), g[:, 0].min(), g[:, 0].max(), g[-1, 4] - g[0, 4]))
    else:
        print("speed asked %.2f: got %.2f at %.3f Hz; glided %.0f%% of the time" % (v, U, q[:, 5].mean(), 100 * (q[:, 6] > .5).mean()))
