"""Many mantas in the tank at once, each as if alone (they do not see each other): laps, or every one told to sweep, climb or bank after ten
seconds. What the walls pressed, how each kept its level and speed, and how it passed the two TVs. SIZE=large in the environment: the largest tank. Usage: lone.py lap|sweep|climb|bank [seconds] [n] [trace j]"""
import os, sys, numpy as np
from aquarium.service.world.bigtank import _on_ring
from aquarium.tools import bigtank_manta_swim as MS, bigtank_tank
do, T, n = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 90, int(sys.argv[3]) if len(sys.argv) > 3 else 12
tr = int(sys.argv[4]) if len(sys.argv) > 4 else -1
if os.environ.get('GAINS'):
    from aquarium.tools import bigtank_manta_swim as MS_
    import json as J_; MS_._GAINS.update(J_.load(open(os.environ['GAINS'])))
tank = {"floor": bigtank_tank.panes()[1], "surface": 3.35}; rng = np.random.default_rng(5); ms = []
for j in range(n):
    sense, level, span = (1, -1)[j % 2], float(rng.uniform(0, 1.0)), (3.0, 2.4)[j // 2 % 2]
    pos, yaw = _on_ring(MS.LAPS, 1.0, 2 * np.pi * (j * .618 % 1), sense, level)
    m = MS.SwimManta(pos, yaw, span, sense, level, .78 if span == 3 else .70, "reef"); m.room = {'large': (-16., 16., -19.), 'coming': (-11.75, 11.75, -22.5)}.get(os.environ.get('SIZE'), (-10.5, 10.5, -15.0)); ms.append(m)
w = MS.Water(ms, tank, 5); dt = 1 / 60; N = int(T / dt); log = np.zeros((N, n, 9)); best = [{} for _ in ms]; took = [0] * n; rolls = [[] for _ in ms]; walled = np.zeros((N, n)); held = np.zeros((N, n))
for i in range(N):
    if i >= 600 and i % 2400 == 600 and do != "lap":
        for j, m in enumerate(ms): m.tell(do, {"sweep": 1 if m.pos[0] < 0 else -1}.get(do, float(rng.uniform(-3, 3))))
    for m in ms: m.step(dt)
    w.step(dt)
    for j, m in enumerate(ms):
        log[i, j] = (m.speed, m.pos[1] - m.level, np.degrees(m.bank), np.degrees(m.pitch), m.pos[2], w.press[j], m.do == "lap", m.pos[0], m.pos[1])
        walled[i, j], held[i, j] = m.walled, m.held
        if m.do == "sweep" and m.leg == 2:                         # lying over by the glass: how far, its belly's distance, where
            v = (abs(np.degrees(m.bank)), -(m.pos[2] - m.A[2, 1] * .08 * m.bl), m.pos[0], i / 60, float(m.A[2, 1]))
            if not rolls[j] or i / 60 - rolls[j][-1][3] > 6: rolls[j].append(v)
            elif v[0] > rolls[j][-1][0]: rolls[j][-1] = v
        if m.do == do and do != "lap":
            took[j] = i * dt - 10
            for x0 in (-1.99, 1.99):
                if abs(m.pos[0] - x0) < .83:
                    v = (abs(np.degrees(m.bank)), -(m.pos[2] - m.A[2, 1] * .08 * m.bl), m.pos[1])
                    if x0 not in best[j] or min(v[0], 60) - 40 * max(v[1] - 1, 0) > min(best[j][x0][0], 60) - 40 * max(best[j][x0][1] - 1, 0): best[j][x0] = v
        if j == tr and i % 60 == 0:
            print("%3d %-5s %d leg %d at %+5.1f %+5.2f %+5.1f head %+4.0f u %.2f pitch %+3.0f bank %+4.0f mind %+.2f w %+.2f | turn %+5.1f climb %+3.0f bank %+3.0f %s room %.2f walled %.1f | slip %+.2f lean %+.2f twist %+.2f pull %+.2f hz %.2f | press %.0f" % (i / 60, m.do, m.stage, m.leg, *m.pos, np.degrees(m.yaw), m.speed,
                  np.degrees(m.pitch), np.degrees(m.bank), m._way, m.w, np.degrees(m.want[0]), np.degrees(m.want[2]), np.degrees(m.want[3]), "gl" if m.want[4] else "  ", m.want[5], m.walled, m.slide, w.motor.lean[j], m.roll_trim, m.pitch_trim, w.motor.hz[j], w.press[j]))
P = log[600:, :, 5]
print("%s, %d mantas, %.0f s: walls pressed in %.3f%% of manta-steps, hardest %.0f N; speed %.2f..%.2f (least a manta's 1st percentile %.2f); nearest its middle came to the glass %.2f m" % (do, n, T, 100 * (P > 1).mean(), P.max(), log[600:, :, 0].min(), log[600:, :, 0].max(), np.percentile(log[600:, :, 0], 1, axis=0).min(), -log[600:, :, 4].max()))
lap = log[600:, :, 6] > 0
for j, m in enumerate(ms):
    e = np.abs(log[600:, j, 1])[lap[:, j]]
    print("%2d %.1f m sense %+d at x %+.1f..%+.1f z %+.1f..%+.1f: off its level lapping %.2f m (95%% %.2f) | pitch %.0f..%.0f bank %.0f..%.0f | speed %.2f..%.2f | pressed %.2f%% hardest %.0f N%s" % (j, m.span, m.sense, log[600:, j, 7].min(), log[600:, j, 7].max(), log[600:, j, 4].min(), log[600:, j, 4].max(), e.mean() if len(e) else -1, np.percentile(e, 95) if len(e) else -1, log[600:, j, 3].min(), log[600:, j, 3].max(),
          log[600:, j, 2].min(), log[600:, j, 2].max(), log[600:, j, 0].min(), log[600:, j, 0].max(), 100 * (P[:, j] > 1).mean(), P[:, j].max(), "" if do == "lap" else " | took %.0f s | %s" % (took[j], "; ".join("%+.0f: bank %.0f belly %.2f m at %+.1f%s" % (x0, *v, " GOOD" if v[0] > 50 and v[1] < 1 else "") for x0, v in sorted(best[j].items())))))
if do == "sweep": print("good sweeps (a TV passed banked over 30 with the belly within 1.8 m): %d of %d; passed a TV at all: %d" % (sum(any(v[0] > 30 and v[1] < 1.8 for v in b.values()) for b in best), n, sum(bool(b) for b in best)))

X, Z = log[600:, :, 7], log[600:, :, 4]; seen = np.zeros(X.shape, bool)                 # its middle within a window as somebody 1.5 m back sees it
for x0 in (-1.99, 1.99): seen |= np.abs(X - x0) < .83 * (1.5 - Z) / 1.5
def gap(v):
    e = np.flatnonzero(np.r_[True, v, True]); return np.diff(e).max() / 60
close = seen & (Z > -3); passes = (np.diff(close.astype(int), axis=0) == 1).sum(0) * 600 / (T - 10)
print("one manta: in a window %.0f%% of the time (%.0f..%.0f), longest gap %.0f s (worst %.0f), close passes (within 3 m) in ten minutes %.1f (%.1f..%.1f); slow (under .35 m/s) %.1f%% of the time" % (100 * seen.mean(), 100 * seen.mean(0).min(),
      100 * seen.mean(0).max(), np.mean([gap(seen[:, j]) for j in range(n)]), max(gap(seen[:, j]) for j in range(n)), passes.mean(), passes.min(), passes.max(), 100 * (log[600:, :, 0] < .35).mean()))

B_ = np.abs(log[600:, :, 2]); print("wall rule acting %.1f%% of the time (fully %.1f%%); banked over 25 deg %.0f%%; resting %.0f%%; nods and climbs: pitch p95 %.0f" % (100 * (walled[600:] > .02).mean(), 100 * (walled[600:] > .9).mean(), 100 * (B_ > 25).mean(), 100 * (held[600:] > .5).mean(), np.percentile(np.abs(log[600:, :, 3]), 95)))

if do == "sweep": print("rolls by the glass (bank, belly off the glass m, at x, when; + belly turned to the glass):", "; ".join("%d: " % j + ", ".join("%.0f %.2f %+.1f %.0fs %+.1f" % r for r in rolls[j]) for j in range(n)))
